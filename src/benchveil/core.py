from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA_VERSION = "benchveil/v1"


class BenchveilError(Exception):
    """Base error for expected user-facing failures."""


class IntegrityError(BenchveilError):
    pass


class ValidationError(BenchveilError):
    pass


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256(value: Any) -> str:
    raw = value if isinstance(value, bytes) else canonical_json(value)
    return hashlib.sha256(raw).hexdigest()


def case_id(secret: str, identity: str) -> str:
    if not secret:
        raise ValidationError("a non-empty privacy secret is required")
    return hmac.new(secret.encode("utf-8"), identity.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def redact(value: Any, patterns: list[str] | None = None) -> Any:
    patterns = patterns or [r"(?i)bearer\s+[A-Za-z0-9._-]+", r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*[^\s,;]+"]
    compiled = [re.compile(p) for p in patterns]
    if isinstance(value, str):
        result = value
        for pattern in compiled:
            result = pattern.sub("[REDACTED]", result)
        return result
    if isinstance(value, list):
        return [redact(item, patterns) for item in value]
    if isinstance(value, dict):
        sensitive_keys = re.compile(r"(?i)(api[_-]?key|token|password|secret|authorization)")
        return {
            str(k): "[REDACTED]" if sensitive_keys.search(str(k)) else redact(v, patterns)
            for k, v in value.items()
        }
    return value


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    status: str
    scores: dict[str, float] = field(default_factory=dict)
    latency_ms: float | None = None
    tokens: int | None = None
    error: str | None = None

    def validate(self) -> None:
        if not self.case_id or not re.fullmatch(r"[0-9a-f]{32}", self.case_id):
            raise ValidationError("case_id must be a 32-character hexadecimal privacy identifier")
        if self.status not in {"pass", "fail", "error", "skip"}:
            raise ValidationError("status must be pass, fail, error, or skip")
        for name, score in self.scores.items():
            if not name or not isinstance(score, (int, float)) or not math.isfinite(float(score)):
                raise ValidationError(f"invalid score: {name}")


@dataclass(frozen=True)
class Run:
    run_id: str
    evaluator: str
    model: str
    cases: tuple[CaseResult, ...]
    metadata: dict[str, str] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.run_id or not self.evaluator or not self.model:
            raise ValidationError("run_id, evaluator, and model are required")
        if not self.cases:
            raise ValidationError("a run must contain at least one case")
        for item in self.cases:
            item.validate()

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {"run_id": self.run_id, "evaluator": self.evaluator, "model": self.model, "cases": [asdict(c) for c in self.cases], "metadata": dict(sorted(self.metadata.items()))}


@dataclass(frozen=True)
class Policy:
    min_pass_rate: float = 0.0
    max_error_rate: float = 1.0
    max_regression: dict[str, float] = field(default_factory=dict)

    def validate(self) -> None:
        if not 0 <= self.min_pass_rate <= 1 or not 0 <= self.max_error_rate <= 1:
            raise ValidationError("pass/error rates must be between 0 and 1")
        if any(not math.isfinite(float(v)) or v < 0 for v in self.max_regression.values()):
            raise ValidationError("max_regression values must be finite and non-negative")


@dataclass(frozen=True)
class BundleManifest:
    name: str
    created_by: str
    privacy: str
    environment_digest: str
    run: dict[str, Any]
    policy: Policy = field(default_factory=Policy)
    schema: str = SCHEMA_VERSION
    files: dict[str, str] = field(default_factory=dict)
    signature: dict[str, str] | None = None

    def validate(self) -> None:
        if self.schema != SCHEMA_VERSION:
            raise ValidationError(f"unsupported schema: {self.schema}")
        if not self.name or not self.created_by or self.privacy != "case_ids_only":
            raise ValidationError("name, created_by, and privacy=case_ids_only are required")
        if not re.fullmatch(r"[0-9a-f]{64}", self.environment_digest):
            raise ValidationError("environment_digest must be a SHA-256 digest")
        self.policy.validate()

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        data = asdict(self)
        data["policy"] = asdict(self.policy)
        return data
