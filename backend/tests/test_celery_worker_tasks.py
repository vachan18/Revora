"""Unit tests for Celery review worker tasks and webhook dispatch."""

from unittest.mock import AsyncMock, patch

from app.workers.tasks import process_review_job


def test_process_review_job_success():
    """Verify Celery task executes review job via GitHubReviewPublisher."""
    with patch("app.services.github_review_publisher.GitHubReviewPublisher.execute_review_job", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {"review_id": "rev-123", "status": "completed"}

        result = process_review_job("job-123", "repo-123", "pr-123")
        assert result["status"] == "completed"
        assert result["job_id"] == "job-123"
        assert result["result"]["status"] == "completed"


def test_process_review_job_failure_is_persisted_not_raised():
    """Retries are database-driven (job row + sweeper); the task must not raise and trigger a broker redelivery."""
    with patch("app.services.github_review_publisher.GitHubReviewPublisher.execute_review_job", new_callable=AsyncMock) as mock_exec:
        mock_exec.side_effect = RuntimeError("Temporary GitHub API failure")

        result = process_review_job("job-err", "repo-err", "pr-err")
        assert result["status"] == "error"
        assert "Temporary GitHub API failure" not in str(result)
