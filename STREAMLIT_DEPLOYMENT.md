# Streamlit Community Cloud review demo

This optional cloud UI calls the existing Assistant engine directly, instead of running a second FastAPI process. The original FastAPI and local SQL Server/Ollama modes are unchanged.

The public-facing app must use **fictional sample data only**. The cloud demo uses the existing verified OCR snapshot of the five generated PDFs, seeded SQLite, Gemini text/embeddings, and Qdrant. It validates the manifest and PDF hashes before loading the snapshot. To ingest changed documents, run the local ingestion pipeline and rebuild the snapshot with the preparation script. This approach avoids OCR differences on cold starts; OCR processing was run and tested locally, not repeated on every hosted request.

## Deploy

- Streamlit Community Cloud, deploy from GitHub.
- Repository: `sylviaAnter/Enterprise-AI-Assistant`, branch `main`.
- Main file: `app/ui/cloud_app.py`.
- Python 3.12; add these top-level Secrets in Advanced settings, never to the repository:

```toml
GEMINI_API_KEY = "your-private-key"
GEMINI_CHAT_MODEL = "gemini-3.1-flash-lite"
GEMINI_EMBED_MODEL = "gemini-embedding-001"
PUBLIC_PASSWORD = "your-unique-review-password"
STAFF_PASSWORD = "a-different-review-password"
```

Use distinct passwords at least eight characters long (prefer randomly generated passwords). Make the hosted app public in Sharing settings if reviewers need to open the link without a Streamlit sign-in. The GitHub repository may remain private. The app-level login still gates the demo data. Share the link and appropriate demo credentials privately; never share the API key.

The free service may sleep, restart, or be unavailable due to resource and model quotas. Conversations and generated export bytes are scoped to a browser session, not persisted. The application uses a basic session-level rate limit and demonstration authentication, not production identity and access management. Do not enter real personal or confidential information. The actual SQL Server integration remains in the local project.

## Test locally (optional)

Provide the Gemini API key and unique `PUBLIC_PASSWORD` and `STAFF_PASSWORD` in your environment. Run from the repository root:

```powershell
uv run --extra ai --extra streamlit streamlit run app/ui/cloud_app.py
```

Review both user roles, bilingual and combined questions, OCR citations, no-answer behavior, follow-ups, and exports. The 12-case evaluation measures this engine on a small demonstration corpus, not general accuracy.
