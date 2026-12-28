"""Small HTTP adapter for local Ollama. LangChain is not required for this workflow."""
import json
import httpx
from ..config import Settings

class Ollama:
    def __init__(self,s: Settings): self.s=s
    def chat_json(self, system, message):
        r=httpx.post(self.s.ollama_url.rstrip("/")+"/api/chat",json={
            "model":self.s.chat_model,"stream":False,"format":"json",
            "messages":[{"role":"system","content":system},{"role":"user","content":message}],
            "options":{"temperature":0,"num_ctx":8192}
        },timeout=150)
        r.raise_for_status()
        return json.loads(r.json()["message"]["content"])
    def embed(self, texts, task=None):
        r=httpx.post(self.s.ollama_url.rstrip("/")+"/api/embed",json={
            "model":self.s.embed_model,"input":texts},timeout=180)
        r.raise_for_status()
        return r.json()["embeddings"]
