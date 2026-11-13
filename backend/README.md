# REVORA Backend

FastAPI asynchronous REST API and worker execution service for the REVORA GitHub PR intelligence platform.

## Modules
- `app.api`: REST API routes (v1)
- `app.core`: Settings, database engine, security & rate limiters
- `app.models`: SQLAlchemy ORM models
- `app.schemas`: Pydantic data schemas & serialization contracts
- `app.services`: Domain service layer
- `app.repositories`: Database data access objects
- `app.workers`: Celery background tasks
- `app.integrations`: GitHub App client & webhook integrations
- `app.review_engine`: Review orchestration scaffolding

