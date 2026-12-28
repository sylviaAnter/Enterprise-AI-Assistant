# Validation results recorded during packaging

Environment: Python 3.12.16 on Linux, PyMuPDF 1.26.6, FastAPI 0.141.1, SQLite, Tesseract English, openpyxl and HTTPX TestClient.

Executed using installed packages with PYTHONPATH=src (normal user setup uses uv sync).

- `python -m enterprise_ai_assistant setup`: indexed 9 chunks; English scanned table extracted, Arabic scanned PDF withheld because Arabic Tesseract language data was unavailable.
- `python -m unittest discover -s tests -v`: 15 discovered; 14 passed, 1 skipped (Arabic OCR).
- `python evaluation/run_eval.py`: 12/12 known fictional cases passed; inspect evaluation/results.json. This is not general system accuracy.
- PDF/XLSX export responses were validated by opening actual files in PyMuPDF/openpyxl. Arabic native text was extracted correctly from the included searchable Arabic operations report.
- All Python modules compiled successfully. The web route was returned by FastAPI TestClient; no interactive browser walkthrough was performed here.

Not executed live: real SQL Server/ODBC, model inference and Qdrant, Arabic OCR using the ara language pack, Docker build, optional Streamlit interface, Windows package installation. Those are documented integration steps requiring the target environment. No production security or scalability certification is claimed.
