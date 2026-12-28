"""Environment configuration. Never commit a real .env file."""
from dataclasses import dataclass
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[2]


def read_env(path: Path):
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


@dataclass
class Settings:
    root: Path = ROOT
    mode: str = "demo"
    db_backend: str = "sqlite"
    ollama_url: str = "http://127.0.0.1:11434"
    chat_model: str = "qwen2.5:3b"
    embed_model: str = "bge-m3"
    tesseract_cmd: str = "tesseract"
    tessdata_dir: str = ""
    ocr_lang: str = "ara+eng"
    public_password: str = "public-demo"
    staff_password: str = "staff-demo"
    sqlserver_connection: str = ""

    @classmethod
    def load(cls):
        read_env(ROOT / ".env")
        s = cls(**{k: os.environ.get(v, getattr(cls(), k)) for k, v in {
            "mode":"APP_MODE", "db_backend":"DB_BACKEND", "ollama_url":"OLLAMA_URL",
            "chat_model":"CHAT_MODEL", "embed_model":"EMBED_MODEL",
            "tesseract_cmd":"TESSERACT_CMD", "tessdata_dir":"TESSDATA_DIR",
            "ocr_lang":"OCR_LANG", "public_password":"PUBLIC_PASSWORD",
            "staff_password":"STAFF_PASSWORD", "sqlserver_connection":"SQLSERVER_CONNECTION"
        }.items()})
        if s.mode not in {"demo", "ollama"} or s.db_backend not in {"sqlite", "sqlserver"}:
            raise ValueError("Invalid APP_MODE or DB_BACKEND")
        return s

    @property
    def documents(self): return self.root / "data" / "documents"
    @property
    def index(self): return self.root / "data" / "processed" / "chunks.json"
    @property
    def database(self): return self.root / "data" / "processed" / "statistics.sqlite"
