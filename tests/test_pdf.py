import pymupdf
import pytest

from paper_reviewer.pdf import UnreadablePaper, find_abstract, read_pdf


def make_pdf(title="A Study of Things", body="word " * 400):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 80), title, fontsize=20)
    page.insert_text((72, 110), "Abstract", fontsize=11)
    page.insert_textbox((72, 120, 520, 200), "We study many things carefully.", fontsize=10)
    page.insert_text((72, 220), "1 Introduction", fontsize=11)
    page.insert_textbox((72, 230, 520, 780), body, fontsize=9)
    return doc.tobytes()


def test_read_pdf_from_bytes_and_path(tmp_path):
    data = make_pdf()
    path = tmp_path / "p.pdf"
    path.write_bytes(data)
    for paper in (read_pdf(data), read_pdf(str(path))):
        assert paper.title == "A Study of Things"
        assert paper.abstract == "We study many things carefully."
        assert "word word" in paper.text


def test_unreadable_files_give_a_clear_error(tmp_path):
    for bad in (b"not a pdf", make_pdf(body=""), str(tmp_path / "missing.pdf")):
        with pytest.raises(UnreadablePaper):
            read_pdf(bad)


def test_abstract_joins_split_words_and_has_a_fallback():
    assert find_abstract("ABSTRACT\nA convo-\nlution net.\n1 INTRODUCTION\nHi") == "A convolution net."
    assert find_abstract("No heading here. " * 200).startswith("No heading here.")
