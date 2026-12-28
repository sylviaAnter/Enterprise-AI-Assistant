# Enterprise AI Assistant | Bilingual RAG + Statistical Data

A modular, local-first **working portfolio prototype** for the fictional enterprise assistant assignment. It reads English and Arabic PDF reports, including scanned pages and ruled tables; routes questions to documents, structured statistics, or both; preserves source provenance; supports follow-ups, access-scoped sessions, and downloadable PDF/XLSX results.

All sample documents and statistical values are fictional. Nothing in the package is real company data.

## 1. Start here — Windows PowerShell

Extract the ZIP into a **new** folder. Do not overwrite the old learning project or copy its .venv; a virtual environment is machine/path-specific.

In PowerShell, change into the extracted directory (the one containing pyproject.toml):

```powershell
cd D:\Enterprise_AI_Assistant_Full\Enterprise_AI_Assistant
uv sync
Copy-Item .env.example .env
uv run enterprise-ai-assistant doctor
uv run enterprise-ai-assistant setup
uv run enterprise-ai-assistant serve
```

Use your actual extraction path. Do not repeat Copy-Item after customizing .env. `uv sync` creates the environment, resolves the version ranges into a local uv.lock, and installs the package. The initial sync requires internet access to download Python packages. No activation or separate pip installation is required.

Open **http://127.0.0.1:8000** in your browser. FastAPI also exposes the API documentation at **http://127.0.0.1:8000/docs**.

| Account | Password (demo only) | Scope |
|---|---|---|
| public | public-demo | Public documents and figures |
| staff | staff-demo | Public + staff-only documents and figures |

The default is **demo mode**: SQLite + keyword/metadata retrieval + extractive answers. This gets the complete interface, SQL queries, citations, permissions, follow-ups and exports running without an LLM, network API or SQL Server configuration. It is not a generative AI model and it does not translate source quotations. The explanation is in the user's language; source excerpts retain their original language.

Stop an active server with Ctrl+C. Restart with `uv run enterprise-ai-assistant serve`. If port 8000 is occupied, use `uv run enterprise-ai-assistant serve --port 8001`.
Never expose the demo server or default passwords to the public internet.

### First test questions

- How many customers were registered in 2025 in the database? → 12,800.
- ما هي الإيرادات في عام 2025 من قاعدة البيانات؟ → 6,400,000 EGP.
- Compare 2025 customers in the annual report and database. → 12,800 in DB vs 12,500 in report; difference 300.
- Database customers, revenue and uptime in 2025? → all three main sections.
- Compare it with 2024. (After a database customer question about 2025.) → differences by year.
- What does the scanned statistics report say about transactions in 2025? → OCR table has 27,500; see page reference.
- What are the expenses in the internal finance report? → denied/no authorized evidence for public, allowed for staff.
- Who is the CEO? → insufficient evidence.

The report/database discrepancy is intentional; the underlying source values are different. The assistant should not silently replace one with the other.

## 2. Activate OCR (Tesseract)

If Tesseract and language packs are already installed, check:

```powershell
tesseract --version
tesseract --list-langs
```

Both eng and ara should be present. If command not found, configure the absolute installed Tesseract executable in .env (example path — verify on your PC):

```text
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
TESSDATA_DIR=D:\Enterprise_AI_Assistant\models\tessdata
OCR_LANG=ara+eng
```

If your Tesseract installation already has traineddata files, TESSDATA_DIR can be blank. If you have already downloaded eng.traineddata and ara.traineddata in your previous project, reuse that folder by specifying its verified path (no need to download them twice). The executable is separate from Python packages. Install a Windows Tesseract distribution and language data only from trusted project sources; see https://github.com/tesseract-ocr/tesseract and https://github.com/tesseract-ocr/tessdata_fast.

Run:

```powershell
uv run enterprise-ai-assistant doctor
uv run enterprise-ai-assistant ingest
uv run enterprise-ai-assistant serve
```

If the doctor reports missing OCR language packs, those scanned documents are withheld. Searchable PDFs still work. OCR text and ruled table rows require a minimum confidence; confidence is not a guarantee of correctness. Borderless/merged-cell/multi-page tables need specialist layout extraction and human validation for production.

