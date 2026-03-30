## G1 DB foundation migrations

This directory is introduced in the `G1 db-foundation` execute group for the
2026-03-30 Option M2 workflow.

- Current scope: schema scaffolding, meta tables, snapshot projection metadata.
- Not yet included: runner cutover, pgvector extension enablement, phase-level
  business tables, or final-output migrations.
- Migration entrypoint: `python -m paper_claim_graph.cli db-migrations`

The migration files here are truthful foundation artifacts only. They do not by
themselves mean that PostgreSQL has already become the live runtime authority.
