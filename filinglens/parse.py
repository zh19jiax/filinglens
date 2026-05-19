"""Clean 10-K HTML to plain text, then split into the standard 10-K Items.

10-K filings follow a regulated structure: Item 1 Business, Item 1A Risk
Factors, Item 7 Management's Discussion (MD&A), Item 8 Financial Statements,
etc. Header formatting varies by filer ("ITEM 1A. RISK FACTORS" vs
"Item 1A.  Risk Factors" vs "Item 1A: Risk Factors"), so we regex-match the
item number and rely on the longest body to disambiguate the real section
from short table-of-contents references.

We retain four Items because they're where most analyst questions land:
  - Item 1  — Business overview
  - Item 1A — Risk factors
  - Item 7  — MD&A (management's narrative)
  - Item 8  — Financial statements + footnotes
"""

from __future__ import annotations

import logging
import re
import warnings
from dataclasses import dataclass

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# Many 10-Ks are inline-XBRL (XML inside HTML). lxml handles both, but bs4
# emits a noisy warning when it detects XML. Silence it.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

log = logging.getLogger(__name__)

_TARGET_ITEMS: list[tuple[str, str]] = [
    ("Item 1", "Business"),
    ("Item 1A", "Risk Factors"),
    ("Item 7", "MD&A"),
    ("Item 8", "Financial Statements"),
]

_ITEM_RE = re.compile(
    r"^\s*item\s+(\d{1,2}[A-Za-z]?)\s*[\.\:\-]?\s*",
    re.IGNORECASE | re.MULTILINE,
)

# Anchor for "back-matter" financial statements. NVDA and some other filers
# place Item 8 as a pointer ("see Consolidated Financial Statements") and put
# the actual statements later in the document. The Report of Independent
# Registered Public Accounting Firm always precedes audited statements per
# SEC rules, so it's a reliable anchor.
_AUDITOR_REPORT_RE = re.compile(
    r"report\s+of\s+independent\s+registered",
    re.IGNORECASE,
)


@dataclass
class Section:
    item: str
    label: str
    text: str


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_items(text: str) -> list[Section]:
    """Extract 10-K target Items.

    Algorithm: for each target Item N, consider every occurrence of its header
    in the document. From each occurrence, the candidate body extends to the
    first subsequent occurrence of a *different* Item. Pick the longest such
    candidate. This handles both:

      - Apple-style filings (each Item appears twice — TOC + real section).
        TOC entries are immediately followed by the next TOC entry, so their
        candidate body is short and loses.
      - Microsoft-style filings (the Item header is repeated as a breadcrumb
        at the start of every sub-paragraph). All those repeats lie *between*
        the real Item N opener and the next different Item, so the real
        opener wins with the longest candidate body.
    """
    matches = [
        (m.start(), m.group(1).upper(), m.end()) for m in _ITEM_RE.finditer(text)
    ]
    if not matches:
        return []

    out: list[Section] = []
    for prefix, label in _TARGET_ITEMS:
        key = prefix.replace("Item ", "").upper()

        best: tuple[int, int, int] | None = None  # (body_len, content_start, end)
        for start, item_no, content_start in matches:
            if item_no != key:
                continue
            end = len(text)
            for s2, item2, _ in matches:
                if s2 > start and item2 != key:
                    end = s2
                    break
            body_len = end - content_start
            if best is None or body_len > best[0]:
                best = (body_len, content_start, end)

        if best is None:
            log.warning("Section %s (%s) not found in filing.", prefix, label)
            continue
        body_len, s, e = best
        if body_len < 500:
            log.warning(
                "Section %s (%s) body suspiciously short (%d chars); skipping.",
                prefix,
                label,
                body_len,
            )
            continue
        out.append(Section(item=prefix, label=label, text=text[s:e].strip()))

    if not any(sec.item == "Item 8" for sec in out):
        fallback = _back_matter_financials(text)
        if fallback is not None:
            log.info(
                "Item 8 captured via back-matter financials fallback (%d chars).",
                len(fallback.text),
            )
            out.append(fallback)
    return out


def _back_matter_financials(text: str) -> Section | None:
    m = _AUDITOR_REPORT_RE.search(text)
    if m is None:
        return None
    start = max(0, m.start() - 200)
    body = text[start:].strip()
    if len(body) < 5000:
        return None
    return Section(item="Item 8", label="Financial Statements", text=body)