## 3. Enable the full local AI pipeline (Ollama + Qdrant)

Install Ollama for Windows using **https://ollama.com/download**. Confirm Ollama is running before continuing. The app communicates only with the configured local Ollama HTTP endpoint; no paid API key is necessary.

Your machine has a GTX 1050 with 4 GB VRAM, so use a small quantized chat model initially and expect possible CPU offload/long latency. Verify Ollama's compatibility with the installed NVIDIA driver before relying on GPU acceleration; CPU operation is also an option if supported by your installation. You do not need to change the GPU driver solely to run demo mode.

```powershell
ollama --version
ollama pull qwen2.5:3b
ollama pull bge-m3
ollama list
uv sync --extra ai
```

Set the following values in the existing .env:

```text
APP_MODE=ollama
DB_BACKEND=sqlite
OLLAMA_URL=http://127.0.0.1:11434
CHAT_MODEL=qwen2.5:3b
EMBED_MODEL=bge-m3
```

```powershell
uv run enterprise-ai-assistant doctor
uv run enterprise-ai-assistant serve
```

Startup builds a small in-memory Qdrant vector collection from the ingested chunks. The chat model performs structured query planning and grounded answer synthesis; BGE-M3 produces multilingual embeddings. The retriever runs ACL-filtered dense and lexical search, then fuses ranks with RRF. Local AI mode fails at startup if model embeddings are unavailable; this is intentional rather than falsely claiming that semantic search is running. At query time, failed generation falls back to source excerpts with a clearly marked method.

If the model is too slow, first test the demo mode. Then try a smaller model available to your installed Ollama version, configure CHAT_MODEL accordingly, and re-run evaluation. Model downloads take disk space and time. No model weights are bundled.

The code uses explicit Python orchestration and the Ollama HTTP API rather than LangChain. This simplifies debugging and makes permission boundaries, SQL compilation, and validation visible. Qdrant is embedded/in-memory for this demo; a dedicated persistent Qdrant deployment is a production upgrade.

## 4. Enable Microsoft SQL Server

Keep SQLite until the API/AI flow is working. Then configure SQL Server separately.

1. Open SQL Server Management Studio (SSMS) with a development DBA account.
2. Open and execute `sql/01_demo_schema.sql`. It creates EnterpriseAssistantDemo, fictional seed statistics, and the approved read view. The script is repeatable for the same sample rows.
3. Create a dedicated read-only application identity according to your organization's authentication setup. Grant SELECT on dbo.v_assistant_statistics only. Do not grant db_owner, INSERT, UPDATE, DELETE, DDL, or unrestricted table access. The included script intentionally does not make an application login or password for you.
4. Install Microsoft ODBC Driver 18 for SQL Server if it is not installed. In PowerShell check installed drivers:

```powershell
Get-OdbcDriver | Where-Object Name -like '*SQL Server*'
uv sync --extra ai --extra sqlserver
```

5. Update .env using your actual server and authentication details. Example for local Windows integrated authentication:

```text
DB_BACKEND=sqlserver
SQLSERVER_CONNECTION=Driver={ODBC Driver 18 for SQL Server};Server=localhost;Database=EnterpriseAssistantDemo;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=no;
```

Use a trusted server certificate where possible. A development-only self-signed instance may need its certificate configured; do not disable certificate verification on a production service. For SQL authentication use a dedicated restricted account and keep UID/PWD private in .env/secret store. Do not send passwords in chat or commit .env.
6. Restart the service. Ask a SQL-only question and inspect the Database provenance dropdown; backend should be sqlserver and object dbo.v_assistant_statistics.

SQL-only mode also works with APP_MODE=demo (install only --extra sqlserver). The SQL implementation deliberately compiles a structured plan of allowed metric IDs and years into parameterized SELECT queries. It does not execute free-form LLM SQL. The SQL Server read view has an access column; app-level filtering is enforced. Production should add database-enforced RLS or role-separated views, and use actual business schema with approved joins and aggregation definitions.

