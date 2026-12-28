"""Generate exports from the server-owned result, never arbitrary client content."""
from io import BytesIO
import html
import json
from pathlib import Path
import pymupdf as fitz
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def excel(result):
    wb=Workbook()
    def sheet(name,headers,rows,rtl=False):
        sh=wb.create_sheet(name)
        sh.sheet_view.rightToLeft=rtl
        sh.append(headers)
        for row in rows:
            # Prevent spreadsheet formula injection from document-derived content.
            sh.append([("'" + x if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@")) else x) for x in row])
        for cell in sh[1]:
            cell.font=Font(bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="17365E")
        sh.freeze_panes="A2"
        sh.auto_filter.ref=sh.dimensions
        for col in sh.columns:
            width=min(85,max(16,max(len(str(c.value or "")) for c in col)+2))
            sh.column_dimensions[col[0].column_letter].width=width
            for cell in col[1:]: cell.alignment=Alignment(wrap_text=True,vertical="top")
        return sh
    wb.remove(wb.active)
    ar=result["language"]=="ar"
    sheet("Answer",["Field","Value"],[["Question",result["question"]],["Answer",result["answer"]],["Method",result["answer_method"]],["Warnings","; ".join(result["errors"])]],ar)
    sheet("Database",["Source","Section","Subsection","Topic","Arabic","Year","Value","Unit"],
          [[r[k] for k in ("source","section","subsection","topic","topic_ar","year","value","unit")] for r in result["rows"]])
    sheet("Comparisons",["Type","Metric","Year","Left","Right","Difference","Unit","Sources"],
          [[c[k] for k in ("kind","metric","year","left","right","difference","unit")]+[", ".join(c["sources"])] for c in result["comparisons"]])
    sheet("Documents",["Source","Document","Page","Method","Kind","OCR confidence","Evidence"],
          [[d[k] for k in ("source","document","page","method","kind","confidence","text")] for d in result["documents"]])
    sheet("Provenance",["Field","Value"],[[k,json.dumps(v,ensure_ascii=False) if not isinstance(v,str) else v] for k,v in (result["database"] or {}).items()])
    buf=BytesIO(); wb.save(buf); return buf.getvalue()

def pdf(result):
    doc=fitz.open()
    ar=result["language"]=="ar"
    direction="rtl" if ar else "ltr"
    archive=fitz.Archive(str(Path(__file__).resolve().parents[1]/"assets"))
    css="@font-face {font-family: Arabic; src: url(NotoSansArabic-Regular.ttf);} body {font-family: Arabic, sans-serif; font-size: 11px; line-height: 1.4; color:#152b42;}"
    title="تقرير المساعد الذكي" if ar else "Enterprise Assistant Report"
    blocks=[title,result["question"],result["answer"]]
    if result["rows"]:
        blocks.append("Database evidence / أدلة قاعدة البيانات")
        blocks.extend(f"[{r['source']}] {r['section']} / {r['subsection']} / {r['topic']} | {r['year']} | {r['value']:,.12g} {r['unit']}" for r in result["rows"])
        if result["database"]: blocks.append("Database object: "+result["database"]["object"])
    if result["documents"]:
        blocks.append("Document evidence / أدلة المستندات")
        blocks.extend(f"[{d['source']}] {d['document']} | page {d['page']} | {d['method']}\n{d['text']}" for d in result["documents"])
    if result["errors"]: blocks.append("Warnings: "+"; ".join(result["errors"]))
    p=None; y=0
    def newpage():
        q=doc.new_page(width=595,height=842)
        q.insert_text((42,815),f"Enterprise Assistant | {len(doc)}",fontsize=9,color=(.3,.4,.5))
        return q,42
    p,y=newpage()
    for block in blocks:
        # Keep each rendered block bounded, using story layout for Arabic shaping.
        for line in block.splitlines():
            words=line.split()
            for start in range(0,len(words),55):
                text=" ".join(words[start:start+55])
                if not text: continue
                markup=f"<div dir='{direction}'>{html.escape(text)}</div>"
                if y>710: p,y=newpage()
                spare,scale=p.insert_htmlbox(fitz.Rect(42,y,553,775),markup,css=css,archive=archive,scale_low=1)
                if spare<0:
                    p,y=newpage()
                    spare,scale=p.insert_htmlbox(fitz.Rect(42,y,553,775),markup,css=css,archive=archive,scale_low=.5)
                if spare<0: raise ValueError("PDF layout could not fit evidence")
                y=775-spare+8
    output=doc.tobytes(garbage=4,deflate=True)
    doc.close()
    return output
