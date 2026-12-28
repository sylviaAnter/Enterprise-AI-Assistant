"""Cloud inference and provider selection."""
import json
import httpx
from .ollama import Ollama


class Gemini:
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, settings):
        self.s = settings
        self.headers = {"x-goog-api-key": settings.gemini_api_key.strip()}

    def _request(self, model, action, payload):
        response = httpx.post(
            f"{self.BASE_URL}/{model}:{action}",
            headers=self.headers, json=payload, timeout=httpx.Timeout(25.0 if action == "generateContent" else 40.0, connect=5.0)
        )
        response.raise_for_status()
        return response.json()

    def chat_json(self, system, message):
        result = self._request(
            self.s.gemini_chat_model, "generateContent", {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": message}]}],
                "generationConfig": {
                    "temperature": 0,
                    "responseMimeType": "application/json",
                    "maxOutputTokens": 2048
                }
            }
        )
        parts = result["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought", False))
        return json.loads(text)

    def embed(self, texts, task=None):
        if not texts:
            return []
        model = self.s.gemini_embed_model
        requests = [
            {
                "model": f"models/{model}",
                "content": {"parts": [{"text": text}]},
                "taskType": task or "RETRIEVAL_DOCUMENT",
                "outputDimensionality": 768
            }
            for text in texts
        ]
        if len(requests) == 1:
            result = self._request(model, "embedContent", requests[0])
            vectors = [result["embedding"]["values"]]
        else:
            result = self._request(model, "batchEmbedContents", {"requests": requests})
            vectors = [item["values"] for item in result["embeddings"]]
        if len(vectors) != len(texts) or any(len(v) != 768 for v in vectors):
            raise ValueError("Unexpected embedding shape")
        return vectors


def get_model(settings):
    if settings.mode == "gemini":
        return Gemini(settings)
    if settings.mode == "ollama":
        return Ollama(settings)
    raise ValueError("AI model unavailable in demo mode")
