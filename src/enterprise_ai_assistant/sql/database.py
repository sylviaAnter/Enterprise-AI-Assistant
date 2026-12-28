"""Compile an allow-listed query plan into parameterized, read-only SQL.
No free-form SQL from an LLM is executed."""
import sqlite3
from .catalog import CATALOG, SAMPLE
from ..config import Settings

def seed_sqlite(s: Settings):
    s.database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(s.database) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS statistics (
        metric_key TEXT NOT NULL, year INTEGER NOT NULL, value REAL NOT NULL,
        unit TEXT NOT NULL, access_level TEXT NOT NULL, PRIMARY KEY(metric_key, year))""")
        con.executemany("INSERT OR IGNORE INTO statistics VALUES (?, ?, ?, ?, ?)",
          [(k,y,v,CATALOG[k].unit,CATALOG[k].access) for k,values in SAMPLE.items()
           for y,v in zip((2024,2025),values)])

def execute_plan(s: Settings, metrics: list[str], years: list[int], role: str):
    if role not in {"public","staff"}: raise ValueError("Invalid role")
    if not metrics or not years: return [], None
    if len(metrics)>6 or len(years)>10 or any(k not in CATALOG for k in metrics):
        raise ValueError("Invalid query plan")
    if any(type(y) is not int or not 1900<=y<=2100 for y in years):
        raise ValueError("Invalid year")
    permitted = [k for k in dict.fromkeys(metrics) if role=="staff" or CATALOG[k].access=="public"]
    if not permitted: return [], None
    table = "dbo.v_assistant_statistics" if s.db_backend=="sqlserver" else "statistics"
    marks = lambda seq: ",".join("?" for _ in seq)
    levels = ["public","staff"] if role=="staff" else ["public"]
    query = (f"SELECT metric_key, year, value, unit FROM {table} "
             f"WHERE metric_key IN ({marks(permitted)}) AND year IN ({marks(years)}) "
             f"AND access_level IN ({marks(levels)}) ORDER BY metric_key, year")
    params = permitted + years + levels
    if s.db_backend=="sqlite":
        if not s.database.exists(): raise RuntimeError("Run the ingest/setup command first")
        con = sqlite3.connect(s.database.resolve().as_uri()+"?mode=ro", uri=True, timeout=5)
        con.execute("PRAGMA query_only = ON")
    else:
        import pyodbc
        if not s.sqlserver_connection: raise RuntimeError("SQLSERVER_CONNECTION is not configured")
        con = pyodbc.connect(s.sqlserver_connection, timeout=5)
        con.timeout = 10
    try:
        cur = con.cursor()
        cur.execute(query, params)
        raw = cur.fetchmany(121)
        if len(raw)>120: raise RuntimeError("Query row limit exceeded")
    finally:
        con.close()
    rows = []
    for r in raw:
        m = CATALOG[r[0]]
        rows.append(dict(metric=m.key, topic=m.topic, topic_ar=m.ar,
                         section=m.section, subsection=m.subsection, year=int(r[1]),
                         value=float(r[2]), unit=str(r[3]), source="S"+str(len(rows)+1)))
    return rows, {"backend": s.db_backend, "object": table, "sql": query, "parameters": params}
