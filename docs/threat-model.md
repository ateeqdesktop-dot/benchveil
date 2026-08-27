# Threat model

## Assets

The sensitive assets are prompts, user inputs, model outputs, credentials, and local traces. The published asset is a benchmark claim: a set of aggregate measurements associated with a versioned environment and evaluator.

## Trust boundaries

The boundary is between the local case workspace and the published `.benchveil.zip`. Benchveil treats all archive bytes, paths, metadata, and signatures as untrusted input. The CLI does not execute archive content and does not make network calls.

## Properties

Benchveil provides deterministic canonicalization, removal of raw `input` and `output` fields in the pack path, HMAC-derived case identifiers, per-file hashes, optional Ed25519 authenticity, and explicit regression policies. It does not provide anonymity, evaluator honesty, semantic correctness, or encryption.

## Threats and controls

| Threat | Control | Residual risk |
|---|---|---|
| Prompt/output accidentally published | Pack strips raw fields and redacts sensitive metadata | A custom pre-processing pipeline can still publish data outside Benchveil |
| Case IDs reveal input hashes | IDs use a secret-bound HMAC, not plain hashing | Reuse or disclosure of the secret enables correlation |
| Bundle modified after review | SHA-256 file hashes and optional Ed25519 signature | Signature key custody remains the operator's responsibility |
| ZIP path traversal | Posix path validation and exact allowed member set | Future formats must preserve this invariant |
| False comparability | Manifest records evaluator/model/environment and policy | Users can still choose a poor benchmark |
| Malicious evaluator data | Benchveil verifies integrity, not truth | Independent review and calibration are required |

## Safe operating guidance

Keep `BENCHVEIL_SECRET` and private keys outside Git. Treat public bundles as metadata that may still be sensitive because unusual rates, model names, or timing can identify a workload. Review the generated archive before publishing it. For a vulnerability, follow [SECURITY.md](../SECURITY.md).
