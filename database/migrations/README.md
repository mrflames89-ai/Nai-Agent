# Database migrations

Phase 0 uses SQLAlchemy metadata for local SQLite bootstrapping. Before PostgreSQL deployment or schema changes after the first release, move to Alembic migrations. Each migration must be reversible and recorded in `CHANGELOG.md`.

The canonical readable reference for the initial schema is `database/schemas/001_initial.sql`.
