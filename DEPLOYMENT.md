# Cloud demonstration deployment

The cloud deployment is an optional demonstration of the locally validated project.
It uses fictional sample documents and statistics only. Do not upload confidential,
personal, or production data, and do not enter such information into the chat.

| Component | Local evaluation | Cloud demo |
|---|---|---|
| Text generation | Ollama / Qwen 2.5 | Gemini 3.1 Flash-Lite |
| Embeddings | BGE-M3 | Gemini Embedding 001 (768 dimensions) |
| Dense retrieval | In-memory Qdrant | In-memory Qdrant |
| Database | Microsoft SQL Server | Seeded SQLite demo |
| API | FastAPI | FastAPI |
| OCR | Tesseract (Arabic and English) | Tesseract at Docker build |

## Render configuration

Create a **Web Service** from this repository, branch `main`, runtime **Docker**,
instance type **Free**. Use the root Dockerfile and leave custom Docker command
empty. The container binds to `0.0.0.0:$PORT` and exposes `/health`.

Set these runtime environment variables in the hosting dashboard:

```
APP_MODE=gemini
DB_BACKEND=sqlite
GEMINI_CHAT_MODEL=gemini-3.1-flash-lite
GEMINI_EMBED_MODEL=gemini-embedding-001
GEMINI_API_KEY=<private key; set only in dashboard>
PUBLIC_PASSWORD=<unique demo password>
STAFF_PASSWORD=<different unique demo password>
```

Never commit secrets or a real `.env` file. Arrange private delivery of the
review credentials to the intended reviewer. Use an unbilled Gemini project and
free hosting only if both services are available to your account. Do not enable
billing to bypass free-tier quotas. Free instances can sleep after inactivity,
lose runtime filesystem state, and be throttled or suspended. The sample database
and index are regenerated during image build, and in-memory sessions are lost on
restart. Cloud embeddings are rebuilt at app startup. This is not production
hosting and has no uptime guarantee.

The generated text and embeddings use a third-party API; this demo intentionally
uses synthetic documents only. Local SQL Server/Ollama execution remains the
reference for the original data integration. The cloud demo does not expose or
connect to the developer's local SQL Server.

After deployment, check `/health`, sign in with each role, run bilingual SQL and
scanned-document questions, compare document/database figures, test abstention,
and download PDF and Excel results. Evaluation scores reported for the small
sample corpus are smoke-test results, not general accuracy estimates.
