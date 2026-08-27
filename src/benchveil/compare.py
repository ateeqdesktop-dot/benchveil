from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .core import Policy, ValidationError


@dataclass(frozen=True)
class Comparison:
    baseline_run: str
    candidate_run: str
    baseline_pass_rate: float
    candidate_pass_rate: float
    baseline_error_rate: float
    candidate_error_rate: float
    metric_deltas: dict[str, float]
    failures: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        return {"baseline_run": self.baseline_run, "candidate_run": self.candidate_run, "baseline_pass_rate": self.baseline_pass_rate, "candidate_pass_rate": self.candidate_pass_rate, "baseline_error_rate": self.baseline_error_rate, "candidate_error_rate": self.candidate_error_rate, "metric_deltas": self.metric_deltas, "passed": self.passed, "failures": list(self.failures)}


def _stats(run: dict[str, Any]) -> tuple[float, float, dict[str, float]]:
    cases = run.get("cases", [])
    if not cases:
        raise ValidationError("run contains no cases")
    total = len(cases)
    pass_rate = sum(c.get("status") == "pass" for c in cases) / total
    error_rate = sum(c.get("status") == "error" for c in cases) / total
    names = sorted({key for c in cases for key in c.get("scores", {})})
    metrics = {name: sum(float(c.get("scores", {}).get(name, 0)) for c in cases) / total for name in names}
    return pass_rate, error_rate, metrics


def compare_runs(baseline: dict[str, Any], candidate: dict[str, Any], policy: Policy) -> Comparison:
    policy.validate()
    bp, be, bm = _stats(baseline)
    cp, ce, cm = _stats(candidate)
    deltas = {name: round(cm.get(name, 0) - bm.get(name, 0), 8) for name in sorted(set(bm) | set(cm))}
    failures: list[str] = []
    if cp < policy.min_pass_rate:
        failures.append(f"candidate pass rate {cp:.3f} is below minimum {policy.min_pass_rate:.3f}")
    if ce > policy.max_error_rate:
        failures.append(f"candidate error rate {ce:.3f} exceeds maximum {policy.max_error_rate:.3f}")
    for name, maximum in policy.max_regression.items():
        if deltas.get(name, 0.0) < -maximum:
            failures.append(f"metric {name} regressed by {abs(deltas[name]):.6f}, allowed {maximum:.6f}")
    return Comparison(baseline.get("run_id", "baseline"), candidate.get("run_id", "candidate"), bp, cp, be, ce, deltas, tuple(failures))
