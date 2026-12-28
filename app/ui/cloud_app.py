"""Independent cloud UI over the existing Enterprise AI Assistant engine."""
import hashlib
import hmac
import html
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time
import uuid

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from enterprise_ai_assistant.config import Settings
from enterprise_ai_assistant.generation.exports import excel, pdf
from enterprise_ai_assistant.orchestration.service import Assistant
from enterprise_ai_assistant.sql.database import seed_sqlite

log = logging.getLogger(__name__)

st.set_page_config(page_title="Enterprise AI Assistant", page_icon="✦", layout="wide", initial_sidebar_state="expanded")
st.markdown("""<style>
    [data-testid="stHeader"] { background: transparent; }
    .block-container {max-width: 1080px; padding-top: 2.6rem;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.23);}
    .answer-text {white-space: pre-wrap; line-height: 1.6; overflow-wrap: anywhere;}
    [data-testid="stChatMessage"] {border: 1px solid rgba(128,128,128,.23); border-radius: 14px;}
</style>""", unsafe_allow_html=True)

# Streamlit's top-level secrets are available as environment variables. Copy only
# the recognized settings, without displaying their values. For local development
# these can also be supplied in the shell's environment.
for name in ("GEMINI_API_KEY", "GEMINI_CHAT_MODEL", "GEMINI_EMBED_MODEL", "PUBLIC_PASSWORD", "STAFF_PASSWORD"):
    try:
        value = st.secrets.get(name)
    except (FileNotFoundError, KeyError):
        value = None
    if value is not None:
        os.environ[name] = str(value)

# This entrypoint can NEVER connect to the local Microsoft SQL Server.
os.environ["APP_MODE"] = "gemini"
os.environ["DB_BACKEND"] = "sqlite"

try:
    settings = Settings.load()
    if (
        settings.public_password in {"", "public-demo", "staff-demo"}
        or settings.staff_password in {"", "staff-demo", "public-demo"}
        or settings.public_password == settings.staff_password
        or min(len(settings.public_password), len(settings.staff_password)) < 8
    ):
        raise ValueError("Set distinct review credentials of at least eight characters using the hosting secrets.")
except Exception as exc:
    st.error("Cloud configuration is incomplete. Set the Gemini API key and distinct review passwords in Secrets.")
    log.warning("Invalid review configuration: %s", type(exc).__name__)
    st.stop()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


@st.cache_resource(show_spinner=False)
def get_engine():
    # Reuse the explicitly verified Windows OCR result for the fictional corpus.
    # Validate the snapshot against the current documents and semantic manifest
    # before rebasing the raw manifest hash for LF/CRLF differences.
    local_settings = Settings.load()
    manifest_path = local_settings.documents / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    snapshot = json.loads((Path(__file__).parent / "demo_index.json").read_text(encoding="utf-8"))
    if hashlib.sha256(canonical(manifest)).hexdigest() != snapshot["manifest_canonical_sha256"]:
        raise RuntimeError("Demo manifest changed. Rebuild the verified demo snapshot.")
    current = {entry["file"]: sha(local_settings.documents / entry["file"]) for entry in manifest}
    if current != snapshot["pdf_sha256"]:
        raise RuntimeError("Demo PDFs changed. Rebuild the verified demo snapshot.")
    payload = snapshot["index"]
    payload["manifest_sha256"] = sha(manifest_path)
    local_settings.index.parent.mkdir(parents=True, exist_ok=True)
    tmp = local_settings.index.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(local_settings.index)
    seed_sqlite(local_settings)
    return Assistant(local_settings), threading.RLock()


def clear_conversation():
    st.session_state["results"] = []
    st.session_state["previous_plan"] = None
    st.session_state["exports"] = {}


def show_text(value, language="en"):
    direction = "rtl" if language == "ar" else "ltr"
    st.markdown(f'<div class="answer-text" dir="{direction}">{html.escape(str(value))}</div>', unsafe_allow_html=True)


if "role" not in st.session_state:
    st.title("✦ Enterprise AI Assistant")
    st.caption("Bilingual document and statistical assistant • Fictional review data")
    st.warning("Demonstration only. Do not enter personal, confidential or production information.")
    left, _ = st.columns([1, 1])
    with left:
        with st.form("login", clear_on_submit=True):
            account = st.selectbox("Account", ["External / Public", "Employee"])
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            now = time.monotonic()
            if now < st.session_state.get("login_block_until", 0.0):
                st.error("Too many attempts. Wait 30 seconds and try again.")
            else:
                role = "public" if account == "External / Public" else "staff"
                expected = settings.public_password if role == "public" else settings.staff_password
                if hmac.compare_digest(password.encode("utf-8"), expected.encode("utf-8")):
                    st.session_state["role"] = role
                    st.session_state["attempts"] = 0
                    st.session_state["request_times"] = []
                    clear_conversation()
                    st.rerun()
                else:
                    attempts = st.session_state.get("attempts", 0) + 1
                    st.session_state["attempts"] = attempts
                    if attempts >= 5:
                        st.session_state["attempts"] = 0
                        st.session_state["login_block_until"] = now + 30
                    st.error("Invalid credentials.")
    st.stop()

role = st.session_state["role"]
if role not in {"public", "staff"}:
    st.session_state.clear()
    st.rerun()

