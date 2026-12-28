
import json
import re
from dataclasses import dataclass

from ..sql.catalog import CATALOG
from ..preprocessing.chunking import normalize
from ..generation.ollama import Ollama
from ..generation.provider import get_model


@dataclass
class Plan:

    route: str
    metrics: list[str]
    years: list[int]
    standalone: str
    language: str
    compare: bool = False


def source_hints(question):

    norm = normalize(question)

    document_requested = any(
        keyword in norm
        for keyword in (
            "report",
            "document",
            "pdf",
            "policy",
            "scanned",
            "تقرير",
            "التقرير",
            "مستند",
            "ملف",
            "جدول",
            "ممسوح"
        )
    )

    database_requested = any(
        keyword in norm
        for keyword in (
            "database",
            "sql",
            "statistics database",
            "قاعده",
            "قاعده البيانات",
            "الداتابيز"
        )
    )

    return document_requested, database_requested


def unsupported_dimension(question):

    norm = normalize(question)

    return any(
        keyword in norm
        for keyword in (
            "average age",
            "gender",
            "by city",
            "by region",
            "per capita",
            "monthly",
            "churn rate",
            "متوسط العمر",
            "حسب المدينه",
            "حسب المحافظه",
            "شهري",
            "نسبه التسرب"
        )
    )


def rule_plan(question, previous=None):

    norm = normalize(question)

    # Detect the current question language
    language = (
        "ar"
        if re.search(r"[\u0600-\u06ff]", question)
        else "en"
    )

    # Identify metrics from the business catalog
    metrics = []

    for key, metric in CATALOG.items():

        for alias in metric.aliases:

            normalized_alias = normalize(alias)

            if re.search(
                r"(?<!\w)"
                + re.escape(normalized_alias)
                + r"(?!\w)",
                norm
            ):

                metrics.append(key)
                break

    # Extract explicitly mentioned years
    years = list(dict.fromkeys(
        int(year)
        for year in re.findall(
            r"\b(?:19\d{2}|20\d{2}|2100)\b",
            norm
        )
    ))

    # Detect the requested source
    doc, db = source_hints(question)

    # Detect comparison requests
    compare = any(
        keyword in norm
        for keyword in (
            "compare",
            "difference",
            "versus",
            " vs ",
            "growth",
            "قارن",
            "فرق",
            "مقارنه",
            "نمو"
        )
    )

    # Detect actual conversational references
    reference_found = bool(
        re.search(
            r"\b(it|them|that|same|those|previous)\b",
            norm
        )
        or any(
            keyword in norm
            for keyword in (
                "نفس",
                "السابق",
                "وماذا عن",
                "ماذا عن",
                "طب",
                "طيب",
                "what about",
                "how about"
            )
        )
    )

    year_only = bool(
        re.fullmatch(
            r"[\s?؟]*(?:19\d{2}|20\d{2}|2100)[\s?؟]*",
            norm
        )
    )

    is_followup = bool(
        previous
        and not metrics
        and (
            reference_found
            or year_only
            or (compare and years and not doc and not db)
        )
    )

    # Resolve follow-up questions
    if is_followup:

        metrics = previous.metrics[:]

        if not years:
            years = previous.years[:]

    # Route the query to the appropriate source
    if doc and db:

        route = "both"

    elif doc:

        route = "document"

    elif db or metrics:

        route = "sql"

    else:

        route = "document"

    # Restore previous route only for genuine follow-ups
    if is_followup and not doc and not db:

        route = previous.route

    # Combine years when comparing with a previous result
    if is_followup and compare and years:

        years = list(
            dict.fromkeys(previous.years + years)
        )

    # Default demo years
    if not years and metrics and route in {"both", "sql"}:

        years = [2024, 2025]

    # Build the standalone question
    if is_followup:

        standalone = (
            previous.standalone + " | " + question
        )[-1000:]

    else:

        standalone = question

    # Reject unsupported statistical dimensions
    if unsupported_dimension(question):

        metrics = []
        route = "sql"

    return Plan(
        route=route,
        metrics=metrics,
        years=years,
        standalone=standalone,
        language=language,
        compare=compare
    )


def plan_query(s, question, previous=None):

    # Step 1: Deterministic query planning
    base = rule_plan(question, previous)

    if s.mode not in {"ollama", "gemini"}:

        return base

    doc, db = source_hints(question)

    is_followup = base.standalone != question

    # Unsupported dimensions must not become invented metrics
    if unsupported_dimension(question):

        return base

    # Step 2: Preserve explicit user choices
    if doc or db or is_followup:

        return base

    # Preserve recognized business metrics
    if base.metrics and base.years:

        return base

    # Step 3: Build the trusted business catalog
    spec = {
        key: {
            "topic": metric.topic,
            "ar": metric.ar,
            "section": metric.section,
            "unit": metric.unit
        }
        for key, metric in CATALOG.items()
    }

    # Step 4: Use the LLM for ambiguous questions
    try:

        obj = get_model(s).chat_json(
            (
                "You are a query planner, not an answerer. "
                "Return JSON with route, metrics, years, "
                "standalone and compare. "
                "Allowed routes: document, sql, both. "
                "Use catalog keys only. "
                "Do not invent metrics or years. "
                "Use document for report questions, "
                "sql for database statistics, and both "
                "for cross-source comparisons. "
                "Follow the current question. "
                "Do not replace its topic with a previous topic."
            ),
            json.dumps(
                {
                    "question": question,
                    "catalog": spec
                },
                ensure_ascii=False
            )
        )

        route = obj["route"]
        metrics = obj["metrics"]
        years = obj["years"]

        # Step 5: Validate the generated plan
        if route not in {"document", "sql", "both"}:

            return base

        if (
            not isinstance(metrics, list)
            or len(metrics) > 6
            or any(
                not isinstance(key, str)
                or key not in CATALOG
                for key in metrics
            )
        ):

            return base

        if (
            not isinstance(years, list)
            or len(years) > 10
            or any(
                type(year) is not int
                or not 1900 <= year <= 2100
                for year in years
            )
        ):

            return base

        # Preserve recognized metrics
        if base.metrics:

            metrics = base.metrics

        # Preserve recognized years
        if base.years:

            years = base.years

        # Default years for database questions
        if not years and metrics and route in {"sql", "both"}:

            years = [2024, 2025]

        return Plan(
            route=route,
            metrics=list(dict.fromkeys(metrics)),
            years=list(dict.fromkeys(years)),
            standalone=question,
            language=base.language,
            compare=(
                base.compare
                or obj.get("compare") is True
            )
        )

    except Exception:

        # Safe fallback to deterministic planning
        return base
