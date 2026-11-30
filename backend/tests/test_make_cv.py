"""make_cv.py: the script that gives every student a CV PDF with their own name."""
from io import BytesIO

import pytest
from pypdf import PdfReader

from make_cv import build_pdf, clean_name, slugify


def first_lines(pdf: bytes) -> list[str]:
    return PdfReader(BytesIO(pdf)).pages[0].extract_text().splitlines()


def test_name_is_the_first_line_and_the_email_follows():
    lines = first_lines(build_pdf("Mario Rossi"))
    assert lines[0] == "Mario Rossi"
    assert "mario.rossi@example.com" in lines[2]


def test_accents_and_extra_spaces():
    assert first_lines(build_pdf("  Zoë   Müller "))[0] == "Zoë Müller"
    assert slugify("Zoë Müller") == "zoe_muller"


def test_letters_the_font_cannot_draw_are_transliterated():
    assert clean_name("Łukasz Żółć") == "Lukasz Zolc"


def test_bad_names_are_rejected():
    for bad in ("", "x", "李雷", "a" * 61):
        with pytest.raises(ValueError):
            build_pdf(bad)


def test_the_pdf_is_a_real_pdf_the_app_accepts():
    assert build_pdf("Mario Rossi").startswith(b"%PDF")
