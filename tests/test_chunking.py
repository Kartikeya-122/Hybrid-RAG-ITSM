import pytest

from rag.config import Settings
from rag.indexing.embedder import HashEmbedder
from rag.ingestion.chunking import get_chunker
from rag.ingestion.chunking.base import window_words, word_count
from rag.ingestion.chunking.semantic import split_sentences
from rag.ingestion.models import Chunk, Document, Section


def doc_with(*sections: Section) -> Document:
    return Document(source="x/doc.md", title="Doc", doc_type="md", sections=list(sections))


def test_window_overlap_math():
    text = " ".join(str(i) for i in range(10))  # 10 words
    pieces = window_words(text, size=4, overlap=1)  # step 3 -> starts 0,3,6
    assert pieces == ["0 1 2 3", "3 4 5 6", "6 7 8 9"]


def test_window_short_text_single_chunk_and_bad_overlap():
    assert window_words("a b c", 10, 2) == ["a b c"]
    with pytest.raises(ValueError):
        window_words("a b c d e", 3, 3)


def test_window_preserves_newlines():
    assert "\n" in window_words("a b\nc d e f g", 4, 1)[0]


def test_fixed_chunker_sizes():
    s = Settings(_env_file=None, chunk_size_words=20, chunk_overlap_words=5)
    doc = doc_with(Section(text=" ".join(["word"] * 100)))
    chunks = get_chunker("fixed", s).chunk(doc)
    assert len(chunks) > 1 and all(word_count(c.text) <= 20 for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)


def test_structure_chunker_keeps_headings_and_merges_tiny_sections():
    s = Settings(_env_file=None, chunk_size_words=50, chunk_overlap_words=5, chunk_min_words=10)
    big = " ".join(["alpha"] * 30)
    doc = doc_with(
        Section(heading="First", text=big),
        Section(heading="Tiny", text="short bit"),
        Section(heading="Second", text=big),
    )
    chunks = get_chunker("structure", s).chunk(doc)
    # Tiny is folded into First, and the merged chunk is labelled with BOTH headings
    assert [c.heading for c in chunks] == ["First / Tiny", "Second"]
    assert "short bit" in chunks[0].text


def test_structure_chunker_splits_oversized_section():
    s = Settings(_env_file=None, chunk_size_words=20, chunk_overlap_words=5, chunk_min_words=5)
    doc = doc_with(Section(heading="Huge", text=" ".join(["w"] * 80)))
    chunks = get_chunker("structure", s).chunk(doc)
    assert len(chunks) > 1 and all(c.heading == "Huge" for c in chunks)


def test_split_sentences_keeps_table_together():
    text = "First sentence. Second one.\n| a | b |\n| 1 | 2 |\nAfter table."
    units = split_sentences(text)
    assert "| a | b |\n| 1 | 2 |" in units
    assert units[0] == "First sentence."


def test_split_sentences_does_not_split_list_numbers():
    units = split_sentences("Causes\n1. Clock skew. Fix the clock.\n2. Bad cert. Replace it.")
    assert "1. Clock skew." in units and "2. Bad cert." in units
    assert "1." not in units and "2." not in units


def test_semantic_chunker_splits_on_topic_shift():
    s = Settings(
        _env_file=None, chunk_size_words=200, chunk_min_words=8, semantic_breakpoint_percentile=50
    )
    a = (
        "Printers jam when paper trays overflow. Printer toner needs replacing monthly. "
        "Printer queues clear after restarting the spooler service."
    )
    b = (
        "Firewall rules block port 443 traffic. Firewall changes need approval first. "
        "Firewall logs show denied connections daily."
    )
    doc = doc_with(Section(text=f"{a} {b}"))
    chunks = get_chunker("semantic", s, HashEmbedder()).chunk(doc)
    assert len(chunks) >= 2
    assert "Firewall" not in chunks[0].text.split("Printer queues")[0]  # topic A starts first
    assert any("Firewall" in c.text and "Printers" not in c.text for c in chunks)


def test_semantic_requires_embedder_and_unknown_strategy():
    s = Settings(_env_file=None)
    with pytest.raises(ValueError):
        get_chunker("semantic", s)
    with pytest.raises(ValueError):
        get_chunker("bogus", s)


def test_indexed_text_prefixes_title_and_heading():
    c = Chunk(id="1", text="body", source="s", title="T", heading="H")
    assert c.indexed_text == "T | H\nbody"
    assert Chunk(id="2", text="body", source="s", title="T").indexed_text == "T\nbody"
