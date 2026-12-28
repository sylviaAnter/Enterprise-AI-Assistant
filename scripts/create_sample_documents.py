"""Generate original, fictional, bilingual sample PDFs. No external data."""
from pathlib import Path
import json
import pymupdf as fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"data"/"documents"
OUT.mkdir(parents=True, exist_ok=True)
manifest=[]
FONT_ARCHIVE=fitz.Archive(str(ROOT/"src"/"enterprise_ai_assistant"/"assets"))
CSS_AR="@font-face {font-family: Arabic; src: url(NotoSansArabic-Regular.ttf);} body {font-family: Arabic; font-size: 15px;}"

def make(name, title, access, topics, pages, scan=False, lang="eng"):
    doc=fitz.open()
    for heading, paragraphs, table in pages:
        p=doc.new_page(width=595, height=842)
        p.insert_htmlbox(fitz.Rect(45,35,550,130), f"<h1 dir='auto'>{heading}</h1>", css=CSS_AR if lang=="ara" else "body {font-size: 17px; color: #17365e;}",archive=FONT_ARCHIVE)
        y=135
        for paragraph in paragraphs:
            p.insert_htmlbox(fitz.Rect(45,y,550,y+85), f"<div dir='auto'>{paragraph}</div>",css=CSS_AR if lang=="ara" else "body {font-size: 15px;}",archive=FONT_ARCHIVE)
            y+=95
        if table:
            widths=[(505/len(table[0]))]*len(table[0])
            h=38
            for i,row in enumerate(table):
                for j,cell in enumerate(row):
                    x=45+sum(widths[:j])
                    r=fitz.Rect(x,y+i*h,x+widths[j],y+(i+1)*h)
                    p.draw_rect(r, color=(0,0,0),width=1.1,fill=(0.91,0.94,0.98) if i==0 else None)
                    p.insert_htmlbox(r+ (5,5,-5,-5),f"<div dir='auto'>{cell}</div>",css="body {font-size: 14px;}")
        p.insert_text((45,806),"Fictional demonstration data | Not a real company report",fontsize=9)
    if scan:
        raster=fitz.open()
        for p in doc:
            pix=p.get_pixmap(dpi=220)
            q=raster.new_page(width=p.rect.width,height=p.rect.height)
            q.insert_image(q.rect, pixmap=pix)
        doc.close()
        doc=raster
    doc.save(OUT/name,garbage=4,deflate=True)
    doc.close()
    manifest.append({"file":name,"title":title,"access":access,"topics":topics,"ocr_language":lang})

make("annual_report_en.pdf","Annual report 2025 | التقرير السنوي","public",["customers","revenue"],[
 ("Annual report 2025",["The fictional organization reported 12,500 registered customers in 2025. The report was prepared using a provisional year-end snapshot.",
 "The final database is maintained separately and may contain later revisions."],None),
 ("Financial highlights",["Reported annual revenue is denominated in Egyptian pounds (EGP)."],[
 ["Metric","2024","2025"],["Registered customers","10000","12500"],["Revenue (EGP)","5000000","6300000"]])
])
make("operations_ar.pdf","تقرير العمليات | Operations report","public",["usage","uptime"],[
 ("تقرير العمليات لعام 2025",["بلغ عدد معاملات الخدمات في عام 2025 نحو 27500 معاملة.","بلغت نسبة جاهزية الخدمة 99.6 بالمئة في عام 2025."],None)
],lang="ara")
make("scanned_statistics_en.pdf","Scanned statistics | إحصاءات ممسوحة","public",["usage","uptime"],[
 ("Operations statistics 2025",["The table records annual service usage and uptime."],[
 ["Metric","2024","2025"],["Transactions","21000","27500"],["Uptime (%)","99.1","99.6"]])
],scan=True)
make("scanned_ar.pdf","ملخص ممسوح | Scanned Arabic summary","public",["customers"],[
 ("ملخص إحصائي",["عدد العملاء المسجلين في عام 2024 هو 10000 عميل.","هذا التقرير تجريبي وليس خاصا بأي شركة حقيقية."],None)
],scan=True,lang="ara")
make("staff_finance.pdf","Internal finance | مالية داخلية","staff",["expenses"],[
 ("Internal finance summary",["Restricted to authorized staff. The internal expense forecast for 2025 was 4,000,000 EGP."],[
 ["Metric","2024","2025"],["Expenses EGP","3300000","4000000"]])
])
(OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
print(f"Created {len(manifest)} fictional PDFs.")
