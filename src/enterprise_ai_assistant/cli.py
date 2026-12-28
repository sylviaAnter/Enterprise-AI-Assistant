import argparse
import logging
from .config import Settings
from .sql.database import seed_sqlite
from .ingestion.pdf_reader import ingest
from .ingestion.ocr import available_languages

def main():
    parser=argparse.ArgumentParser(description="Enterprise AI Assistant")
    parser.add_argument("command",choices=["setup","ingest","serve","doctor"])
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    s=Settings.load()
    if args.command in {"setup","ingest"}:
        if args.command=="setup" and s.db_backend=="sqlite": seed_sqlite(s)
        result=ingest(s)
        print(f"Indexed {len(result['chunks'])} chunks.")
        for warning in result["warnings"]: print("WARNING:",warning)
    elif args.command=="doctor":
        print("Project:",s.root,"\nMode:",s.mode,"\nDatabase:",s.db_backend)
        print("OCR languages:",sorted(available_languages(s)))
        print("Document index:",s.index.exists(),"\nSQLite demo:",s.database.exists())
        if s.mode == "gemini":
            print("Gemini Chat Model:", s.gemini_chat_model)
            print("Gemini Embedding Model:", s.gemini_embed_model)
            print("Gemini API Key Configured:", bool(s.gemini_api_key.strip()))
        if s.mode=="ollama":
            import httpx
            try:
                r=httpx.get(s.ollama_url.rstrip("/")+"/api/tags",timeout=5); r.raise_for_status()
                print("Ollama models:",[x["name"] for x in r.json()["models"]])
            except Exception as ex: print("Ollama unavailable:",type(ex).__name__)
    else:
        import uvicorn
        uvicorn.run("enterprise_ai_assistant.api:app",host="127.0.0.1",port=args.port)
