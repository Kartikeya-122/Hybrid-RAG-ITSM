from pathlib import Path

import pytest

from rag.ingestion.loaders import load_corpus, load_document

CORPUS = Path(__file__).resolve().parent.parent / "data" / "corpus"


def test_markdown_sections_and_title(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("# My Title\n\nintro text\n\n## Part One\n\nbody one\n\n## Part Two\n\nbody two\n")
    doc = load_document(f, tmp_path)
    assert doc.title == "My Title"
    assert [s.heading for s in doc.sections] == [None, "Part One", "Part Two"]
    assert "My Title" not in doc.sections[0].text  # H1 is metadata, not body


def test_text_all_caps_headings(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("MY DOC\n\nintro\n\nSECOND PART\n\ntext here\n")
    doc = load_document(f, tmp_path)
    assert doc.title == "My Doc"
    assert any(s.heading == "Second Part" for s in doc.sections)


def test_text_plain_short_standalone_lines_are_headings(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text(
        "TITLE HERE\n\nIntro sentence ends here.\n\nCommon causes\n\n1. First thing.\n2. Second.\n"
    )
    doc = load_document(f, tmp_path)
    assert [s.heading for s in doc.sections] == [None, "Common causes"]
    assert "1. First thing." in doc.sections[1].text  # list items are not headings


def test_html_strips_tags_and_scripts(tmp_path):
    f = tmp_path / "a.html"
    f.write_text(
        "<html><head><title>T</title></head><body><script>evil()</script>"
        "<h1>T</h1><h2>Sec</h2><p>Hello <b>world</b></p></body></html>"
    )
    doc = load_document(f, tmp_path)
    assert doc.title == "T"
    assert doc.sections[0].heading == "Sec"
    assert "evil" not in doc.text and "<b>" not in doc.text and "Hello world" in doc.text


def test_real_corpus_loads_every_format():
    docs = load_corpus(CORPUS)
    kinds = {d.doc_type for d in docs}
    assert kinds == {"md", "txt", "html", "pdf"}
    assert len(docs) >= 30
    assert all(d.sections and d.title for d in docs)
    pdf = next(d for d in docs if d.doc_type == "pdf")
    assert pdf.sections[0].page == 1


@pytest.mark.parametrize("name", ["README.md"])
def test_readme_skipped(name):
    assert all(d.source != name for d in load_corpus(CORPUS))
