"""Page-bounded overlapping chunks. Preserve numbers and original source text."""
import re
import unicodedata

def normalize(text: str):
    text=unicodedata.normalize("NFKC", text).lower()
    text=re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    return text.translate(str.maketrans("أإآىة٠١٢٣٤٥٦٧٨٩","ااايه0123456789"))

def tokenize(text):
    return re.findall(r"[^\W_]+",normalize(text),flags=re.UNICODE)

def chunks(text: str, size=150, overlap=30):
    words=text.split()
    for start in range(0,len(words),size-overlap):
        part=words[start:start+size]
        if part: yield " ".join(part)
        if start+size>=len(words): break
