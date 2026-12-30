"""Deterministic 2026 structural anti-slop linter for prose and technical resumes."""

from __future__ import annotations

import re
from typing import Any


def lint_document(text: str, rules: dict[str, Any], *, mode: str = "letter") -> dict[str, Any]:
    """Lint prose or bullet-list text against cliché phrases and structural AI tells.

    mode: "letter" (short plain prose) or "resume" (bullet list ratio check).
    """
    issues: list[dict[str, Any]] = []
    lower = text.lower()
    thresholds = rules.get("thresholds") or {}

    phrase_hits: list[str] = []
    for phrase in rules.get("phrases") or []:
        p = str(phrase).strip().lower()
        if p and re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", lower):
            phrase_hits.append(str(phrase))
    if phrase_hits:
        issues.append(
            {
                "code": "banned_phrases",
                "severity": "high",
                "detail": f"Found banned cliché phrase(s): {phrase_hits}",
            }
        )

    rule_hits: list[dict[str, str]] = []
    for rule in rules.get("structural_regex_rules") or []:
        pat = str(rule.get("pattern") or "")
        if not pat:
            continue
        match = re.search(pat, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            rule_hits.append(
                {
                    "id": str(rule.get("id") or "rule"),
                    "match": match.group(0)[:100],
                    "reason": str(rule.get("reason") or ""),
                }
            )
    if rule_hits:
        issues.append(
            {
                "code": "structural_ai_tells",
                "severity": "high",
                "detail": rule_hits,
            }
        )

    bullet_lines = [ln.strip() for ln in text.splitlines() if re.match(r"^\s*[-*•]\s+\S+", ln)]
    em_dashes = text.count("—")
    words = len(text.split())

    if mode == "resume":
        bold_labels = [ln for ln in bullet_lines if re.match(r"^[-*•]\s*\*\*[^*]{2,40}:\*\*", ln)]
        ratio = round(len(bold_labels) / len(bullet_lines), 2) if bullet_lines else 0.0
        max_ratio = float(thresholds.get("max_bold_label_ratio", 0.35))
        min_bullets = int(thresholds.get("min_bullets_for_ratio", 4))
        if len(bullet_lines) >= min_bullets and ratio > max_ratio:
            issues.append(
                {
                    "code": "bold_label_bullet_spam",
                    "severity": "high",
                    "detail": f"{len(bold_labels)}/{len(bullet_lines)} bullets ({int(ratio*100)}%) begin with bold labels.",
                }
            )
    else:
        max_words = int(thresholds.get("max_letter_words", 240))
        max_em = int(thresholds.get("max_letter_em_dashes", 2))
        if words > max_words:
            issues.append({"code": "word_budget_exceeded", "severity": "high", "detail": f"{words} words (max {max_words})."})
        if em_dashes > max_em:
            issues.append({"code": "em_dash_overload", "severity": "high", "detail": f"{em_dashes} em-dashes (max {max_em})."})
        if thresholds.get("disallow_letter_bullets", True) and bullet_lines:
            issues.append({"code": "bullets_in_letter", "severity": "high", "detail": f"{len(bullet_lines)} bullet line(s) found."})
        bold_spans = re.findall(r"\*\*[^*\n]+\*\*", text)
        if thresholds.get("disallow_letter_bold", True) and bold_spans:
            issues.append({"code": "bold_in_letter", "severity": "high", "detail": f"Bold spans in body: {bold_spans[:5]}"})

    return {
        "gate": "anti_slop_lint",
        "mode": mode,
        "passed": len(issues) == 0,
        "word_count": words,
        "em_dash_count": em_dashes,
        "bullet_line_count": len(bullet_lines),
        "phrase_hits": phrase_hits,
        "structural_hits": rule_hits,
        "issues": issues,
    }
