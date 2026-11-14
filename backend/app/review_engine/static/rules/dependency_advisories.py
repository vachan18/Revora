"""Dependency Vulnerability Advisories and Unsafe Package Knowledge Base."""

import re
from typing import Dict, List, Optional, Tuple
from app.review_engine.schemas import ReviewCategory, SecurityCategory, Severity

# Known high-severity package vulnerabilities
# (Package Name, Affected Version Condition, CVE, Title, Severity, Description, Fixed Version)
KNOWN_ADVISORIES: List[Tuple[str, str, str, str, Severity, str, str]] = [
    # Python Packages
    (
        "django",
        r"^([0-2]\.|3\.[0-1]\.|3\.2\.[0-9]$|3\.2\.1[0-9]$|3\.2\.2[0-3]$)",
        "CVE-2024-24680",
        "Vulnerable Django Framework Version",
        Severity.CRITICAL,
        "Django versions prior to 3.2.24/4.2.10 are vulnerable to Denial of Service and SQL Injection in specific backends.",
        "3.2.24 or >=4.2.10",
    ),
    (
        "pyyaml",
        r"^([0-4]\.|5\.[0-3](\.|$))",
        "CVE-2020-14343",
        "Arbitrary Code Execution via PyYAML (CVE-2020-14343)",
        Severity.CRITICAL,
        "PyYAML versions prior to 5.4 allow arbitrary code execution when full_load or load is called without safe loader.",
        ">=5.4",
    ),
    (
        "requests",
        r"^([0-1]\.|2\.[0-9]\.|2\.1[0-9]\.)",
        "CVE-2018-18074",
        "Sensitive Authorization Header Leakage in Requests",
        Severity.HIGH,
        "Requests before 2.20.0 leaks HTTP Authorization headers to third-party hosts during HTTP 302 redirects.",
        ">=2.20.0",
    ),
    (
        "flask",
        r"^([0-1]\.|2\.[0-1]\.|2\.2\.[0-4]$)",
        "CVE-2023-30861",
        "Cookie Session Disclosure in Flask",
        Severity.HIGH,
        "Flask versions prior to 2.2.5 improperly handle cookie session generation in certain caching proxies.",
        ">=2.2.5",
    ),
    (
        "cryptography",
        r"^([0-9]\.|[1-3][0-9]\.|4[0-1]\.)",
        "CVE-2023-49083",
        "NULL Pointer Dereference in Python Cryptography",
        Severity.HIGH,
        "Cryptography package versions before 42.0.0 suffer from vulnerabilities in PKCS#7 parsing.",
        ">=42.0.0",
    ),
    # JavaScript / Node Packages
    (
        "lodash",
        r"^([0-3]\.|4\.(?:[0-9]|1[0-6]|17\.(?:[0-9]|1[0-9]|20))$)",
        "CVE-2021-23337",
        "Command Injection and Prototype Pollution in Lodash",
        Severity.CRITICAL,
        "Lodash versions prior to 4.17.21 are vulnerable to Command Injection via template and Prototype Pollution.",
        ">=4.17.21",
    ),
    (
        "axios",
        r"^0\.(?:[0-9]|1[0-9]|20\.|21\.[0-1]$)",
        "CVE-2021-3749",
        "Regular Expression Denial of Service in Axios",
        Severity.HIGH,
        "Axios versions below 0.21.2 are vulnerable to ReDoS via trim in data formatting.",
        ">=0.21.2",
    ),
    (
        "express",
        r"^([0-3]\.|4\.(?:[0-9]|1[0-8]\.))",
        "CVE-2024-29041",
        "Open Redirect and Path Traversal in Express",
        Severity.HIGH,
        "Express versions prior to 4.19.2 contain open redirect flaws when handling encodeURI.",
        ">=4.19.2",
    ),
    (
        "jsonwebtoken",
        r"^([0-8]\.)",
        "CVE-2022-23529",
        "Remote Code Execution via jsonwebtoken",
        Severity.CRITICAL,
        "jsonwebtoken prior to 9.0.0 allows attackers to craft toxic secret/key objects invoking arbitrary methods.",
        ">=9.0.0",
    ),
]


def check_package_advisory(package_name: str, version_str: str) -> Optional[Tuple[str, str, Severity, str, str]]:
    """Check if package version matches a known security advisory."""
    pkg_clean = package_name.strip().lower()
    clean_version = version_str.strip().lstrip("^~=<>v")

    for pkg, ver_pattern, cve, title, severity, desc, fix in KNOWN_ADVISORIES:
        if pkg == pkg_clean:
            if re.search(ver_pattern, clean_version):
                return cve, title, severity, desc, fix

    return None

