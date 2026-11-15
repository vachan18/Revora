"""Test Settings and Analytics Endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_settings_and_analytics(client: AsyncClient, auth_headers: dict):
    # Setup Repo
    repo_res = await client.post(
        "/api/v1/repositories",
        json={
            "github_repo_id": 99001122,
            "organization_id": "test-org-id",
            "name": "revora-analytics-test",
            "full_name": "vachan18/revora-analytics-test",
            "owner_login": "vachan18",
        },
        headers=auth_headers,
    )
    repo_id = repo_res.json()["id"]

    # 1. Get Repo Config
    cfg_res = await client.get(
        f"/api/v1/settings/repositories/{repo_id}/config",
        headers=auth_headers,
    )
    assert cfg_res.status_code == 200
    assert cfg_res.json()["rules_profile"] == "strict"

    # 2. Patch Repo Config
    patch_cfg_res = await client.patch(
        f"/api/v1/settings/repositories/{repo_id}/config",
        json={"rules_profile": "balanced", "auto_review_enabled": True},
        headers=auth_headers,
    )
    assert patch_cfg_res.status_code == 200
    assert patch_cfg_res.json()["rules_profile"] == "balanced"

    # 3. Create AI Provider
    ai_payload = {
        "provider_name": "gemini",
        "model_name": "gemini-1.5-pro",
        "api_key": "AIzaSySecretApiKey1234567890",
        "is_default": True,
    }
    ai_res = await client.post(
        "/api/v1/settings/ai-providers",
        json=ai_payload,
        headers=auth_headers,
    )
    assert ai_res.status_code == 201
    ai_data = ai_res.json()
    assert "AIza" in ai_data["masked_api_key"]
    assert "..." in ai_data["masked_api_key"]  # Verify key is masked!
    assert "AIzaSySecretApiKey1234567890" not in ai_data["masked_api_key"]

    # 4. List AI Providers
    list_ai_res = await client.get("/api/v1/settings/ai-providers", headers=auth_headers)
    assert list_ai_res.status_code == 200
    assert len(list_ai_res.json()) >= 1

    # 4b. Create Groq AI Provider & Test endpoint
    groq_payload = {
        "provider_name": "groq",
        "model_name": "llama-3.3-70b-versatile",
        "api_key": "gsk_secretGroqApiKey12345",
        "is_default": False,
    }
    groq_res = await client.post(
        "/api/v1/settings/ai-providers",
        json=groq_payload,
        headers=auth_headers,
    )
    assert groq_res.status_code == 201
    groq_id = groq_res.json()["id"]

    # Test the AI provider test connection endpoint
    test_res = await client.post(
        f"/api/v1/settings/ai-providers/{groq_id}/test",
        headers=auth_headers,
    )
    assert test_res.status_code == 200
    assert test_res.json()["provider_name"] == "groq"
    assert "healthy" in test_res.json()

    # 5. Dashboard Analytics
    analytics_res = await client.get("/api/v1/analytics/dashboard", headers=auth_headers)
    assert analytics_res.status_code == 200
    analytics_data = analytics_res.json()
    assert "total_reviews" in analytics_data
    assert "severities" in analytics_data
    assert "categories" in analytics_data

