import json
import zipfile
from pathlib import Path

import pytest

from benchveil.bundle import pack_bundle, verify_bundle
from benchveil.compare import compare_runs
from benchveil.core import BundleManifest, CaseResult, Policy, Run, IntegrityError, ValidationError, case_id, redact, sha256
from benchveil.reports import junit_report, markdown_report, sarif_report


def make_manifest(run):
    return BundleManifest("demo", "tests", "case_ids_only", sha256({"python": "3.11"}), run, Policy(min_pass_rate=0.5, max_error_rate=0.5, max_regression={"quality": 0.1}))


def test_case_ids_are_secret_bound_and_stable():
    assert case_id("secret", "email/refund") == case_id("secret", "email/refund")
    assert case_id("secret", "email/refund") != case_id("other", "email/refund")


def test_redaction_is_recursive():
    value = {"nested": ["Bearer abc123", {"api_key": "secret-value"}], "safe": 4}
    result = redact(value)
    assert "abc123" not in json.dumps(result)
    assert "secret-value" not in json.dumps(result)
    assert result["safe"] == 4


def test_bundle_is_deterministic_and_verifiable(tmp_path):
    run = {"run_id": "r1", "evaluator": "pytest", "model": "fixture", "cases": [{"case_id": "a" * 32, "status": "pass", "scores": {"quality": 1.0}}]}
    first = pack_bundle(tmp_path / "one.zip", make_manifest(run), run)
    second = pack_bundle(tmp_path / "two.zip", make_manifest(run), run)
    assert first.read_bytes() == second.read_bytes()
    assert verify_bundle(first)["results"] == run


def test_tampered_results_are_rejected(tmp_path):
    run = {"run_id": "r1", "evaluator": "pytest", "model": "fixture", "cases": [{"case_id": "a" * 32, "status": "pass", "scores": {}}]}
    bundle = pack_bundle(tmp_path / "bundle.zip", make_manifest(run), run)
    tampered = tmp_path / "tampered.zip"
    with zipfile.ZipFile(bundle) as source, zipfile.ZipFile(tampered, "w") as target:
        for info in source.infolist():
            target.writestr(info.filename, b'{"tampered":true}' if info.filename == "results.json" else source.read(info.filename))
    bundle = tampered
    with pytest.raises(IntegrityError):
        verify_bundle(bundle)


def test_zip_traversal_is_rejected(tmp_path):
    path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("../evil", b"x")
    with pytest.raises(IntegrityError):
        verify_bundle(path)


def test_compare_fails_on_quality_regression():
    baseline = {"run_id": "base", "cases": [{"status": "pass", "scores": {"quality": 0.9}}, {"status": "pass", "scores": {"quality": 0.9}}]}
    candidate = {"run_id": "cand", "cases": [{"status": "pass", "scores": {"quality": 0.6}}, {"status": "pass", "scores": {"quality": 0.6}}]}
    result = compare_runs(baseline, candidate, Policy(max_regression={"quality": 0.1}))
    assert not result.passed
    assert "quality" in result.failures[0]


def test_reports_are_machine_readable():
    baseline = {"run_id": "base", "cases": [{"status": "pass", "scores": {"quality": 1.0}}]}
    candidate = {"run_id": "cand", "cases": [{"status": "pass", "scores": {"quality": 1.0}}]}
    result = compare_runs(baseline, candidate, Policy())
    assert "PASS" in markdown_report(result)
    assert "testsuite" in junit_report(result)
    assert sarif_report(result)["version"] == "2.1.0"


def test_invalid_case_rejected():
    with pytest.raises(ValidationError):
        CaseResult("bad", "pass").validate()
