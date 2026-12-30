"""Deterministic fact-ledger and structural anti-slop QA gates with a local MCP server."""

from .anti_slop import lint_document
from .fact_gate import verify_text_against_ledger

__all__ = ["verify_text_against_ledger", "lint_document"]
