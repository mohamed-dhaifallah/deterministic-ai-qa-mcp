"""Minimal pure-Python MCP (Model Context Protocol) stdio server.

Exposes two deterministic tools over JSON-RPC 2.0:
  - verify_facts: validate draft text against a YAML fact ledger
  - lint_anti_slop: detect clichés and structural AI-writing tells
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml

from .anti_slop import lint_document
from .fact_gate import verify_text_against_ledger

SERVER_INFO = {"name": "deterministic-ai-qa-mcp", "version": "0.1.0"}
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "verify_facts",
        "description": "Verify text against a YAML fact ledger (years, metrics, forbidden claims).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Draft text to verify."},
                "ledger_yaml": {"type": "string", "description": "Inline YAML fact ledger."},
                "ledger_path": {"type": "string", "description": "Optional path to a YAML fact ledger."},
            },
            "required": ["text"],
        },
    },
    {
        "name": "lint_anti_slop",
        "description": "Lint prose or resume bullets for clichés and 2026 structural AI-writing tells.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Draft text to inspect."},
                "rules_path": {"type": "string", "description": "Path to JSON anti-slop rules."},
                "mode": {"type": "string", "enum": ["letter", "resume"], "default": "letter"},
            },
            "required": ["text", "rules_path"],
        },
    },
]


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "verify_facts":
                if args.get("ledger_yaml"):
                    ledger = yaml.safe_load(args["ledger_yaml"]) or {}
                elif args.get("ledger_path"):
                    ledger = yaml.safe_load(Path(args["ledger_path"]).read_text(encoding="utf-8")) or {}
                else:
                    raise ValueError("Provide either 'ledger_yaml' or 'ledger_path'.")
                payload = verify_text_against_ledger(str(args["text"]), ledger)
            elif name == "lint_anti_slop":
                rules = json.loads(Path(args["rules_path"]).read_text(encoding="utf-8"))
                payload = lint_document(str(args["text"]), rules, mode=str(args.get("mode") or "letter"))
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                    "isError": not bool(payload.get("passed", True)),
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": str(exc)}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        req = json.loads(raw)
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
