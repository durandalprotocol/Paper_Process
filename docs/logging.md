# Logging Strategy

## Purpose

Logs must support:

1. execute-phase fast regression,
2. replay structural verification,
3. formal-test troubleshooting,
4. auditability for invalid-run and gate failures.

## Required event families

- `phase0:paragraph_clean`
- `phase0:visual_extract`
- `phase0:assemble_prepared`
- `phase1:paper_extract`
- `phase2:relation_check`
- `phase2:feedback_retry`
- `phase3:controversy`
- `run:telemetry`

## Required fields

- `run_id`
- `paper_id` where applicable
- `phase`
- `provider_tier`
- `sdk_family`
- `request_mode`
- `request_path`
- `config_source`
- `timeout_sec`
- `attempt`
- `latency_ms`
- `paper_concurrency_limit`
- `network_worker_limit`
- `invalid_run`
- `blocked_after_phase`
- `gate_failures`
- `artifact_path`
- `degraded`

## Redaction rules

- never log secrets
- never log raw provider payloads
- never log full private endpoints
- only log sanitized provider/model summaries and route metadata

## Manifest/log consistency

`manifest.json`, `flow.log`, `data.log`, and `logs/<run_id>/index.json` must tell the same story for:

- timeout wiring
- retry behavior
- concurrency behavior
- provider summary
- invalid-run / gate failure state
