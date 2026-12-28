
"""Tesseract wrapper. Grid-table OCR is deliberately conservative."""

import csv
import io
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from ..config import Settings


def available_languages(s: Settings):

    args = [s.tesseract_cmd, "--list-langs"]

    if s.tessdata_dir:
        args.extend(["--tessdata-dir", s.tessdata_dir])

    try:
        r = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=True
        )

        return {
            line.strip()
            for line in r.stdout.splitlines()
            if line.strip()
            and not line.startswith("List of available languages")
        }

    except (OSError, subprocess.SubprocessError):
        return set()


def ocr_image(image: Image.Image, s: Settings, lang: str, psm=6):

    with tempfile.TemporaryDirectory() as tmp:

        fp = Path(tmp) / "page.png"
        image.save(fp)

        args = [
            s.tesseract_cmd,
            str(fp),
            "stdout",
            "-l", lang,
            "--psm", str(psm)
        ]

        if s.tessdata_dir:
            args.extend(["--tessdata-dir", s.tessdata_dir])

        # Enable TSV output directly
        args.extend(["-c", "tessedit_create_tsv=1"])

        r = subprocess.run(
            args,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            check=True
        )

    # Validate TSV output
    reader = csv.DictReader(
        io.StringIO(r.stdout.lstrip("\ufeff")),
        delimiter="\t"
    )

    required_columns = {
        "block_num",
        "par_num",
        "line_num",
        "conf",
        "text"
    }

    if not required_columns.issubset(reader.fieldnames or []):
        raise RuntimeError(
            f"Tesseract did not return valid TSV output. "
            f"Details: {r.stderr}"
        )

    rows = list(reader)

    words = []
    confs = []
    last = None
    lines = []

    for row in rows:

        if not (row.get("text") or "").strip():
            continue

        key = (
            row["block_num"],
            row["par_num"],
            row["line_num"]
        )

        if last and key != last:
            lines.append(" ".join(words))
            words = []

        words.append(row["text"])
        last = key

        try:
            confidence = float(row["conf"])

            if confidence >= 0:
                confs.append(confidence)

        except (TypeError, ValueError):
            pass

    if words:
        lines.append(" ".join(words))

    text = "\n".join(lines)

    confidence = (
        sum(confs) / len(confs)
        if confs else 0
    )

    return text, confidence


def centers(indices):

    groups = []

    for n in indices:

        if groups and n <= groups[-1][-1] + 1:
            groups[-1].append(int(n))

        else:
            groups.append([int(n)])

    return [
        round(sum(g) / len(g))
        for g in groups
    ]


def extract_grid(image: Image.Image, s: Settings, lang: str):

    # Detect continuous horizontal and vertical table lines
    arr = np.asarray(image.convert("L")) < 115

    ys = centers(
        np.flatnonzero(arr.mean(axis=1) > .65)
    )

    if not 3 <= len(ys) <= 30:
        return []

    top, bottom = ys[0], ys[-1]

    xs = centers(
        np.flatnonzero(
            arr[top:bottom + 1, :].mean(axis=0) > .80
        )
    )

    if not 3 <= len(xs) <= 12 or bottom - top < 50:
        return []

    rows = []

    for y0, y1 in zip(ys, ys[1:]):

        if y1 - y0 < 18:
            return []

        row = []

        for x0, x1 in zip(xs, xs[1:]):

            if x1 - x0 < 25:
                return []

            cell_image = image.crop(
                (x0 + 4, y0 + 4, x1 - 4, y1 - 4)
            )

            text, conf = ocr_image(
                cell_image,
                s,
                lang,
                psm=7
            )

            row.append({
                "text": text.replace("\n", " ").strip(),
                "confidence": round(conf, 1)
            })

        rows.append(row)

    return rows
