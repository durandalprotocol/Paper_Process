-- G10 enforce DB-first PluginPreprocess job idempotence.

WITH ranked_jobs AS (
    SELECT
        preprocess_job_id,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, paper_id
            ORDER BY completed_at DESC, preprocess_job_id DESC
        ) AS row_rank
    FROM plugin_preprocess_jobs_asset_normalization
)
DELETE FROM plugin_preprocess_jobs_asset_normalization AS jobs
USING ranked_jobs
WHERE jobs.preprocess_job_id = ranked_jobs.preprocess_job_id
  AND ranked_jobs.row_rank > 1;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'plugin_preprocess_jobs_asset_normalization_run_id_paper_id_key'
    ) THEN
        ALTER TABLE plugin_preprocess_jobs_asset_normalization
            ADD CONSTRAINT plugin_preprocess_jobs_asset_normalization_run_id_paper_id_key
            UNIQUE (run_id, paper_id);
    END IF;
END $$;
