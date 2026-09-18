import hmac
import hashlib
import re
from typing import Tuple, List, Optional

# Regex patterns for detecting sensitive credentials
SECRET_PATTERNS = [
    ("GitHub Token", re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,255}")),
    ("GitHub Fine-Grained PAT", re.compile(r"github_pat_[A-Za-z0-9_]{50,255}")),
    ("Google / Gemini API Key", re.compile(r"AIza[0-9A-Za-z\-_]{30,45}")),
    ("AWS Access Key", re.compile(r"(?:A3T[A-Z0-9]|AKIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|ASIA)[A-Z0-9]{16}")),
    ("Generic Private Key", re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----")),
    ("Hardcoded Secret / Key Assignment", re.compile(r"""(?i)(?:api[_-]?key|client[_-]?secret|password|auth[_-]?token)\s*=\s*['"][A-Za-z0-9_\-\.\$]{8,}['"]"""))
]

def verify_github_signature(payload_bytes: bytes, signature_header: Optional[str], secret: Optional[str]) -> bool:
    """
    Verifies GitHub Webhook HMAC-SHA256 signature (X-Hub-Signature-256).
    If secret is not set in environment, allows requests with a warning for easy local dev.
    """
    if not secret:
        # Dev mode warning
        return True

    if not signature_header:
        print("[SECURITY WARNING] Missing X-Hub-Signature-256 header while GITHUB_WEBHOOK_SECRET is set.")
        return False

    if not signature_header.startswith("sha256="):
        print("[SECURITY WARNING] Invalid signature format (expected 'sha256=...').")
        return False

    expected_signature = signature_header[7:]
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    computed_signature = mac.hexdigest()

    is_valid = hmac.compare_digest(computed_signature, expected_signature)
    if not is_valid:
        print("[SECURITY ALERT] Webhook signature mismatch! Rejecting untrusted payload.")
    return is_valid

def scan_and_mask_secrets(code: str) -> Tuple[str, List[str]]:
    """
    Scans code for accidental hardcoded secrets/keys and redacts them.
    Returns: (sanitized_code, list_of_detected_leak_types)
    """
    sanitized = code
    detected = []

    for name, pattern in SECRET_PATTERNS:
        matches = list(pattern.finditer(sanitized))
        if matches:
            detected.append(name)
            for match in reversed(matches):
                start, end = match.span()
                matched_str = sanitized[start:end]
                # Replace with redacted placeholder
                sanitized = sanitized[:start] + f"[REDACTED_{name.upper().replace(' ', '_')}]" + sanitized[end:]

    return sanitized, detected
