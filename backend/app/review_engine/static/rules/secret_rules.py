"""Secret Detection Rule Definitions and Entropy Utilities."""

import math
import re
from typing import Dict, List, Tuple
from app.review_engine.schemas import ReviewCategory, SecurityCategory, Severity

# (Rule ID, Regex Pattern, Title, Severity, CWE, OWASP, Description, Remediation)
SECRET_PATTERNS: List[Tuple[str, str, str, Severity, str, str, str, str]] = [
    (
        "REV-SEC-AWS-KEY",
        r"AKIA[0-9A-Z]{16}",
        "Hardcoded AWS Access Key ID Detected",
        Severity.CRITICAL,
        "CWE-798",
        "A07:2021 — Identification and Authentication Failures",
        "Active AWS Access Key ID appears to be hardcoded in changed lines.",
        "Remove the access key immediately, rotate IAM credentials, and load via AWS Secrets Manager or environment variables.",
    ),
    (
        "REV-SEC-GITHUB-TOKEN",
        r"gh[pousr]_[A-Za-z0-9_]{36,}",
        "Hardcoded GitHub Personal or App Token Detected",
        Severity.CRITICAL,
        "CWE-798",
        "A07:2021 — Identification and Authentication Failures",
        "Plaintext GitHub authentication token committed into repository.",
        "Revoke the token immediately in GitHub settings and store secrets in repository secrets.",
    ),
    (
        "REV-SEC-PRIVATE-KEY",
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
        "Private Cryptographic Key Embedded in Code",
        Severity.CRITICAL,
        "CWE-312",
        "A02:2021 — Cryptographic Failures",
        "Unencrypted private key block was found in the codebase.",
        "Delete the committed private key, generate new certificates and keypairs, and distribute via secure KMS.",
    ),
    (
        "REV-SEC-SLACK-WEBHOOK",
        r"https:\/\/hooks\.slack\.com\/services\/T[A-Z0-9]{8,12}\/B[A-Z0-9]{8,12}\/[A-Za-z0-9]{24}",
        "Exposed Slack Incoming Webhook URL",
        Severity.HIGH,
        "CWE-200",
        "A01:2021 — Broken Access Control",
        "Slack webhook URL committed directly allows posting unauthorized messages into internal channels.",
        "Invalidate the webhook in Slack app settings and provide webhook URLs via environment variables.",
    ),
    (
        "REV-SEC-STRIPE-KEY",
        r"(?:sk|rk)_live_[0-9a-zA-Z]{24,}",
        "Live Stripe Secret API Key Detected",
        Severity.CRITICAL,
        "CWE-798",
        "A07:2021 — Identification and Authentication Failures",
        "Live production Stripe key exposed. Grants full access to customer billing, charges, and payouts.",
        "Roll the Stripe key immediately in the Stripe Dashboard and configure via environment secrets.",
    ),
    (
        "REV-SEC-DATABASE-URI",
        r"(?:postgres|postgresql|mysql|mongodb(?:\+srv)?):\/\/[a-zA-Z0-9_\-\.]+:[^@\s\/]{4,}@[a-zA-Z0-9_\-\.]+",
        "Database Connection String with Plaintext Credentials",
        Severity.CRITICAL,
        "CWE-312",
        "A07:2021 — Identification and Authentication Failures",
        "Database connection URI embeds plaintext username and password.",
        "Remove database credentials from source. Use DATABASE_URL environment variables or IAM database authentication.",
    ),
]


def calculate_shannon_entropy(data: str) -> float:
    """Calculate the Shannon entropy of a string to evaluate randomness."""
    if not data:
        return 0.0

    entropy = 0.0
    length = len(data)
    occurrences = {}
    for char in data:
        occurrences[char] = occurrences.get(char, 0) + 1

    for count in occurrences.values():
        p_x = count / length
        entropy -= p_x * math.log2(p_x)

    return entropy

