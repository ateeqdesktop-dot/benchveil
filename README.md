# Benchveil

> **Share benchmark evidence, not sensitive prompts.**

Benchveil is a local-first CLI and Python library for creating **privacy-first, verifiable benchmark bundles** for AI-agent evaluations. It lets a team compare a candidate agent with a baseline in CI without publishing raw user prompts, model outputs, or an observability account.

[![CI](https://github.com/ateeqdesktop-dot/benchveil/actions/workflows/ci.yml/badge.svg)](https://github.com/ateeqdesktop-dot/benchveil/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

## Why Benchveil exists

Agent-quality tools are good at collecting traces, evaluating trajectories, and visualising runs. Teams still face a practical collaboration problem: **how can a sensitive regression become a shareable, reviewable benchmark without sharing the case itself?** Benchveil answers with a deliberately small interchange contract:

| Published | Kept local |
|---|---|
| Stable HMAC-derived case IDs | Prompts and user inputs |
| Aggregate scores and rates | Model outputs |
| Evaluator/model/environment metadata | Credentials and raw traces |
| File hashes and optional Ed25519 signature | Local secrets |

Benchveil is not a hosted observability platform, an LLM judge, or a claim that statistics create anonymity. It is the integrity and privacy boundary around the benchmark artifact.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
benchveil init example.json
BENCHVEIL_SECRET='use-a-secret-kept-out-of-git' benchveil pack example.json example.benchveil.zip
benchveil verify example.benchveil.zip
```

The input fixture is intentionally simple. `benchveil pack` removes `input` and `output` fields, redacts sensitive metadata, derives stable case IDs with HMAC-SHA-256, and produces a deterministic ZIP bundle.

## Compare runs in CI

```bash
benchveil compare baseline.json candidate.json \
  --policy policy.json \
  --output comparison.json
benchveil report comparison.json --format markdown comparison.md
benchveil report comparison.json --format junit comparison.xml
benchveil report comparison.json --format sarif comparison.sarif
```

A policy can require a minimum pass rate, cap errors, and reject metric regression:

```json
{
  "min_pass_rate": 0.90,
  "max_error_rate": 0.05,
  "max_regression": {"quality": 0.03}
}
```

Exit code `0` means the candidate satisfies the policy. Exit code `1` means a tested regression. Exit code `2` means invalid input or configuration, while exit code `3` is reserved for integrity and security failures.

## Cryptographic verification

Install the optional signing dependency and generate a key pair:

```bash
pip install -e '.[signing]'
benchveil keygen private.key public.key
BENCHVEIL_SECRET='local-secret' benchveil pack example.json signed.benchveil.zip --private-key private.key
benchveil verify signed.benchveil.zip --public-key public.key
```

A signature proves that the manifest bytes were signed by the corresponding key and that the bundle was not modified. It does **not** prove that an evaluator was honest, that a model is safe, or that a benchmark is statistically representative.

## Architecture

Benchveil uses a small, dependency-light core: canonical JSON gives stable bytes; privacy transforms remove raw case content; the bundle layer writes and verifies a safe ZIP; comparison evaluates explicit policies; and reports target Markdown, JUnit, and SARIF. See [docs/architecture.md](docs/architecture.md) and [docs/threat-model.md](docs/threat-model.md).

## Project status

Benchveil is an early public preview. The v0.1 contract is intentionally narrow and suitable for local experiments and CI gates. The next milestones are OpenTelemetry/Langfuse adapters, stronger differential-privacy accounting, and an optional registry protocol. Breaking changes will be recorded in [CHANGELOG.md](CHANGELOG.md).

## Contributing

Contributions are welcome. Start with an issue describing the artifact contract or privacy property you want to change, add a regression fixture, run `python -m pytest`, and update the documentation. Please read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md) first.

## License

Benchveil is released under the Apache License 2.0. See [LICENSE](LICENSE).
