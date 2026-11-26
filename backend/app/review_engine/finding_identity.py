"""Stable finding identity (Issue #115).

A finding's fingerprint must survive pushes that shift lines, so it never contains a
line number. It is built from the file path, the category, a rule key (static rule id,
CWE, or a normalized title for AI findings), and the normalized source text of the line
the finding is anchored on.

Because AI titles vary between runs and code can move, matching an incoming finding to a
known identity is tiered: exact fingerprint, then rename-aware fingerprint, then the same
anchor text, then a fuzzy title/proximity match. Matching is one-to-one.
"""

import hashlib
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from app.review_engine.schemas import EngineFinding, ParsedDiff, ParsedFileDiff

HUNK_HEADER = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_BACKTICKED = re.compile(r"`[^`]*`")
_QUOTED = re.compile(r"(\"[^\"]*\"|'[^']*')")
_DIGITS = re.compile(r"\d+")
_NON_WORD = re.compile(r"[^a-z_ ]+")
_WS = re.compile(r"\s+")

FUZZY_TITLE_THRESHOLD = 0.6
FUZZY_MAX_LINE_DISTANCE = 30


def _enum_value(value: object) -> str:
    return str(getattr(value, "value", value))


def normalize_title(title: str) -> str:
    """Reduce an AI-written title to its stable words (drop identifiers, literals, numbers)."""
    text = (title or "").lower()
    text = _BACKTICKED.sub(" ", text)
    text = _QUOTED.sub(" ", text)
    text = _DIGITS.sub(" ", text)
    text = _NON_WORD.sub(" ", text)
    return _WS.sub(" ", text).strip()


def normalize_code(text: str) -> str:
    return _WS.sub(" ", (text or "")).strip()


def title_tokens(title: str) -> frozenset:
    return frozenset(t for t in normalize_title(title).split(" ") if len(t) > 2)


def jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def rule_key(finding: EngineFinding) -> str:
    return (finding.rule_id or finding.cwe_id or normalize_title(finding.title)).strip().lower()


def new_side_lines(parsed_file: ParsedFileDiff) -> Dict[int, str]:
    """Map new-file line numbers to their text for every added or context line in the diff."""
    lines: Dict[int, str] = {}
    for hunk in parsed_file.hunks:
        current: Optional[int] = None
        for raw in hunk.content.splitlines():
            header = HUNK_HEADER.match(raw)
            if header:
                current = int(header.group(1))
                continue
            if current is None or raw.startswith("\\"):
                continue
            if raw.startswith("+"):
                lines[current] = raw[1:]
                current += 1
            elif raw.startswith("-"):
                continue
            else:
                lines[current] = raw[1:] if raw.startswith(" ") else raw
                current += 1
    return lines


def build_line_index(parsed_diff: ParsedDiff) -> Dict[str, Dict[int, str]]:
    return {f.file_path: new_side_lines(f) for f in parsed_diff.files}


def anchor_text(finding: EngineFinding, line_index: Dict[str, Dict[int, str]]) -> str:
    """Normalized source text of the lines the finding points at (empty when not in the diff)."""
    file_lines = line_index.get(finding.file_path) or {}
    start, end = finding.line_start, max(finding.line_end, finding.line_start)
    # Bound the window: a finding spanning a whole function should anchor on its first lines.
    parts = [normalize_code(file_lines[n]) for n in range(start, min(end, start + 2) + 1) if n in file_lines]
    return "\n".join(p for p in parts if p)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_fingerprint(finding: EngineFinding, anchor: str, file_path: Optional[str] = None) -> str:
    path = file_path if file_path is not None else finding.file_path
    return _sha("|".join([path, _enum_value(finding.category).lower(), rule_key(finding), anchor]))


def compute_anchor_hash(anchor: str) -> Optional[str]:
    return _sha(anchor) if anchor else None


