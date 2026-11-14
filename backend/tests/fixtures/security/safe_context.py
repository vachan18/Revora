# ruff: noqa: F821
# Controlled Safe Context Fixture for False-Positive Dismissal & Context Validation

# This commented-out call must be dismissed as false positive:
# eval("malicious_code()")

def safe_database_query(user_id):
    # Parameterized SQL query (Mitigated, not vulnerable)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))

def safe_html_rendering(user_input):
    # Sanitized through DOMPurify / validator (Mitigated, not vulnerable)
    sanitized = DOMPurify.sanitize(user_input)
    element.innerHTML = sanitized

def safe_crypto_comparison(user_sig, expected_sig):
    # Constant-time comparison (Mitigated)
    return hmac.compare_digest(user_sig, expected_sig)

# Documentation placeholder (Dummy secret, must be dismissed)
DUMMY_KEY = "AKIAIOSFODNN7EXAMPLE"

