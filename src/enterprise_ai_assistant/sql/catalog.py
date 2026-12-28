"""Trusted business vocabulary: three sections, subsections, and metric topics."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Metric:
    key: str
    section: str
    subsection: str
    topic: str
    ar: str
    unit: str
    access: str
    aliases: tuple[str, ...]

METRICS = [
 Metric("customers", "Customers", "Registration", "Registered customers", "العملاء المسجلون", "count", "public",
        ("customer", "registration", "registered", "customers", "العملاء", "عملاء", "المسجلين", "المسجلون")),
 Metric("churn", "Customers", "Retention", "Customer churn", "العملاء المغادرون", "count", "public",
        ("churn", "attrition", "المغادرون", "المغادرين", "تسرب", "انسحاب")),
 Metric("revenue", "Finance", "Income", "Revenue", "الإيرادات", "EGP", "public",
        ("revenue", "income", "ايرادات", "الإيرادات", "الايرادات", "الإيراد")),
 Metric("expenses", "Finance", "Costs", "Expenses", "المصروفات", "EGP", "staff",
        ("expenses", "expense", "costs", "المصروفات", "مصروفات", "التكاليف")),
 Metric("usage", "Operations", "Services", "Service transactions", "معاملات الخدمات", "count", "public",
        ("transactions", "transaction", "usage", "service usage", "معاملات", "استخدام")),
 Metric("uptime", "Operations", "Performance", "Service uptime", "جاهزية الخدمة", "%", "public",
        ("uptime", "availability", "جاهزية", "توافر")),
]
CATALOG = {m.key: m for m in METRICS}
SAMPLE = {
 "customers": (10000,12800), "churn": (400, 510), "revenue": (5000000, 6400000),
 "expenses": (3300000, 4100000), "usage": (21000, 27500), "uptime": (99.1, 99.6),
}
