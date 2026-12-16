"""P-256 JWK signature verification for relay device proofs."""
from __future__ import annotations

import base64
import binascii


class SignatureVerificationError(ValueError):
    """A device public key or signature could not be validated."""


def verify_es256_jwk(public_jwk: dict[str, str], message: bytes, signature: bytes) -> bool:
    if not isinstance(public_jwk, dict) or public_jwk.get("kty") != "EC" or public_jwk.get("crv") != "P-256":
        raise SignatureVerificationError("public_key_must_be_p256")
    if not isinstance(message, bytes) or not isinstance(signature, bytes) or not signature:
        raise SignatureVerificationError("signature_input_invalid")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError as exc:
        raise RuntimeError("Install relay crypto support: pip install 'termux-bridge[relay]'") from exc

    def decode_coord(value: str) -> int:
        if not isinstance(value, str) or len(value) > 64:
            raise SignatureVerificationError("public_coordinate_invalid")
        padded = value + "=" * (-len(value) % 4)
        try:
            raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        except (ValueError, UnicodeEncodeError, binascii.Error) as exc:
            raise SignatureVerificationError("public_coordinate_invalid") from exc
        if len(raw) != 32:
            raise SignatureVerificationError("public_coordinate_invalid")
        return int.from_bytes(raw, "big")

    x = decode_coord(public_jwk.get("x"))
    y = decode_coord(public_jwk.get("y"))
    try:
        key = ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
        key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False
    except ValueError as exc:
        raise SignatureVerificationError("public_key_point_invalid") from exc
