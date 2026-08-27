from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from typing import Any

from .compare import Comparison


def markdown_report(result: Comparison) -> str:
    status = "PASS" if result.passed else "FAIL"
    lines = [f"# Benchveil comparison: {status}", "", f"Baseline: `{result.baseline_run}`  ", f"Candidate: `{result.candidate_run}`", "", "| Signal | Baseline | Candidate |", "|---|---:|---:|", f"| Pass rate | {result.baseline_pass_rate:.3%} | {result.candidate_pass_rate:.3%} |", f"| Error rate | {result.baseline_error_rate:.3%} | {result.candidate_error_rate:.3%} |", "", "## Metric deltas", "", "| Metric | Delta |", "|---|---:|"]
    lines.extend(f"| `{name}` | {delta:+.6f} |" for name, delta in result.metric_deltas.items())
    if result.failures:
        lines += ["", "## Failures", ""] + [f"- {failure}" for failure in result.failures]
    else:
        lines += ["", "No policy violations detected."]
    return "\n".join(lines) + "\n"


def junit_report(result: Comparison) -> str:
    suite = ET.Element("testsuite", name="benchveil", tests="1", failures=str(int(not result.passed)))
    case = ET.SubElement(suite, "testcase", name=f"{result.baseline_run}-vs-{result.candidate_run}")
    if not result.passed:
        failure = ET.SubElement(case, "failure", message="; ".join(result.failures))
        failure.text = "\n".join(result.failures)
    return ET.tostring(suite, encoding="unicode") + "\n"


def sarif_report(result: Comparison) -> dict[str, Any]:
    results = [{"ruleId": "regression", "level": "error", "message": {"text": failure}, "locations": [{"physicalLocation": {"artifactLocation": {"uri": "benchveil.json"}}}]} for failure in result.failures]
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "runs": [{"tool": {"driver": {"name": "Benchveil", "informationUri": "https://github.com/ateeqdesktop-dot/benchveil"}}, "results": results}]}


def write_report(result: Comparison, fmt: str, path: str) -> None:
    if fmt == "markdown":
        content = markdown_report(result)
    elif fmt == "junit":
        content = junit_report(result)
    elif fmt == "sarif":
        content = json.dumps(sarif_report(result), ensure_ascii=False, indent=2) + "\n"
    else:
        raise ValueError(f"unknown report format: {fmt}")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
