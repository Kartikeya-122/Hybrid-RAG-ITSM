"""Human-readable view of every retrieval stage for one query."""

from __future__ import annotations

from rag.retrieval.models import RetrievalResult


def _label(sc) -> str:
    c = sc.chunk
    name = c.source.split("/")[-1].rsplit(".", 1)[0]
    return f"{name} [{c.heading}]" if c.heading else name


def _r(x: int | None) -> str:
    return "-" if x is None else str(x)


def format_trace(result: RetrievalResult, show: int = 8) -> str:
    lines = [f'QUERY: "{result.query}"   mode={result.mode}', ""]
    for stage in result.trace:
        lines.append(f"== {stage.name.upper()} (top {min(show, len(stage.results))})")
        for sc in stage.results[:show]:
            lines.append(f"  {sc.rank:>2}. {sc.score:9.4f}  {_label(sc)}")
        lines.append("")
    lines.append("== FINAL, with the rank each chunk had at every stage")
    lines.append("  final  dense  sparse  fused  chunk")
    for sc in result.final:
        cid = sc.chunk.id
        lines.append(
            f"  {sc.rank:>5}  {_r(result.rank_in('dense', cid)):>5}  "
            f"{_r(result.rank_in('sparse', cid)):>6}  {_r(result.rank_in('fused', cid)):>5}  "
            f"{_label(sc)}"
        )
    return "\n".join(lines)
