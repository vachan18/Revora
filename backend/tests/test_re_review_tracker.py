"""Unit tests for the legacy fingerprint-marker scrape in ReReviewTracker.

Reconciliation (new/recurring/resolved) is covered in test_incremental_rereview.py (Issue #115).
"""

from app.review_engine.re_review_tracker import ReReviewTracker


def test_extract_existing_fingerprints():
    existing_comments = [
        {
            "id": 1001,
            "body": "### SQL Injection\n<!-- revora-fingerprint: src/api/auth.py:45:bandit:B608 -->\nFix this please.",
        },
        {
            "id": 1002,
            "body": "Regular user comment without fingerprint",
        },
        {
            "id": 1003,
            "body": "### React XSS\n<!--   revora-fingerprint: src/components/Item.tsx:28:react/no-danger   -->",
        },
    ]

    fingerprints = ReReviewTracker.extract_existing_fingerprints(existing_comments)

    assert len(fingerprints) == 2
    assert "src/api/auth.py:45:bandit:B608" in fingerprints
    assert "src/components/Item.tsx:28:react/no-danger" in fingerprints


def test_extract_existing_fingerprints_accepts_stable_hex_markers_and_empty_bodies():
    fp = "ab" * 32
    comments = [{"id": 1, "body": f"<!-- revora-fingerprint: {fp} -->\n### Title"}, {"id": 2, "body": None}]
    assert ReReviewTracker.extract_existing_fingerprints(comments) == {fp}
