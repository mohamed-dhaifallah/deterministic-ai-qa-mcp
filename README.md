# deterministic-ai-qa-mcp

Local Python **Model Context Protocol (MCP)** server exposing two deterministic QA gates for LLM-assisted drafts (resumes, technical documentation, reports):

1. **`verify_facts`** — Checks text against an allowlisted YAML fact ledger to block fabricated years, percentages, plus-metrics, large numbers, and explicitly disallowed claims.
2. **`lint_anti_slop`** — Catches cliché phrases and 2026 structural AI-writing tells (excessive `**Bold Label:**` resume bullets, `moving beyond X toward Y` / `not just X, but Y` contrasts, trailing `-ing` filler clauses, em-dash overuse, and bloated cover letters).

All checks are rule-based and run locally with **zero external LLM calls**.

## Install & Test

```bash
pip install -e ".[dev]"
pytest -v
```

*(Only runtime dependency is `pyyaml`; the MCP server speaks standard JSON-RPC 2.0 over `stdio`.)*

## MCP Client Configuration

```json
{
  "mcpServers": {
    "deterministic-ai-qa": {
      "command": "ai-qa-mcp",
      "args": []
    }
  }
}
```

## Example Usage (Python)

```python
import json, yaml
from pathlib import Path
from ai_qa_mcp import verify_text_against_ledger, lint_document

ledger = yaml.safe_load(Path("examples/demo_fact_ledger.yaml").read_text())
rules = json.loads(Path("examples/slop_rules.json").read_text())

fact_res = verify_text_against_ledger(Path("examples/sloppy_sample.md").read_text(), ledger)
slop_res = lint_document(Path("examples/sloppy_sample.md").read_text(), rules, mode="letter")
print(fact_res["passed"], slop_res["passed"])  # False False
```

All bundled fixtures in `examples/` use synthetic placeholder data (`Jane Doe / Acme Corp`).

## License

MIT
