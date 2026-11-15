"""Automated Post-Deployment Smoke Verification Test Runner.

Evaluates UAT environment health, API endpoints, webhook authentication rejection,
and frontend accessibility without modifying staging state.
"""

import argparse
import sys
import httpx


def run_smoke_tests(base_url: str) -> bool:
    base_url = base_url.rstrip("/")
    print(f"\n[SMOKE TEST] Running verification against: {base_url}")
    client = httpx.Client(timeout=10.0, follow_redirects=True)

    all_passed = True

    # 1. Probe Backend Liveness
    try:
        live_resp = client.get(f"{base_url}/api/v1/health/live")
        if live_resp.status_code == 200 and live_resp.json().get("status") == "alive":
            print("  ✓ /api/v1/health/live: PASS (200 OK, status=alive)")
        else:
            print(f"  ✗ /api/v1/health/live: FAIL (Status {live_resp.status_code}: {live_resp.text})")
            all_passed = False
    except Exception as e:
        print(f"  ✗ /api/v1/health/live: ERROR ({e})")
        all_passed = False

    # 2. Probe Backend Readiness
    try:
        ready_resp = client.get(f"{base_url}/api/v1/health/ready")
        if ready_resp.status_code == 200 and ready_resp.json().get("status") == "ready":
            checks = ready_resp.json().get("checks", {})
            print(f"  ✓ /api/v1/health/ready: PASS (200 OK, checks={checks})")
        else:
            print(f"  ✗ /api/v1/health/ready: FAIL (Status {ready_resp.status_code}: {ready_resp.text})")
            all_passed = False
    except Exception as e:
        print(f"  ✗ /api/v1/health/ready: ERROR ({e})")
        all_passed = False

    # 3. Verify GitHub Webhook HMAC Rejection
    try:
        webhook_resp = client.post(
            f"{base_url}/api/v1/webhooks/github",
            content=b'{"action":"ping"}',
            headers={
                "Content-Type": "application/json",
                "X-GitHub-Delivery": "smoke-test-id",
                "X-GitHub-Event": "ping",
            },
        )
        if webhook_resp.status_code == 401:
            print("  ✓ Webhook HMAC Verification: PASS (401 Unauthorized for unsigned payload)")
        else:
            print(f"  ✗ Webhook HMAC Verification: FAIL (Expected 401, got {webhook_resp.status_code})")
            all_passed = False
    except Exception as e:
        print(f"  ✗ Webhook HMAC Verification: ERROR ({e})")
        all_passed = False

    # 4. Probe Frontend Root / Health
    try:
        fe_resp = client.get(f"{base_url}/")
        if fe_resp.status_code == 200 and ("REVORA" in fe_resp.text or "html" in fe_resp.text.lower()):
            print("  ✓ Frontend SPA Ingress: PASS (200 OK, valid SPA response)")
        else:
            print(f"  ✗ Frontend SPA Ingress: FAIL (Status {fe_resp.status_code})")
            all_passed = False
    except Exception as e:
        print(f"  ✗ Frontend SPA Ingress: ERROR ({e})")
        all_passed = False

    return all_passed


def main() -> None:
    parser = argparse.ArgumentParser(description="REVORA UAT Smoke Verification")
    parser.add_argument("--target", default="http://localhost", help="Base URL of the UAT target")
    args = parser.parse_args()

    success = run_smoke_tests(args.target)
    if not success:
        print("\n[SMOKE TEST] One or more verification checks failed.")
        sys.exit(1)

    print("\n[SMOKE TEST] All smoke verification checks passed successfully!")
    sys.exit(0)


if __name__ == "__main__":
    main()
