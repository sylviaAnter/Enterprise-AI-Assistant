from dataclasses import asdict
from time import perf_counter
import logging
import hashlib
from ..config import Settings
from ..ingestion.pdf_reader import load_index
from ..retrieval.search import Retriever
from ..sql.database import execute_plan
from ..rag.answer import comparisons,synthesize
from .planner import plan_query

log=logging.getLogger(__name__)

class Assistant:
    def __init__(self,s: Settings):
        self.settings=s
        index=load_index(s)
        self.ingestion_warnings=index["warnings"]
        self.manifest_sha=index["manifest_sha256"]
        self.retriever=Retriever(index["chunks"],s)

    def ask(self,question,role,previous=None):
        start=perf_counter()
        plan=plan_query(self.settings,question,previous)
        docs=[]; rows=[]; query=None; errors=[]
        if plan.route in {"document","both"}:
            try:
                if hashlib.sha256((self.settings.documents/"manifest.json").read_bytes()).hexdigest()!=self.manifest_sha:
                    raise RuntimeError("Manifest changed; reingest and restart")
                docs=self.retriever.search(plan.standalone,role,plan.metrics,plan.years)
            except Exception as ex:
                log.warning("retrieval failed: %s",type(ex).__name__)
                errors.append("document retrieval unavailable")
        if plan.route in {"sql","both"}:
            try: rows,query=execute_plan(self.settings,plan.metrics,plan.years,role)
            except Exception as ex:
                log.warning("SQL failed: %s",type(ex).__name__)
                errors.append("database unavailable")
        calc=comparisons(rows,docs,plan)
        answer,method=synthesize(self.settings,plan,rows,docs,calc,errors)
        latency=round((perf_counter()-start)*1000)
        log.info("query route=%s method=%s docs=%d rows=%d errors=%d latency_ms=%d",plan.route,method,len(docs),len(rows),len(errors),latency)
        result={"answer":answer,"language":plan.language,"route":plan.route,"answer_method":method,
                "documents":[{k:v for k,v in d.items() if k not in {"access","id"}} for d in docs],
                "rows":rows,"comparisons":calc,"database":query,"errors":errors,"latency_ms":latency,
                "question":question}
        return result,plan
