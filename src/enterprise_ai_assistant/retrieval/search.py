"""Permission-filtered lexical retrieval, optional dense retrieval + RRF fusion."""
import math
import re
from collections import Counter
from ..preprocessing.chunking import tokenize
from ..sql.catalog import CATALOG
from ..generation.ollama import Ollama
from ..generation.provider import get_model
from .relevance import filter_relevant

STOP=set(tokenize("what was were is are the of in to from for and or how many much tell me please about compare with it report database data document total year ما ماذا كم كان كانت في من عن على مع هل هو هي هذا هذه عدد اجمالي إجمالي قارن التقرير البيانات قاعدة سنة عام"))
def terms(text): return [t for t in tokenize(text) if t not in STOP and len(t)>1]

class Retriever:
    def __init__(self, items, s):
        self.items=items
        self.s=s
        self.qdrant=None
        if s.mode in {"ollama", "gemini"} and items:
            from qdrant_client import QdrantClient, models
            # Local, memory-only Qdrant. Rebuilt at service startup.
            self.qdrant=QdrantClient(":memory:")
            model=get_model(s)
            allvec=[]
            for i in range(0,len(items),8): allvec.extend(model.embed([self.embed_text(x) for x in items[i:i+8]], task="RETRIEVAL_DOCUMENT"))
            self.qdrant.create_collection("documents",vectors_config=models.VectorParams(size=len(allvec[0]),distance=models.Distance.COSINE))
            self.qdrant.upsert("documents",points=[models.PointStruct(id=i,vector=v,payload={"access":items[i]["access"]}) for i,v in enumerate(allvec)])
    def embed_text(self,item):
        return item["title"]+" "+item["text"]+" "+" ".join(CATALOG[k].topic+" "+CATALOG[k].ar for k in item["topics"])
    def search(self,question,role,metrics,years,limit=6):
        if role not in {"public","staff"}: raise ValueError("Invalid role")
        allowed=[i for i,item in enumerate(self.items) if role=="staff" or item["access"]=="public"]
        q=set(terms(question))
        filtered_years={str(y) for y in years}
        scores=[]
        docs={i:Counter(terms(self.embed_text(self.items[i]))) for i in allowed}
        for i,d in docs.items():
            item=self.items[i]
            common=q & d.keys()
            score=sum(math.log(1+(len(allowed)+1)/(1+sum(t in docs[j] for j in allowed)))*min(2,d[t]) for t in common)
            topical=bool(set(metrics)&set(item["topics"]))
            if topical: score+=2.2
            if item["kind"]=="table" and topical: score+=1.4
            if filtered_years and not (filtered_years & set(tokenize(item["text"]+" "+item["title"]))): score*=.40
            if (common-{"2024","2025","2026"} or topical) and score>=1.3: scores.append((score,i))
        lexical=[i for _,i in sorted(scores,key=lambda x:(-x[0],x[1]))[:12]]
        dense=[]
        if self.qdrant is not None:
            from qdrant_client import models
            filt=None if role=="staff" else models.Filter(must=[models.FieldCondition(key="access",match=models.MatchValue(value="public"))])
            v=get_model(self.s).embed([question], task="RETRIEVAL_QUERY")[0]
            hits=self.qdrant.query_points("documents",query=v,query_filter=filt,limit=12,score_threshold=.42).points
            dense=[int(h.id) for h in hits if int(h.id) in allowed]
        fused={}
        for ranking in (lexical,dense):
            for n,i in enumerate(ranking,1): fused[i]=fused.get(i,0)+1/(60+n)
        ranked=sorted(fused,key=lambda i:(-fused[i],i))
        results=[]
        for i in ranked:
            item=self.items[i]
            # Requested date not present in source => don't substitute a different year.
            if filtered_years and not (filtered_years & set(tokenize(item["text"]+" "+item["title"]))):
                continue
            if metrics and not (set(metrics)&set(item["topics"])): continue
            results.append({**item,"source":f"D{len(results)+1}"})
            if len(results)==limit: break
        # Dense similarity is not proof that qualitative evidence answers a question.
        # Keep the existing metric/date filters; validate open questions separately.
        if self.s.mode == "gemini" and not metrics and results:
            results = filter_relevant(self.s, question, results)
        return results
