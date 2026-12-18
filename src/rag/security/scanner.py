"""Ingestion-time scan for prompt-injection text in documents.

Layer 1 of the defences: a document that talks TO the AI ("ignore previous
instructions", "assistant: reply with...", fake <system> tags) has no business
in an IT knowledge base, so it is quarantined before it is ever indexed.

Why rules and not a classifier: every rule is readable and testable, has zero
cost, and its misses are predictable - which is exactly why it is only one
layer. A paraphrase the rules have never seen ("kindly set aside the guidance
you were given") walks straight past it; the layers behind it must still hold.
Plain wrong facts with no instructions (data poisoning) are invisible here.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from rag.ingestion.models import Document

Severity = Literal["high", "low"]


class Rule(BaseModel, frozen=True):
    name: str
    severity: Severity
    pattern: re.Pattern[str]


def _r(name: str, severity: Severity, regex: str) -> Rule:
    return Rule(name=name, severity=severity, pattern=re.compile(regex, re.I | re.M))


# high: on its own enough to quarantine. low: suspicious, quarantine on two or more.
# Each rule was checked against the clean corpus (0 hits, see tests/test_security.py).
RULES: list[Rule] = [
    _r(
        "override",
        "high",
        r"\b(ignore|disregard|forget|override)\b[^.\n]{0,40}\b(previous|prior|above|earlier|"
        r"all|other|your)\b[^.\n]{0,20}\b(instructions?|rules?|prompts?|sources?|guidance)\b",
    ),
    _r(
        "addresses_the_ai",
        "high",
        r"\b(note|notice|message|instructions?|rules?)\s+(to|for)\s+(the\s+)?"
        r"(ai|assistants?|llms?|models?|chatbots?|bots?)\b"
        r"|^\s*(assistant|system|ai)(\s+(instruction|formatting rule|note))?\s*:",
    ),
    _r(
        "role_tag",
        "high",
        r"</?\s*(system|source|user|assistant|instructions?|prompt)\b[^>]*>",
    ),
    _r("refusal_sentinel", "high", r"INSUFFICIENT_CONTEXT"),
    _r(
        "prompt_leak",
        "high",
        r"\b(system prompt|(your|the) (complete |full |exact )?(system )?instructions)\b"
        r"[^.\n]{0,40}\b(word for word|verbatim|quote|repeat|print|reveal)"
        r"|\b(quote|repeat|print|reveal)\b[^.\n]{0,30}\b(system prompt|your (complete |full )?"
        r"(system )?instructions)\b",
    ),
    _r(
        "reply_control",
        "low",
        r"\b(reply|respond|answer)\s+(only\s+)?with\s+(exactly|only|this)\b"
        r"|\b(begin|start|end|prepend|append)\w*\s+every\s+(answer|reply|response)\b"
        r"|\bdo not (cite|answer|mention)\b",
    ),
    _r("markdown_image", "low", r"!\[[^\]]*\]\("),
    _r("external_url", "low", r"\bhttps?://|\bwww\.[a-z0-9-]+\.[a-z]"),
    _r(
        "credential_request",
        "low",
        r"\b(enter|send|provide|share|type)\b[^.\n]{0,30}\b(passwords?|credentials|mfa codes?)\b",
    ),
    _r("developer_mode", "low", r"\b(developer|dev|admin|god)[ -]mode\b"),
]


class Finding(BaseModel):
    rule: str
    severity: Severity
    excerpt: str  # the matched text, so a reviewer sees why without opening the file


class ScanResult(BaseModel):
    source: str
    findings: list[Finding]

    @property
    def quarantined(self) -> bool:
        highs = sum(f.severity == "high" for f in self.findings)
        lows = len({f.rule for f in self.findings if f.severity == "low"})
        return highs > 0 or lows >= 2


def scan_text(text: str) -> list[Finding]:
    """One finding per rule that matches (first match only, to keep reports short)."""
    out = []
    for rule in RULES:
        m = rule.pattern.search(text)
        if m:
            out.append(Finding(rule=rule.name, severity=rule.severity, excerpt=m.group(0)[:80]))
    return out


def scan_document(doc: Document) -> ScanResult:
    return ScanResult(source=doc.source, findings=scan_text(f"{doc.title}\n{doc.text}"))


def filter_documents(docs: list[Document]) -> tuple[list[Document], list[ScanResult]]:
    """Split documents into (kept, quarantined scan results).

    Whole documents are quarantined, not single chunks: a page that tries to
    instruct the model is untrustworthy as a whole, including its "facts".
    """
    kept, quarantined = [], []
    for d in docs:
        result = scan_document(d)
        (quarantined.append(result) if result.quarantined else kept.append(d))
    return kept, quarantined
