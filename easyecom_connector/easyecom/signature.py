import hashlib
import hmac

# ASSUMPTION: EasyEcom sends an HMAC-SHA256 hex digest of the raw request body in this header.
# Confirm the header name and scheme against the EasyEcom docs before go-live.
SIGNATURE_HEADER = "X-Easyecom-Signature"


def sign_body(secret: str, body: bytes) -> str:
	return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def verify_signature(secret: str, body: bytes, signature: str | None) -> bool:
	"""Constant-time check of the webhook signature. Returns False for any missing input."""
	if not secret or not signature or not body:
		return False
	expected = sign_body(secret, body)
	return hmac.compare_digest(expected, signature.strip().lower())