with st.sidebar:
    st.subheader("✦ Enterprise Assistant")
    st.caption("Employee" if role == "staff" else "External / Public")
    if st.button("＋ New conversation", use_container_width=True):
        clear_conversation()
        st.rerun()
    st.divider()
    st.write("**Knowledge sources**")
    st.write("Document library")
    st.write("Statistical database")
    st.divider()
    st.caption("Gemini · SQLite demo · Qdrant")
    if st.button("Sign out", use_container_width=True):
        st.session_state.clear()
        st.rerun()

st.title("Knowledge assistant")
st.caption("Arabic / English · Native and scanned PDF evidence · Access-filtered session")
st.info("Fictional demonstration data only. Do not enter personal or confidential information.")

try:
    with st.spinner("Preparing the knowledge index…"):
        engine, engine_lock = get_engine()
except Exception as exc:
    log.warning("Demo initialization failed: %s", type(exc).__name__)
    st.error("The knowledge service is temporarily unavailable. Check the deployment configuration or try again.")
    if st.button("Retry initialization"):
        st.rerun()
    st.stop()


def authorized_document(name):
    manifest = json.loads((settings.documents / "manifest.json").read_text(encoding="utf-8-sig"))
    if Path(name).name != name:
        return None
    entry = next((x for x in manifest if x["file"] == name), None)
    if entry is None or not (entry["access"] == "public" or role == "staff"):
        return None
    p = (settings.documents / name).resolve()
    return p if p.is_file() and p.is_relative_to(settings.documents.resolve()) else None


def render_result(result):
    rid = result["result_id"]
    with st.chat_message("user"):
        show_text(result["question"], result["language"])
    with st.chat_message("assistant"):
        st.caption(f"{result['route'].title()} · {result['answer_method']} · {result['latency_ms'] / 1000:.2f}s")
        show_text(result["answer"], result["language"])
        if result["errors"]:
            st.warning("Some evidence sources were unavailable. Review the result before relying on it.")
        if result["rows"]:
            st.markdown("**Database results**")
            st.dataframe([{
                "Source": row["source"], "Topic": row["topic_ar"] if result["language"] == "ar" else row["topic"],
                "Year": row["year"], "Value": row["value"], "Unit": row["unit"]
            } for row in result["rows"]], use_container_width=True, hide_index=True)
        if result["comparisons"]:
            st.markdown("**Computed comparisons**")
            st.dataframe([{
                "Metric": c["metric"], "Year": c["year"], "Left": c["left"], "Right": c["right"],
                "Difference": c["difference"], "Unit": c["unit"], "Sources": ", ".join(c["sources"])
            } for c in result["comparisons"]], use_container_width=True, hide_index=True)
        if result["documents"]:
            st.markdown("**Source documents**")
            for d in result["documents"]:
                with st.expander(f"{d['source']} · {d['document']} · p. {d['page']}"):
                    confidence = f" · OCR confidence {d['confidence']:.1f}%" if isinstance(d.get("confidence"), (float, int)) else ""
                    st.caption(f"{d['method']} · {d['kind']}{confidence}")
                    show_text(d["text"], "ar" if any("\u0600" <= c <= "\u06ff" for c in d["text"]) else "en")
                    docpath = authorized_document(d["document"])
                    if docpath is not None:
                        st.download_button("Open source PDF", docpath.read_bytes(), file_name=docpath.name, mime="application/pdf", key=f"doc_{rid}_{d['source']}")
        if result["database"]:
            with st.expander("Database provenance"):
                st.json(result["database"])
        cols = st.columns(2)
        for col, fmt, generate, mime in ((cols[0], "xlsx", excel, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"), (cols[1], "pdf", pdf, "application/pdf")):
            with col:
                key = f"{rid}_{fmt}"
                if key not in st.session_state["exports"]:
                    if st.button(f"Prepare {fmt.upper()}", key=f"prepare_{key}", use_container_width=True):
                        try:
                            st.session_state["exports"][key] = generate(result)
                        except Exception as exc:
                            log.warning("Export failure: %s", type(exc).__name__)
                            st.error("Export could not be prepared.")
                if key in st.session_state["exports"]:
                    st.download_button(f"Download {fmt.upper()}", st.session_state["exports"][key],
                                      file_name=f"assistant_result.{fmt}", mime=mime, key=f"download_{key}", use_container_width=True)


question = st.chat_input("Ask in Arabic or English", max_chars=1500)
if question and question.strip():
    now = time.monotonic()
    recent = [x for x in st.session_state["request_times"] if now - x < 60]
    st.session_state["request_times"] = recent
    if len(recent) >= 5:
        st.warning("Please wait before sending another question (five requests per minute per session).")
    else:
        st.session_state["request_times"].append(now)
        try:
            with st.spinner("Searching authorized sources…"):
                with engine_lock:
                    result, plan = engine.ask(question.strip(), role, st.session_state["previous_plan"])
            result["result_id"] = uuid.uuid4().hex
            st.session_state["previous_plan"] = plan
            st.session_state["results"].append(result)
            if len(st.session_state["results"]) > 20:
                removed = st.session_state["results"].pop(0)["result_id"]
                for fmt in ("xlsx", "pdf"):
                    st.session_state["exports"].pop(f"{removed}_{fmt}", None)
        except Exception as exc:
            log.warning("Question failed: %s", type(exc).__name__)
            st.error("The service could not process this question. Please try again.")

for result in st.session_state["results"]:
    render_result(result)
if not st.session_state["results"]:
    st.markdown("**Try a question**")
    st.write("Compare 2025 customers in the annual report and database.")
    st.write("ما عدد العملاء في الملخص العربي الممسوح ضوئيًا لعام 2024؟")