## 5. Optional Streamlit interface

The built-in browser interface is already a complete one-process UI. If you prefer Streamlit as a separate frontend:

```powershell
uv sync --extra ai --extra sqlserver --extra streamlit
# keep the FastAPI backend running in the first terminal
uv run streamlit run app/ui/streamlit_app.py
```

Omit extras you don't need. Streamlit calls the same authenticated API and displays its evidence, tables, and exports. Start the API before Streamlit.

## 6. Tests and evaluation

```powershell
uv run pytest -v
uv run python evaluation/run_eval.py
```

The tests seed a temporary database and index the included PDFs. They cover native PDF parsing, table values, English scanned-table extraction (if available), Arabic scanned OCR (if available), bilingual queries, multiple database sections, cross-source arithmetic, abstention, ACLs, SQL injection rejection, memory, API login, cross-session export isolation, and valid PDF/XLSX files. Tests automatically skip the OCR language cases if language packs are not installed.

The small gold set in evaluation/cases.json checks route, exact database values, expected document/page recall, comparison, scanned table cell value and abstention. The evaluator writes evaluation/results.json, including per-case checks and latency. A pass on 12 known cases measures this fixture, **not general model accuracy**. Re-run separately in Ollama + SQL Server mode, then collect an independent gold dataset with difficult scanned tables, paraphrases, mixed languages, out-of-scope questions, and role changes.

## 7. Add your own documents

1. Put authorized PDFs in data/documents/.
2. Register each in data/documents/manifest.json with **file**, **title**, **access** (public/staff), **topics** (catalog keys), and optional **ocr_language** (eng/ara; for bilingual pages omit or extend processing).
3. Update the trusted catalog in sql/catalog.py with additional metrics if necessary. The demo supports six metrics; arbitrary schemas are not guessed automatically.
4. Run the ingest command and restart the API. Inspect warnings. If changing a document's access policy, reingest and restart before serving again. Do not place sensitive real company documents into a shared demo location.
5. In production, make ingestion an authenticated background job and keep an immutable document version/hash, access rules, audit history, table cell coordinates, and re-index checkpoints.

## 8. Architecture and code map

See [ARCHITECTURE.md](ARCHITECTURE.md) for detailed workflow, quality plan, and deployment trade-offs.

```text
src/enterprise_ai_assistant/
  config.py                 environment and paths
  ingestion/                PDF parsing, Tesseract and ruled tables
  preprocessing/            normalized tokenization, page chunks
  retrieval/                RRF hybrid search (Qdrant in AI mode)
  sql/                      hierarchy/catalog and safe SQL compiler
  orchestration/            query planner, service, routing
  rag/                      source grounding, comparison, synthesis
  generation/               Ollama client and PDF/XLSX exporters
  security/                 local roles and bounded per-session memory
  api.py                    FastAPI, authorized endpoints
  web/index.html            responsive browser chat UI
  assets/                   Arabic export font and license
app/ui/                     optional Streamlit frontend
data/documents/             five synthetic PDFs + ACL manifest
sql/                        SSMS script
scripts/                    sample document generation
tests/                      integration and unit checks
evaluation/                 gold questions, evaluation runner
```

## 9. What's tested / not tested

The default offline path was executed in the build environment using Python 3.12, PyMuPDF, FastAPI, SQLite, Tesseract English and openpyxl. 14 of 15 tests passed; one Arabic OCR test was skipped (Arabic tessdata not installed in that environment). The English scanned table was actually extracted. All 12 defined demo evaluation cases passed on these synthetic fixtures. API endpoints and exported PDF/XLSX files were opened programmatically.

Ollama, BGE-M3, Qdrant, pyodbc/real SQL Server, Streamlit, Docker, Windows installation and Arabic OCR with the installed ara model were not available for a live end-to-end test here. Their integration source and configuration are included; activate and validate each on your machine. No GPU performance, enterprise-scale SLO, OCR accuracy or model quality guarantee is implied. Local sessions are in-memory, single-process and demo-only. See architecture for production hardening.
