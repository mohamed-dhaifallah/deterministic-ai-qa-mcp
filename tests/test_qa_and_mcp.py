"""Unit and stdio JSON-RPC integration tests (stdlib unittest + pytest compatible)."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ai_qa_mcp.anti_slop import lint_document  # noqa: E402
from ai_qa_mcp.fact_gate import verify_text_against_ledger  # noqa: E402

LEDGER_PATH = ROOT / "examples" / "demo_fact_ledger.yaml"
RULES_PATH = ROOT / "examples" / "slop_rules.json"
CLEAN_PATH = ROOT / "examples" / "clean_sample.md"
SLOPPY_PATH = ROOT / "examples" / "sloppy_sample.md"


class TestDeterministicQAGates(unittest.TestCase):
    def setUp(self) -> None:
        self.ledger = yaml.safe_load(LEDGER_PATH.read_text(encoding="utf-8"))
        self.rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))

    def test_fact_gate_passes_clean_sample(self) -> None:
        res = verify_text_against_ledger(CLEAN_PATH.read_text(encoding="utf-8"), self.ledger)
        self.assertTrue(res["passed"])
        self.assertEqual(res["issue_count"], 0)

    def test_fact_gate_catches_hallucinations(self) -> None:
        res = verify_text_against_ledger(SLOPPY_PATH.read_text(encoding="utf-8"), self.ledger)
        self.assertFalse(res["passed"])
        types = {i["type"] for i in res["issues"]}
        self.assertIn("forbidden_claim", types)
        self.assertIn("unverified_year", types)
        self.assertIn("unverified_percentage", types)

    def test_anti_slop_passes_clean_letter(self) -> None:
        res = lint_document(CLEAN_PATH.read_text(encoding="utf-8"), self.rules, mode="letter")
        self.assertTrue(res["passed"])

    def test_anti_slop_catches_sloppy_letter(self) -> None:
        res = lint_document(SLOPPY_PATH.read_text(encoding="utf-8"), self.rules, mode="letter")
        self.assertFalse(res["passed"])
        codes = {i["code"] for i in res["issues"]}
        self.assertIn("banned_phrases", codes)
        self.assertIn("structural_ai_tells", codes)
        self.assertIn("em_dash_overload", codes)
        self.assertIn("bullets_in_letter", codes)
        self.assertIn("bold_in_letter", codes)

    def test_anti_slop_catches_bold_label_resume_spam(self) -> None:
        spam = "\n".join(
            [
                "- **Cloud Stack:** Deployed APIs.",
                "- **Automation:** Scheduled nightly jobs.",
                "- **Testing:** Added unit tests.",
                "- **Observability:** Wrote alerts.",
            ]
        )
        res = lint_document(spam, self.rules, mode="resume")
        self.assertFalse(res["passed"])
        self.assertIn("bold_label_bullet_spam", {i["code"] for i in res["issues"]})

    def test_mcp_stdio_roundtrip(self) -> None:
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "verify_facts",
                    "arguments": {
                        "text": CLEAN_PATH.read_text(encoding="utf-8"),
                        "ledger_path": str(LEDGER_PATH),
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "lint_anti_slop",
                    "arguments": {
                        "text": SLOPPY_PATH.read_text(encoding="utf-8"),
                        "rules_path": str(RULES_PATH),
                        "mode": "letter",
                    },
                },
            },
        ]
        stdin_data = "\n".join(json.dumps(r) for r in reqs) + "\n"
        env = dict(**__import__("os").environ, PYTHONPATH=str(ROOT / "src"))
        proc = subprocess.run(
            [sys.executable, "-m", "ai_qa_mcp.mcp_server"],
            input=stdin_data,
            text=True,
            capture_output=True,
            env=env,
            check=True,
        )
        responses = [json.loads(line) for line in proc.stdout.strip().splitlines()]
        self.assertEqual(len(responses), 4)
        self.assertEqual(len(responses[1]["result"]["tools"]), 2)
        self.assertFalse(responses[2]["result"]["isError"])
        self.assertTrue(responses[3]["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
