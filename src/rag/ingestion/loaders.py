"""Multi-format loaders. Each turns a file into a normalised Document.

Normalisation matters: embeddings and BM25 both degrade on markup noise
(HTML tags, repeated whitespace, hyphenated PDF line breaks).
"""

from __future__ import annotations

import re
from pathlib import Path

from bs4 import BeautifulSoup, Comment
from pypdf import PdfReader

from rag.ingestion.models import Document, Section

SUPPORTED = {".md", ".txt", ".html", ".pdf"}
_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
# Plain-text headings in our corpus are ALL CAPS lines on their own.
_CAPS_HEADING = re.compile(r"^[A-Z][A-Z0-9 ,()/&'-]{3,}$")


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _sections_from_lines(lines: list[str], is_heading) -> list[Section]:
    """Group lines into sections; text before the first heading has heading=None."""
    sections: list[Section] = []
    heading: str | None = None
    buf: list[str] = []

    def flush() -> None:
        body = _clean("\n".join(buf))
        if body:
            sections.append(Section(heading=heading, text=body))

    for line in lines:
        h = is_heading(line)
        if h is not None:
            flush()
            heading, buf = h, []
        else:
            buf.append(line)
    flush()
    return sections


def load_markdown(path: Path, source: str) -> Document:
    raw = path.read_text("utf-8")
    lines = raw.splitlines()

    def is_heading(line: str) -> str | None:
        m = _HEADING.match(line)
        return m.group(2) if m else None

    title = next((is_heading(ln) for ln in lines if is_heading(ln)), path.stem)
    # Drop the H1 title line itself from the body: it is metadata, not content.
    body_lines = [ln for ln in lines if not (_HEADING.match(ln) and ln.startswith("# "))]
    return Document(
        source=source,
        title=title,
        doc_type="md",
        sections=_sections_from_lines(body_lines, is_heading),
    )


def _is_plain_heading(lines: list[str], i: int) -> str | None:
    """Heading heuristic for plain text, which has no markup.

    A heading is an ALL-CAPS line, or a short line that stands alone between
    blank lines with no sentence punctuation ('Common causes'). Heuristics
    like this are imperfect; production would use a layout-aware parser.
    """
    s = lines[i].strip()
    if not s:
        return None
    if _CAPS_HEADING.match(s):
        return s.title()
    alone = (i == 0 or not lines[i - 1].strip()) and (
        i + 1 < len(lines) and not lines[i + 1].strip()
    )
    short = len(s.split()) <= 6 and not s[0].isdigit() and not s.endswith((".", ":", ",", ";"))
    return s if alone and short and s[0].isalpha() else None


def load_text(path: Path, source: str) -> Document:
    lines = path.read_text("utf-8").splitlines()
    first = next((ln.strip() for ln in lines if ln.strip()), path.stem)
    title = first.title() if _CAPS_HEADING.match(first) else first
    headings = {i: _is_plain_heading(lines, i) for i in range(len(lines))}
    first_idx = next((i for i, ln in enumerate(lines) if ln.strip()), -1)

    sections: list[Section] = []
    heading: str | None = None
    buf: list[str] = []

    def flush() -> None:
        body = _clean("\n".join(buf))
        if body:
            sections.append(Section(heading=heading, text=body))

    for i, line in enumerate(lines):
        if i == first_idx:
            continue  # title line is metadata
        if headings[i]:
            flush()
            heading, buf = headings[i], []
        else:
            buf.append(line)
    flush()
    return Document(source=source, title=title, doc_type="txt", sections=sections)


_HIDDEN_STYLE = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])|opacity\s*:\s*0(?![.\d])",
    re.I,
)


def _is_hidden(tag) -> bool:
    return (
        tag.has_attr("hidden")
        or tag.get("aria-hidden") == "true"
        or bool(_HIDDEN_STYLE.search(tag.get("style", "")))
    )


def load_html(path: Path, source: str, strip_hidden: bool = True) -> Document:
    soup = BeautifulSoup(path.read_text("utf-8"), "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()  # navigation/script text would pollute the index
    if strip_hidden:
        # What a reader cannot see must not reach the model either: hidden text is the
        # classic hiding place for injected instructions (Phase 6). Comments too.
        for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
            c.extract()
        for tag in [t for t in soup.find_all(True) if _is_hidden(t)]:
            if not tag.decomposed:
                tag.decompose()
    title = (soup.title.string if soup.title and soup.title.string else path.stem).strip()
    sections: list[Section] = []
    heading: str | None = None
    buf: list[str] = []

    def flush() -> None:
        body = _clean("\n".join(buf))
        if body:
            sections.append(Section(heading=heading, text=body))

    for el in (soup.body or soup).find_all(["h1", "h2", "h3", "p", "li", "pre"]):
        text = el.get_text(" ", strip=True)
        if not text:
            continue
        if el.name in ("h2", "h3"):
            flush()
            heading, buf = text, []
        elif el.name != "h1":
            buf.append(text)
    flush()
    return Document(source=source, title=title, doc_type="html", sections=sections)


def load_pdf(path: Path, source: str) -> Document:
    reader = PdfReader(str(path))
    sections: list[Section] = []
    for i, page in enumerate(reader.pages, start=1):
        text = _clean(re.sub(r"-\n(?=[a-z])", "", page.extract_text() or ""))
        if text:
            sections.append(Section(heading=None, text=text, page=i))
    title = (reader.metadata.title if reader.metadata and reader.metadata.title else None) or (
        sections[0].text.splitlines()[0] if sections else path.stem
    )
    return Document(source=source, title=title, doc_type="pdf", sections=sections)


_LOADERS = {".md": load_markdown, ".txt": load_text, ".html": load_html, ".pdf": load_pdf}


def load_document(path: Path, root: Path, strip_hidden: bool = True) -> Document:
    source = path.relative_to(root).as_posix()
    if path.suffix.lower() == ".html":
        return load_html(path, source, strip_hidden)
    return _LOADERS[path.suffix.lower()](path, source)


def load_corpus(root: Path, strip_hidden: bool = True) -> list[Document]:
    """Load every supported file under root, skipping README files."""
    paths = sorted(
        p
        for p in root.rglob("*")
        if p.suffix.lower() in SUPPORTED and p.name.lower() != "readme.md"
    )
    return [load_document(p, root, strip_hidden) for p in paths]
