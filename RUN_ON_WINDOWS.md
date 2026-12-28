# تشغيل المشروع لأول مرة على Windows

## المرحلة الأولى (Demo)

فكي ضغط الـ ZIP في فولدر جديد، افتحي VS Code على الفولدر الذي يحتوي على pyproject.toml، وافتحي Terminal من نوع PowerShell.

```powershell
uv sync
Copy-Item .env.example .env
uv run enterprise-ai-assistant doctor
uv run enterprise-ai-assistant setup
uv run enterprise-ai-assistant serve
```

افتحي http://127.0.0.1:8000 واختاري External / Public، واكتبي public-demo.
أو Employee / Staff واكتبي staff-demo. الحسابان تجريبيان محليان فقط.

ابدئي بسؤال: Compare 2025 customers in the annual report and database.
المفروض تشوفي رقم 12800 في قاعدة البيانات ورقم 12500 في التقرير، والفرق 300 مع المصادر. جربي تنزيل Excel وPDF.

## المرحلة الثانية (OCR)

لو عندك Tesseract، تأكدي من مكان الـ executable وملفات ara.traineddata وeng.traineddata. افتحي .env واضبطي TESSERACT_CMD وTESSDATA_DIR بمسارات جهازك ثم نفذي ingest. لو اللغة العربية مش متاحة هيتم استبعاد المستندات الممسوحة التي تحتاجها بدل تخمين النص.

## المرحلة الثالثة (LLM + Vector Search)

راجعي قسم Ollama في README.md. نزلي Ollama والموديل qwen2.5:3b وموديل الـ embeddings المسمى bge-m3، ثم فعّلي APP_MODE=ollama وثبتي الـ ai extra.

## المرحلة الرابعة (SQL Server)

لما الـ Demo والـ OCR والـ LLM يشتغلوا، هننفذ sql/01_demo_schema.sql داخل SSMS ونضبط اتصال read-only حقيقي. راجعي قسم SQL Server في README.md.

## الاختبارات

من Terminal تاني داخل نفس الفولدر:

```powershell
uv run pytest -v
uv run python evaluation/run_eval.py
```

لو ظهر error ابعتي الـ output بالتفصيل بدون أي credentials. ما تنفذيش كل المراحل مرة واحدة؛ شغّلي Demo الأول، وتأكدي إن الواجهة اشتغلت.
