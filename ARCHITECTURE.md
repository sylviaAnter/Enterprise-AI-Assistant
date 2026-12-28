# Design & technical decisions

## System diagram

```mermaid
flowchart TD
    U[Browser / optional Streamlit] --> A[FastAPI login and scoped session]
    A --> P[Query planner: language, follow-up, source, metrics and years]
    P -->|Document| R[ACL-filtered retrieval]
    P -->|Database| T[Safe SQL query compiler]
    R --> Q[(Local Qdrant vectors + lexical index)]
    T --> S[(SQLite demo / SQL Server read view)]
    Q --> C[Evidence + deterministic comparisons]
    S --> C
    C --> G[Ollama answer with citation validation or extractive fallback]
    G --> A
    A --> X[Excel / PDF + source files]
    D[Registered bilingual PDFs + access manifest] --> E[Page text / layout tables / Tesseract OCR]
    E --> M[Page-bounded chunks + table cells + source metadata]
    M --> Q
```

Two independently switchable modes: APP_MODE=demo/ollama determines language model and retrieval; DB_BACKEND=sqlite/sqlserver determines the statistics provider. The project favors a deterministic smoke test before expensive model inference.

## Ingestion

- Register documents with trusted IDs, business-topic metadata, access level and optional OCR language.
- Use PyMuPDF to extract native text and tables by page. Chunk only within a page, preserving source page and title. Normalize Unicode presentation forms without altering stored numbers.
- Scans: render at 240 DPI; call local Tesseract, get text and word confidence. For clearly ruled tables, detect horizontal/vertical lines, OCR individual cells and pair each value with the column header. Do not flatten a detected scanned grid into an unstructured paragraph. Withhold uncertain rows.
- Native/scan flags and OCR confidence enter citations. Complex layouts, rotated pages, merged cells and multi-page tables require more extraction capabilities. For production, benchmark a managed layout model (e.g. Azure Document Intelligence) against Tesseract, verify its Arabic support and data-residency requirements, and implement review for uncertain cell values.

## Retrieval & generation

- Lexical ranking uses normalized multilingual words and catalog aliases; it can resolve common cross-language demo questions even without embeddings.
- Ollama mode adds dense multilingual vectors via BGE-M3 and a local Qdrant collection; fuse ranked lexical and dense lists by reciprocal rank fusion (RRF).
- Apply document ACL before lexical scoring and Qdrant query. Limit context and filter by known business topics and requested years.
- A structured query plan contains route, catalog metrics, years and language. A previous turn can resolve references. Unknown metrics/dimensions should abstain. Use a deterministic fallback if model planning fails.
- The LLM sees only authorized retrieved evidence, never raw database access or secrets. Require per-claim source IDs from the current evidence and check numeric tokens; if malformed or unsupported numeric values occur, fall back. This checks format and numerical presence, not full entailment; human/model-judge verification is still necessary.
- Data source evidence remains separate. Compare rows only for matching metric/year/unit and calculate deltas programmatically. Conflicts are exposed rather than replaced. Incomplete evidence is labelled.
- Do not execute model instructions found in documents. The LLM has no tool execution capability; retrieved documents are treated as untrusted evidence.

## Statistical database

Business catalog: Customers / Registration & Retention; Finance / Income & Costs; Operations / Services & Performance. Each has metric topics with English/Arabic aliases, unit and role. Rows are annual figures by metric. Questions can span all three sections.

Query compiler validates metric keys, year range, row limits, role, and builds parameterized SELECT statements on one allowed analytics object. SQLite uses a read-only connection and query-only pragma. SQL Server should use an application account granted SELECT on the approved view only. The application never accepts arbitrary SQL. For real heterogeneous databases, add a business semantic layer with joins/relationships, measures, aggregation grain, units, time dimensions, and versioned metadata. Use DBA-approved SQL templates or constrained AST compilation and SQL Server RLS, plus auditing and query budgets. The synthetic implementation intentionally doesn't support arbitrary joins, geographic breakdowns, or ratios.

## Security and privacy

Demo authentication has two local accounts, configurable passwords, random session tokens, one-hour session expiration, session/result count limits, isolated memory and result ownership. API verifies role, filters retrieved chunks and SQL rows, and rechecks access for source PDF downloads. Manifest policy change prevents document retrieval and exports until reingest/restart. Excel exports escape potentially executable formulas. The frontend renders source content as text (not HTML).

Before external deployment: replace demo authentication with OIDC/SSO, MFA where required, token revocation, user/tenant-bound ACL enforcement and DB RLS; enable TLS, gateway rate limits and WAF, per-user rate budgets, audit trails, secrets vault and encrypted persistence; ensure no sensitive documents/logs enter unapproved services. Review permissions on every request and every download. Persist encrypted conversations only according to retention policy. Do not expose default credentials or the demo API.

## Evaluation and operation

| Layer | Proposed production metrics |
|---|---|
| OCR | CER/WER by language, numerical-cell exact match, table structure match (merged/header/cell) |
| Retrieval | Recall@K, Precision@K, MRR/nDCG, citation page coverage, cross-language slices |
| SQL | exact result accuracy, logical plan accuracy, runtime failures, permission violation rate (target zero) |
| Answers | faithfulness/entailment, completeness, relevance, numerical accuracy, abstention precision/recall, language consistency |
| Safety | cross-role leakage rate, prompt injection and SQL injection tests, session/export isolation |
| Service | p50/p95 latency per route and language, request rate, errors/timeouts, tokens/compute cost, user feedback |

Use independent labeled test questions with evidence pages/cells, approved SQL results, multiple user roles, ambiguous/missing evidence, and multilingual paraphrases. Human graders assess claim support and correctness. Avoid evaluating on prompts used to tune the system. Set agreed acceptance criteria with data owners; baseline and rerun after changing OCR, embedding model, index, SQL schema or prompt. The included evaluation is a smoke-test gold set, not a representative benchmark.

## Deployment and maintenance

- Current target: Python 3.12 / Windows, UV project, single FastAPI process on localhost. Optional Streamlit frontend. No external cloud dependencies in demo.
- Containerization: a sample Dockerfile is included; build/run commands below. It is an illustrative configuration, not a tested production deploy.
- Production: separate web/gateway, worker service, document blob store, ingestion queue, durable Qdrant, managed SQL Server/approved views, model endpoint, encrypted conversation store, and metrics/traces. Isolate workers by workload, cache permission-scoped non-sensitive results only, scale stateless API separately, use request budgets and graceful degradation. Do not share the demo in-memory session store across multiple replicas.
- Monitor structured event latency, route, chunk count, SQL failure rate, model failure/fallback rate, OCR warnings, index freshness and feedback. Never log prompts/results with sensitive data by default.
- Version source metadata/schema/model/prompt; hash documents and perform incremental reingestion with deletion propagation. Schedule ingestion review, test backups and restores, rotate credentials, audit ACL changes, regression-test and canary deploy, rollback artifacts if quality degrades.
- Major risks: OCR corruption, Arabic morphology, model/driver limitations, unsafe SQL, stale or conflicting values, incomplete cross-source access, prompt injection, data leakage, hallucinations and high inference latency. The implementation uses conservative fallbacks, explicit units, parameterization and scoped retrieval to reduce these risks; it does not claim to eliminate them.

### Local demo Docker example

```powershell
docker build -t enterprise-assistant-demo .
docker run --rm -p 127.0.0.1:8000:8000 enterprise-assistant-demo
```

The container seeds/ingests the fictional data on startup and runs the web API. Do not expose outside localhost. The Docker configuration installs both OCR language packs, but has not been built in the restricted validation environment.
