
import json
import hashlib
import logging
import unicodedata
from pathlib import Path

import pymupdf as fitz
from PIL import Image

from .ocr import available_languages, ocr_image, extract_grid
from ..preprocessing.chunking import chunks
from ..config import Settings
from ..sql.catalog import CATALOG


log = logging.getLogger(__name__)


def extract_text_from_pdf(file_path: str) -> list[dict]:

    with fitz.open(file_path) as document:

        return [
            {
                "page_number": i,
                "text": page.get_text("text")
            }
            for i, page in enumerate(document, 1)
        ]


def ingest(s: Settings):

    manifest = json.loads(
        (s.documents / "manifest.json").read_text(encoding="utf-8")
    )

    langs = available_languages(s)

    selected = "+".join(
        x for x in s.ocr_lang.split("+")
        if x in langs
    )

    warnings = []
    items = []

    if set(s.ocr_lang.split("+")) - langs:
        warnings.append(
            "Some requested OCR language packs are unavailable; "
            "scanned extraction may be incomplete."
        )

    def add(
        entry, num, text, method, kind,
        confidence=None, cells=None
    ):

        if not text.strip():
            return

        item = {
            "document": entry["file"],
            "title": entry["title"],
            "page": num,
            "text": text,
            "access": entry["access"],
            "topics": entry["topics"],
            "method": method,
            "kind": kind,
            "confidence": confidence,
            "cells": cells
        }

        item["id"] = hashlib.sha256(
            json.dumps(
                item,
                sort_keys=True,
                ensure_ascii=False
            ).encode()
        ).hexdigest()[:24]

        items.append(item)

    for entry in manifest:

        name = entry["file"]

        # Validate document metadata
        if (
            Path(name).name != name
            or Path(name).suffix.lower() != ".pdf"
            or entry["access"] not in {"public", "staff"}
            or any(t not in CATALOG for t in entry["topics"])
        ):
            raise ValueError("Invalid document manifest")

        path = (s.documents / name).resolve()

        if not path.is_relative_to(s.documents.resolve()):
            raise ValueError("Invalid document location")

        try:

            with fitz.open(path) as doc:

                if doc.needs_pass:
                    raise ValueError(
                        "Encrypted PDF needs authorized preprocessing"
                    )

                for num, p in enumerate(doc, 1):

                    raw = unicodedata.normalize(
                        "NFKC",
                        p.get_text("text")
                    )

                    # ======================================
                    # Searchable PDF
                    # ======================================

                    if len(raw.strip()) >= 30:

                        for c in chunks(raw):
                            add(entry, num, c, "native", "text")

                        try:

                            for table in p.find_tables().tables:

                                grid = table.extract()

                                if len(grid) < 2:
                                    continue

                                head = [
                                    str(x or "")
                                    for x in grid[0]
                                ]

                                for row in grid[1:]:

                                    vals = [
                                        str(x or "")
                                        for x in row
                                    ]

                                    add(
                                        entry,
                                        num,
                                        " | ".join(
                                            f"{h}: {v}"
                                            for h, v in zip(head, vals)
                                        ),
                                        "native",
                                        "table",
                                        cells=dict(zip(head, vals))
                                    )

                        except Exception:

                            warnings.append(
                                f"{name} p{num}: "
                                "native table extraction failed"
                            )

                    # ======================================
                    # Scanned PDF
                    # ======================================

                    else:

                        required = entry.get("ocr_language", "")

                        if not selected or (
                            required and required not in langs
                        ):

                            warnings.append(
                                f"{name} p{num}: "
                                "required OCR language unavailable; "
                                "page skipped"
                            )

                            continue

                        # Render page at 300 DPI
                        pix = p.get_pixmap(
                            dpi=300,
                            alpha=False
                        )

                        image = Image.frombytes(
                            "RGB",
                            (pix.width, pix.height),
                            pix.samples
                        )

                        try:

                            # Scanned table extraction
                            grid = extract_grid(
                                image,
                                s,
                                required or selected
                            )

                            if grid:

                                head = [
                                    c["text"]
                                    for c in grid[0]
                                ]

                                if (
                                    any(not h for h in head)
                                    or len(set(head)) != len(head)
                                    or min(
                                        c["confidence"]
                                        for c in grid[0]
                                    ) < 65
                                ):

                                    warnings.append(
                                        f"{name} p{num}: "
                                        "uncertain OCR table headers; "
                                        "review required"
                                    )

                                else:

                                    for row in grid[1:]:

                                        conf = min(
                                            c["confidence"]
                                            for c in row
                                        )

                                        vals = [
                                            c["text"]
                                            for c in row
                                        ]

                                        if conf >= 65 and all(vals):

                                            add(
                                                entry,
                                                num,
                                                " | ".join(
                                                    f"{h}: {v}"
                                                    for h, v in zip(
                                                        head, vals
                                                    )
                                                ),
                                                "ocr",
                                                "table",
                                                conf,
                                                dict(zip(head, vals))
                                            )

                                        else:

                                            warnings.append(
                                                f"{name} p{num}: "
                                                "uncertain OCR table "
                                                "row withheld"
                                            )

                            # Scanned text extraction
                            else:

                                # Use bilingual OCR for Arabic
                                # pages that may contain English text.
                                ocr_language = (
                                    selected
                                    if required == "ara"
                                    else (required or selected)
                                )

                                # PSM 11 performed best on the
                                # Arabic demonstration document.
                                psm = 11 if required == "ara" else 6

                                text, conf = ocr_image(
                                    image,
                                    s,
                                    ocr_language,
                                    psm=psm
                                )

                                if conf >= 65:

                                    for c in chunks(text):

                                        add(
                                            entry,
                                            num,
                                            c,
                                            "ocr",
                                            "text",
                                            round(conf, 1)
                                        )

                                else:

                                    warnings.append(
                                        f"{name} p{num}: "
                                        "low OCR confidence; "
                                        "page withheld"
                                    )

                        except Exception:

                            warnings.append(
                                f"{name} p{num}: "
                                "OCR failed; page withheld"
                            )

        except Exception as ex:

            warnings.append(
                f"{name}: ingestion failed "
                f"({type(ex).__name__})"
            )

    # ======================================
    # Save processed document index
    # ======================================

    s.index.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    payload = {
        "chunks": items,
        "warnings": warnings,
        "manifest_sha256": hashlib.sha256(
            (s.documents / "manifest.json").read_bytes()
        ).hexdigest()
    }

    temp = s.index.with_suffix(".tmp")

    temp.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temp.replace(s.index)

    log.info(
        "ingestion completed: %s chunks, %s warnings",
        len(items),
        len(warnings)
    )

    return payload


def load_index(s):

    if not s.index.exists():

        raise RuntimeError(
            "Run enterprise-ai-assistant setup before serving"
        )

    data = json.loads(
        s.index.read_text(encoding="utf-8")
    )

    current = hashlib.sha256(
        (s.documents / "manifest.json").read_bytes()
    ).hexdigest()

    if current != data.get("manifest_sha256"):

        raise RuntimeError(
            "Document manifest changed; "
            "rerun ingestion and restart"
        )

    return data
