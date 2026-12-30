"""Deterministic YAML fact-ledger verifier for LLM-drafted documents.

Catches fabricated years, percentages, plus-metrics, large numbers, and explicitly
forbidden claims without relying on another LLM judge.
"""

from __future__ import annotations

import re
from typing import Any


def verify_text_against_ledger(text: str, ledger: dict[str, Any]) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    lower = text.lower()

    for claim in ledger.get("forbidden_claims") or []:
        token = str(claim).strip()
        if token and re.search(r"(?<![a-z0-9])" + re.escape(token.lower()) + r"(?![a-z0-9])", lower):
            issues.append(
                {
                    "type": "forbidden_claim",
                    "token": token,
                    "reason": f"Claim '{token}' is explicitly disallowed by the fact ledger.",
                }
            )

    allowed_years = {str(y) for y in (ledger.get("verified_years") or [])}
    found_years = sorted(set(re.findall(r"\b(19\d{2}|20\d{2})\b", text)))
    for yr in found_years:
        if allowed_years and yr not in allowed_years:
            issues.append(
                {
                    "type": "unverified_year",
                    "token": yr,
                    "reason": f"Year '{yr}' is missing from verified_years.",
                }
            )

    allowed_metrics = {str(m).lower() for m in (ledger.get("verified_metrics") or [])}
    patterns = [
        ("percentage", r"\b\d+(?:\.\d+)?%"),
        ("plus_metric", r"\b\d+(?:,\d{3})*\+"),
        ("large_number", r"\b\d{1,3}(?:,\d{3})+\b"),
    ]
    for kind, pat in patterns:
        for match in sorted(set(re.findall(pat, text))):
            if match.lower() not in allowed_metrics:
                issues.append(
                    {
                        "type": f"unverified_{kind}",
                        "token": match,
                        "reason": f"Numeric claim '{match}' is not allowlisted in verified_metrics.",
                    }
                )

    return {
        "gate": "fact_gate",
        "passed": len(issues) == 0,
        "issue_count": len(issues),
        "checked_years": found_years,
        "issues": issues,
    }
