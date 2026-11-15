"""Locust Load Testing Suite for REVORA UAT & Production Readiness (Cycle 5, Issue #65).

Simulates:
1. Burst of 50 concurrent GitHub webhook events with HMAC-SHA256 signatures.
2. 200 concurrent developers browsing dashboard, pull requests, findings, and analytics exports.
"""

import hashlib
import hmac
import json
import os
import time
from locust import HttpUser, between, task


WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "uat-secure-webhook-secret-32bytes-minimum")


class WebhookBurstUser(HttpUser):
    """Simulates high-velocity GitHub Webhook delivery bursts (target: 50 concurrent webhooks)."""

    wait_time = between(0.1, 0.5)
    weight = 3

    @task
    def deliver_pull_request_webhook(self):
        pr_number = int(time.time() * 1000) % 10000 + 1
        payload = {
            "action": "synchronize",
            "number": pr_number,
            "pull_request": {
                "id": 800000 + pr_number,
                "number": pr_number,
                "title": f"Load Test Performance Optimization #{pr_number}",
                "state": "open",
                "head": {"sha": f"c5a1{pr_number}000000000000000000000000000000"},
                "base": {"ref": "main"},
            },
            "repository": {
                "id": 999001,
                "name": "revora-core",
                "full_name": "revora-org/revora-core",
                "owner": {"login": "revora-org"},
                "private": True,
            },
            "installation": {"id": 12345},
            "sender": {"login": "load-tester", "id": 777},
        }

        payload_bytes = json.dumps(payload).encode("utf-8")
        signature = "sha256=" + hmac.new(
            WEBHOOK_SECRET.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()

        headers = {
            "X-GitHub-Event": "pull_request",
            "X-GitHub-Delivery": f"load-{pr_number}-{time.time()}",
            "X-Hub-Signature-256": signature,
            "Content-Type": "application/json",
        }

        with self.client.post(
            "/api/v1/webhooks/github",
            data=payload_bytes,
            headers=headers,
            catch_response=True,
            name="/api/v1/webhooks/github [Burst]",
        ) as response:
            if response.status_code in (200, 202):
                response.success()
            elif response.status_code == 429:
                # Rate limit rejection under excessive burst is valid per policy
                response.success()
            else:
                response.failure(f"Unexpected status: {response.status_code}")


class DashboardAPIUser(HttpUser):
    """Simulates active developers and security engineers using REVORA."""

    wait_time = between(1.0, 3.0)
    weight = 7

    def on_start(self):
        self.token = None
        self._login()

    def _login(self):
        res = self.client.post(
            "/api/v1/auth/login",
            json={"email": "developer@revora.ai", "password": "SecurePassword123!"},
            name="/api/v1/auth/login",
        )
        if res.status_code == 200:
            self.token = res.json().get("access_token")

    @property
    def auth_headers(self):
        if not self.token:
            return {}
        return {"Authorization": f"Bearer {self.token}"}

    @task(4)
    def view_dashboard_analytics(self):
        self.client.get("/api/v1/analytics/dashboard", headers=self.auth_headers, name="/api/v1/analytics/dashboard")

    @task(3)
    def list_repositories(self):
        self.client.get("/api/v1/repositories", headers=self.auth_headers, name="/api/v1/repositories")

    @task(2)
    def list_pull_requests(self):
        self.client.get("/api/v1/pull-requests", headers=self.auth_headers, name="/api/v1/pull-requests")

    @task(2)
    def list_findings(self):
        self.client.get("/api/v1/findings", headers=self.auth_headers, name="/api/v1/findings")

    @task(1)
    def export_analytics_csv(self):
        self.client.get("/api/v1/analytics/export?format=csv", headers=self.auth_headers, name="/api/v1/analytics/export?format=csv")
