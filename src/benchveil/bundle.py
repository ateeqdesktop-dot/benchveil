from __future__ import annotations

import base64
import hashlib
import json
import os
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from .core import BundleManifest, IntegrityError, ValidationError, canonical_json, sha256


def _safe_name(name: str) -> str:
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name:
        raise IntegrityError(f"unsafe archive path: {name}")
    return name


def _sign(payload: bytes, private_key: bytes) -> str:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        key = Ed25519PrivateKey.from_private_bytes(private_key)
        return base64.b64encode(key.sign(payload)).decode("ascii")
    except ImportError as exc:
        raise ValidationError("install benchveil[signing] to use signatures") from exc


def verify_signature(payload: bytes, signature: str, public_key: bytes) -> None:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        key = Ed25519PublicKey.from_public_bytes(public_key)
        key.verify(base64.b64decode(signature), payload)
    except ImportError as exc:
        raise ValidationError("install benchveil[signing] to verify signatures") from exc
    except Exception as exc:
        raise IntegrityError("signature verification failed") from exc


def pack_bundle(output: str | Path, manifest: BundleManifest, results: dict[str, Any], private_key: bytes | None = None) -> Path:
    manifest.validate()
    result_bytes = canonical_json(results)
    files = {"results.json": sha256(result_bytes)}
    data = manifest.to_dict()
    data["files"] = files
    unsigned = canonical_json(data)
    if private_key:
        data["signature"] = {"algorithm": "Ed25519", "value": _sign(unsigned, private_key)}
    manifest_bytes = canonical_json(data)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, payload in [("manifest.json", manifest_bytes), ("results.json", result_bytes)]:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, payload)
    return target


def verify_bundle(path: str | Path, public_key: bytes | None = None) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            for name in names:
                _safe_name(name)
            if set(names) != {"manifest.json", "results.json"}:
                raise IntegrityError("bundle must contain exactly manifest.json and results.json")
            manifest = json.loads(archive.read("manifest.json"))
            results_bytes = archive.read("results.json")
    except zipfile.BadZipFile as exc:
        raise IntegrityError("invalid ZIP bundle") from exc
    if manifest.get("schema") != "benchveil/v1":
        raise ValidationError("unsupported bundle schema")
    expected = manifest.get("files", {}).get("results.json")
    if expected != hashlib.sha256(results_bytes).hexdigest():
        raise IntegrityError("results.json hash mismatch")
    signature = manifest.get("signature")
    if signature and public_key:
        unsigned = dict(manifest)
        unsigned["signature"] = None
        # Signature is defined over the manifest with signature omitted.
        unsigned.pop("signature", None)
        verify_signature(canonical_json(unsigned), signature["value"], public_key)
    elif public_key and not signature:
        raise IntegrityError("public key supplied but bundle is unsigned")
    return {"manifest": manifest, "results": json.loads(results_bytes)}


def generate_keypair(private_path: str | Path, public_path: str | Path) -> None:
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:
        raise ValidationError("install benchveil[signing] to generate keys") from exc
    private = Ed25519PrivateKey.generate()
    Path(private_path).write_bytes(private.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()))
    Path(public_path).write_bytes(private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))
    os.chmod(private_path, 0o600)
