import streamlit as st
from conftest import make_assessment
from streamlit.testing.v1 import AppTest

from paper_reviewer import assistant, config, model, references, ui

APP = model.__file__.replace("model.py", "app.py")
ABSTRACT = "We study sentence parsing and translation with a dialogue corpus. " * 3


def open_app(monkeypatch, tmp_path, trained):
    st.cache_data.clear()
    st.cache_resource.clear()
    monkeypatch.setattr(config, "MODELS", tmp_path)
    if trained:
        (tmp_path / model.MODEL_FILE).touch()
        monkeypatch.setattr(model, "load", lambda: trained)
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    return app


def test_setup_message_without_a_model(monkeypatch, tmp_path):
    assert "paper-reviewer train" in open_app(monkeypatch, tmp_path, None).warning[0].value


def test_match_then_assess(monkeypatch, tmp_path, tiny_model):
    calls = []
    monkeypatch.setattr(assistant, "similar_reviews", lambda *a: ([], None))
    monkeypatch.setattr(assistant, "assess", lambda *a: calls.append(a) or make_assessment())
    app = open_app(monkeypatch, tmp_path, tiny_model)
    app.text_input[0].input("Better parsing")
    app.text_area[0].input(ABSTRACT).run()
    assert not app.exception
    assert any("1. ACL" in m.value for m in app.markdown)
    assert not calls  # nothing is sent until the button is pressed
    app.button[0].click().run()
    assert not app.exception and len(calls) == 1
    assert "Assessment for ACL" in [s.value for s in app.subheader]
    assert any("Borderline" in m.value for m in app.markdown)


def test_light_markdown_keeps_bold_and_bullets_only():
    text = "Intro costs $5\n- **A:** below <b>\n* **B:** above"
    assert ui.light_markdown(text) == "Intro costs \\$5\n\n- **A\\:** below \\<b\\>\n\n- **B\\:** above"


def test_text_from_a_paper_cannot_change_the_page():
    row = ui.score_row("Novelty", 3, "<script>alert(1)</script>")
    assert "<script>" not in row and 'aria-label="3 out of 5"' in row
    assert ui.plain("costs $5 to $9 *now*") == r"costs \$5 to \$9 \*now\*"


def test_failed_assessment_is_reported(monkeypatch, tmp_path, tiny_model):
    def fail(*_):
        raise RuntimeError("not logged in")

    monkeypatch.setattr(assistant, "similar_reviews", lambda *a: ([], None))
    monkeypatch.setattr(assistant, "assess", fail)
    app = open_app(monkeypatch, tmp_path, tiny_model)
    app.text_input[0].input("Better parsing")
    app.text_area[0].input(ABSTRACT).run()
    app.button[0].click().run()
    assert "not logged in" in app.error[0].value


def test_find_references_works_without_the_venue_model(monkeypatch, tmp_path):
    paper = references.Reference("Review <b>tools</b>", ("A Author",), 2024, "About.", "https://e.org/1")
    asked = []
    monkeypatch.setattr(references, "find", lambda *a: asked.append(a) or ([paper], ["OpenAlex is busy."]))
    app = open_app(monkeypatch, tmp_path, None)
    app.text_area[0].input("My idea")
    app.text_input[0].input("peer review, scores")
    app.number_input[0].set_value(2021)
    app.button[0].click().run()
    assert not app.exception
    assert asked[0][:3] == ("My idea", ["peer review", "scores"], 2021)
    assert any("Review \\<b\\>tools" in m.value for m in app.markdown)
    assert "OpenAlex is busy." in [w.value for w in app.warning]
