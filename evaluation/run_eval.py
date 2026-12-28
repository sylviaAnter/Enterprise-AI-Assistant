"""Small deterministic gold set; not a substitute for independent human evaluation."""
import json
from pathlib import Path
from statistics import mean,median
from enterprise_ai_assistant.config import Settings
from enterprise_ai_assistant.orchestration.service import Assistant
from enterprise_ai_assistant.ingestion.ocr import available_languages

def evaluate():
    s=Settings.load()
    a=Assistant(s)
    cases=json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    languages=available_languages(s)
    report=[]
    for c in cases:
        if c.get("ocr") and c["ocr"] not in languages:
            report.append({"id":c["id"],"status":"SKIP","reason":"OCR language unavailable"});continue
        r,_=a.ask(c["question"],c["role"])
        actual={(x["metric"],x["year"],x["value"]) for x in r["rows"]}
        docset={(x["document"],x["page"]) for x in r["documents"]}
        checks={"route":r["route"]==c["route"]}
        if "rows" in c: checks["result_accuracy"]=actual=={tuple(x) for x in c["rows"]}
        if "docs" in c: checks["source_recall"]=all(tuple(d) in docset for d in c["docs"])
        if c.get("no_evidence"): checks["abstention"]=not (r["rows"] or r["documents"])
        if "cell" in c: checks["table_cell"]=any(c["cell"] in (d.get("cells") or {}).values() for d in r["documents"])
        if "difference" in c: checks["comparison"]=any(d["difference"]==c["difference"] for d in r["comparisons"])
        report.append({"id":c["id"],"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"latency_ms":r["latency_ms"]})
    valid=[r for r in report if r["status"]!="SKIP"]
    passed=sum(r["status"]=="PASS" for r in valid)
    summary={"mode":s.mode,"database":s.db_backend,"passed":passed,"evaluated":len(valid),"skipped":len(report)-len(valid),"pass_rate":passed/len(valid) if valid else None,"median_latency_ms":median([r["latency_ms"] for r in valid]) if valid else None,"cases":report}
    out=s.root/"evaluation"/"results.json"
    out.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return 0 if passed==len(valid) else 1
if __name__=="__main__": raise SystemExit(evaluate())
