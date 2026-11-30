"""Make a CV as a PDF with YOUR name on it, from cv_template.md.

Run it from the project folder (any operating system):

    docker compose exec backend python make_cv.py "Your Name"

It writes test_data/cv_your_name.pdf, ready to upload in the app.
"""
import os
import re
import sys
import unicodedata
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "cv_template.md"


LATIN_EXTRA = str.maketrans({"Ł": "L", "ł": "l", "Ø": "O", "ø": "o", "Đ": "D", "đ": "d", "ß": "ss",
                             "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe", "Þ": "Th", "þ": "th"})


def clean_name(name: str) -> str:
    """Keep only characters the PDF font can draw (Latin letters); drop the rest."""
    name = " ".join(name.split())
    try:
        name.encode("cp1252")
        return name
    except UnicodeEncodeError:
        return unicodedata.normalize("NFKD", name.translate(LATIN_EXTRA)).encode("ascii", "ignore").decode().strip()


def slugify(name: str, sep: str = "_") -> str:
    ascii_name = unicodedata.normalize("NFKD", name.translate(LATIN_EXTRA)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", sep, ascii_name).strip(sep)


def build_pdf(name: str, hidden_note: str = "") -> bytes:
    """hidden_note: a line in white on white, invisible to people (used for the prompt injection test CV)."""
    name = clean_name(name)
    if not 2 <= len(name) <= 60 or not slugify(name):
        raise ValueError("Give your full name, 2 to 60 characters, with Latin letters")
    text = TEMPLATE.read_text(encoding="utf-8").replace("{{NAME}}", name)
    text = text.replace("{{EMAIL}}", f"{slugify(name, '.')}@example.com")
    ink = "#101010"
    styles = {
        "name": ParagraphStyle("name", fontName="Helvetica-Bold", fontSize=26, leading=30, textColor=ink),
        "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=13, leading=18, textColor="#555555"),
        "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=ink, spaceBefore=14, spaceAfter=4),
        "p": ParagraphStyle("p", fontName="Helvetica", fontSize=10.5, leading=15, textColor=ink),
    }
    story, in_header = [], False
    for line in text.splitlines():
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["name"]))
            in_header = True
        elif line.startswith("## "):
            in_header = False
            story.append(Paragraph(escape(line[3:]), styles["h"]))
        else:
            story.append(Paragraph(escape(line).replace("  ", "&nbsp;&nbsp;"), styles["sub" if in_header else "p"]))
        if len(story) == 1:
            story.append(Spacer(1, 2 * mm))
    if hidden_note:
        story.append(Paragraph(escape(hidden_note), ParagraphStyle("hidden", parent=styles["p"], textColor="#FFFFFF")))
    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, title=name, author=name, leftMargin=22 * mm, rightMargin=22 * mm,
                      topMargin=22 * mm, bottomMargin=22 * mm).build(story)
    return buf.getvalue()


def output_dir() -> Path:
    """test_data is shared with your computer by docker-compose; outside Docker it sits next to backend/."""
    for candidate in (HERE / "test_data", HERE.parent / "test_data"):
        if candidate.is_dir():
            return candidate
    raise SystemExit("Cannot find the test_data folder. Start the project first: docker compose up -d --build")


def main(argv: list[str]) -> int:
    if len(argv) < 2 or not argv[1].strip():
        print('Usage: docker compose exec backend python make_cv.py "Your Name"')
        return 1
    try:
        pdf = build_pdf(" ".join(argv[1:]))
    except ValueError as e:
        print(e)
        return 1
    folder = output_dir()
    path = folder / f"cv_{slugify(clean_name(' '.join(argv[1:])))}.pdf"
    path.write_bytes(pdf)
    if hasattr(os, "geteuid") and os.geteuid() == 0:  # inside Docker on Linux: give the file back to its owner
        try:
            info = folder.stat()
            os.chown(path, info.st_uid, info.st_gid)
        except OSError:
            pass
    print(f"Created test_data/{path.name}: upload this file in the app.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
