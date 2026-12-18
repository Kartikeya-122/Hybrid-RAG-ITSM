"""The UI's pure helpers (ui/ is a standalone app, not part of the rag package)."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "render", Path(__file__).parents[1] / "ui" / "render.py"
)
render = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(render)


def test_citations_become_links_to_source_cards():
    text = "Within 30 minutes [1][3]. Approved by the eCAB [2]."
    assert render.link_citations(text) == (
        "Within 30 minutes [[1]](#source-1)[[3]](#source-3). Approved by the eCAB [[2]](#source-2)."
    )


def test_source_label_includes_section_and_page():
    src = {"number": 2, "source": "access/sso.pdf", "heading": "Clock skew", "page": 3}
    assert render.source_label(src) == "[2] access/sso.pdf > Clock skew (p.3)"
    assert render.source_label({"number": 1, "source": "a.md"}) == "[1] a.md"


def test_every_refusal_reason_has_an_explanation():
    from rag.generation.answerer import REFUSALS

    assert set(REFUSALS) == set(render.REASONS)


def test_injected_markdown_image_is_shown_as_text_not_loaded():
    out = render.link_citations("Paused [1]. ![b](https://t.attacker.example/x.png?q=secret)")
    assert "![" not in out and "](https" not in out
    assert out.startswith("Paused [[1]](#source-1).")
