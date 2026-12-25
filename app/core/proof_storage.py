import re
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from app.core.config import Settings

PROOF_SIGNATURES = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"%PDF-", ".pdf"),
)
PROOF_KEY_PATTERN = re.compile(r"proofs/[0-9a-f]{32}\.(?:jpg|png|pdf)\Z")


class InvalidProofError(ValueError):
    pass


class ProofTooLargeError(ValueError):
    pass


def store_delivery_proof(upload: BinaryIO, settings: Settings) -> str:
    header = upload.read(16)
    extension = next(
        (extension for signature, extension in PROOF_SIGNATURES if header.startswith(signature)),
        None,
    )
    if extension is None:
        raise InvalidProofError("Proof must be a JPEG, PNG, or PDF file")

    relative_path = f"proofs/{uuid4().hex}{extension}"
    destination = settings.upload_dir / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    size = len(header)

    try:
        with destination.open("xb") as proof_file:
            if size > settings.max_proof_size_bytes:
                raise ProofTooLargeError("Proof exceeds the maximum allowed size")
            proof_file.write(header)
            while chunk := upload.read(64 * 1024):
                size += len(chunk)
                if size > settings.max_proof_size_bytes:
                    raise ProofTooLargeError("Proof exceeds the maximum allowed size")
                proof_file.write(chunk)
    except (OSError, ProofTooLargeError):
        destination.unlink(missing_ok=True)
        raise

    return relative_path


def resolve_delivery_proof(relative_path: str, settings: Settings) -> Path | None:
    if not PROOF_KEY_PATTERN.fullmatch(relative_path):
        return None
    root = settings.upload_dir.resolve()
    proof = (settings.upload_dir / relative_path).resolve()
    if root not in proof.parents or not proof.is_file():
        return None
    return proof


def delete_delivery_proof(relative_path: str, settings: Settings) -> None:
    proof = resolve_delivery_proof(relative_path, settings)
    if proof is not None:
        proof.unlink(missing_ok=True)
