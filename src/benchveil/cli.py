from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

from .bundle import generate_keypair, pack_bundle, verify_bundle
from .compare import compare_runs
from .core import BundleManifest, CaseResult, Policy, Run, ValidationError, canonical_json, case_id, redact, sha256
from .reports import write_report


def _load(path: str):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _run(data: dict) -> dict:
    return data


def cmd_init(args):
    env = {"python": platform.python_version(), "platform": platform.platform()}
    sample = {"run_id": "baseline-1", "evaluator": "fixture", "model": "local-fixture", "cases": [{"identity": "welcome", "status": "pass", "scores": {"quality": 1.0}}, {"identity": "refund", "status": "pass", "scores": {"quality": 0.9}}], "metadata": {"purpose": "example"}}
    Path(args.output).write_text(json.dumps({"secret_hint": "set BENCHVEIL_SECRET; never commit it", "environment": env, "run": sample}, indent=2) + "\n", encoding="utf-8")


def cmd_pack(args):
    source = _load(args.input)
    secret = args.secret or os.environ.get("BENCHVEIL_SECRET")
    if not secret:
        raise ValidationError("provide --secret or BENCHVEIL_SECRET")
    raw_cases = source["run"]["cases"]
    cases = []
    for item in raw_cases:
        identity = str(item.pop("identity", item.get("case_id", "")))
        item["case_id"] = case_id(secret, identity)
        item.pop("input", None)
        item.pop("output", None)
        item["metadata"] = redact(item.get("metadata", {}))
        cases.append(item)
    run = dict(source["run"])
    run["cases"] = cases
    environment = source.get("environment", {})
    policy = Policy(**source.get("policy", {}))
    manifest = BundleManifest(args.name, args.created_by, "case_ids_only", sha256(environment), run, policy)
    key = Path(args.private_key).read_bytes() if args.private_key else None
    pack_bundle(args.output, manifest, run, key)
    print(args.output)


def cmd_verify(args):
    public = Path(args.public_key).read_bytes() if args.public_key else None
    result = verify_bundle(args.bundle, public)
    print(json.dumps({"valid": True, "schema": result["manifest"]["schema"], "files": result["manifest"]["files"]}, indent=2))


def cmd_compare(args):
    baseline = _load(args.baseline)
    candidate = _load(args.candidate)
    baseline = baseline.get("run", baseline)
    candidate = candidate.get("run", candidate)
    policy = Policy(**(_load(args.policy) if args.policy else {}))
    result = compare_runs(baseline, candidate, policy)
    if args.output:
        Path(args.output).write_text(json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result.to_dict(), indent=2))
    return 0 if result.passed else 1


def cmd_report(args):
    result_data = _load(args.comparison)
    from .compare import Comparison
    result = Comparison(result_data["baseline_run"], result_data["candidate_run"], result_data["baseline_pass_rate"], result_data["candidate_pass_rate"], result_data["baseline_error_rate"], result_data["candidate_error_rate"], result_data["metric_deltas"], tuple(result_data["failures"]))
    write_report(result, args.format, args.output)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="benchveil", description="Privacy-first, verifiable benchmark bundles for AI agents")
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init"); init.add_argument("output"); init.set_defaults(func=cmd_init)
    pack = sub.add_parser("pack"); pack.add_argument("input"); pack.add_argument("output"); pack.add_argument("--name", default="agent-benchmark"); pack.add_argument("--created-by", default="local"); pack.add_argument("--secret"); pack.add_argument("--private-key"); pack.set_defaults(func=cmd_pack)
    verify = sub.add_parser("verify"); verify.add_argument("bundle"); verify.add_argument("--public-key"); verify.set_defaults(func=cmd_verify)
    compare = sub.add_parser("compare"); compare.add_argument("baseline"); compare.add_argument("candidate"); compare.add_argument("--policy"); compare.add_argument("--output"); compare.set_defaults(func=cmd_compare)
    report = sub.add_parser("report"); report.add_argument("comparison"); report.add_argument("--format", choices=["markdown", "junit", "sarif"], required=True); report.add_argument("output"); report.set_defaults(func=cmd_report)
    keys = sub.add_parser("keygen"); keys.add_argument("private_key"); keys.add_argument("public_key"); keys.set_defaults(func=lambda a: generate_keypair(a.private_key, a.public_key))
    return p


def main() -> int:
    try:
        result = parser().parse_args()
        value = result.func(result)
        return value if isinstance(value, int) else 0
    except (ValidationError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"benchveil: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