def assign_fingerprints(findings: Sequence[EngineFinding], parsed_diff: ParsedDiff) -> None:
    """Set ``fingerprint`` and ``anchor_hash`` on each finding in place.

    Two findings that would collide (same file, category, rule and anchor; e.g. two
    summary-only findings with the same title) get a deterministic ordinal suffix so
    the per-PR uniqueness of fingerprints holds.
    """
    line_index = build_line_index(parsed_diff)
    seen: Dict[str, int] = {}
    for finding in sorted(findings, key=lambda f: (f.file_path, f.line_start, f.line_end, f.title)):
        anchor = anchor_text(finding, line_index)
        fp = compute_fingerprint(finding, anchor)
        count = seen.get(fp, 0)
        seen[fp] = count + 1
        finding.fingerprint = fp if count == 0 else _sha(f"{fp}#{count}")
        finding.anchor_hash = compute_anchor_hash(anchor)


def match_identities(
    findings: Iterable[EngineFinding],
    identities: Iterable[Any],
    renames: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[int, Any], List[EngineFinding]]:
    """Match findings to known identities one-to-one.

    ``identities`` are ``FindingIdentity`` rows or any object with ``id``, ``fingerprint``,
    ``anchor_hash``, ``file_path``, ``category``, ``title`` and ``line_start``.

    ``renames`` maps a new path to its previous path (from the compare API), so a finding in
    a renamed file matches the identity recorded under the old path.

    Returns ``(matches, unmatched)`` where ``matches`` is keyed by ``id(finding)``.
    """
    renames = renames or {}
    remaining: Dict[str, Any] = {ident.id: ident for ident in identities}
    by_fp: Dict[str, Any] = {ident.fingerprint: ident for ident in remaining.values()}
    matches: Dict[int, Any] = {}
    pending: List[EngineFinding] = []

    def take(finding: EngineFinding, ident: Any) -> None:
        matches[id(finding)] = ident
        remaining.pop(ident.id, None)
        by_fp.pop(ident.fingerprint, None)

    ordered = list(findings)

    # Tier 1: exact fingerprint.
    for f in ordered:
        ident = by_fp.get(f.fingerprint or "")
        if ident is not None and ident.id in remaining:
            take(f, ident)
        else:
            pending.append(f)

    # Tier 2: file renamed since the identity was recorded. Recompute against the old path.
    still: List[EngineFinding] = []
    for f in pending:
        old_path = renames.get(f.file_path)
        ident = None
        if old_path:
            same_old_path = [i for i in remaining.values() if i.file_path == old_path]
            for cand in same_old_path:
                if cand.anchor_hash and cand.anchor_hash == f.anchor_hash:
                    ident = cand
                    break
            if ident is None:
                for cand in same_old_path:
                    if cand.category == _enum_value(f.category) and jaccard(
                        title_tokens(cand.title), title_tokens(f.title)
                    ) >= FUZZY_TITLE_THRESHOLD:
                        ident = cand
                        break
        if ident is not None:
            take(f, ident)
        else:
            still.append(f)

    # Tier 3: same file and category with identical anchor text (title reworded by the AI).
    pending, still = still, []
    for f in pending:
        ident = None
        if f.anchor_hash:
            for cand in remaining.values():
                if (
                    cand.file_path == f.file_path
                    and cand.category == _enum_value(f.category)
                    and cand.anchor_hash == f.anchor_hash
                ):
                    ident = cand
                    break
        if ident is not None:
            take(f, ident)
        else:
            still.append(f)

    # Tier 4: same file and category, similar title, nearby line (code edited and moved). Best score wins.
    unmatched: List[EngineFinding] = []
    scored: List[Tuple[float, int, EngineFinding, Any]] = []
    for f in still:
        f_tokens = title_tokens(f.title)
        for cand in remaining.values():
            if cand.file_path != f.file_path or cand.category != _enum_value(f.category):
                continue
            distance = abs(cand.line_start - f.line_start)
            if distance > FUZZY_MAX_LINE_DISTANCE:
                continue
            score = jaccard(title_tokens(cand.title), f_tokens)
            if score >= FUZZY_TITLE_THRESHOLD:
                scored.append((score, -distance, f, cand))
    scored.sort(key=lambda s: (s[0], s[1]), reverse=True)
    used_findings: set = set()
    for _score, _dist, f, cand in scored:
        if id(f) in used_findings or cand.id not in remaining:
            continue
        take(f, cand)
        used_findings.add(id(f))
    for f in still:
        if id(f) not in used_findings:
            unmatched.append(f)

    return matches, unmatched
