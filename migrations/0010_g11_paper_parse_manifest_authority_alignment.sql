ALTER TABLE paper_parses_mineru_structured_extraction
    ADD COLUMN IF NOT EXISTS bundle_root TEXT,
    ADD COLUMN IF NOT EXISTS result_zip_path TEXT,
    ADD COLUMN IF NOT EXISTS workspace_path TEXT,
    ADD COLUMN IF NOT EXISTS files TEXT[],
    ADD COLUMN IF NOT EXISTS structured_files JSONB;

UPDATE paper_parses_mineru_structured_extraction
SET bundle_root = COALESCE(
        paper_parses_mineru_structured_extraction.bundle_root,
        paper_parses_mineru_structured_extraction.workspace_ref
    ),
    workspace_path = COALESCE(
        paper_parses_mineru_structured_extraction.workspace_path,
        paper_parses_mineru_structured_extraction.workspace_ref
    ),
    result_zip_path = COALESCE(
        paper_parses_mineru_structured_extraction.result_zip_path,
        parse_bundles_mineru_structured_extraction.result_zip_path
    ),
    files = COALESCE(
        paper_parses_mineru_structured_extraction.files,
        parse_bundles_mineru_structured_extraction.files,
        ARRAY[]::TEXT[]
    ),
    structured_files = COALESCE(
        paper_parses_mineru_structured_extraction.structured_files,
        parse_bundles_mineru_structured_extraction.structured_files,
        '{}'::jsonb
    )
FROM parse_bundles_mineru_structured_extraction
WHERE parse_bundles_mineru_structured_extraction.paper_id = paper_parses_mineru_structured_extraction.paper_id
  AND (
    paper_parses_mineru_structured_extraction.bundle_root IS NULL
    OR paper_parses_mineru_structured_extraction.workspace_path IS NULL
    OR paper_parses_mineru_structured_extraction.files IS NULL
    OR paper_parses_mineru_structured_extraction.structured_files IS NULL
    OR paper_parses_mineru_structured_extraction.result_zip_path IS NULL
  );

UPDATE paper_parses_mineru_structured_extraction
SET bundle_root = COALESCE(bundle_root, workspace_ref),
    workspace_path = COALESCE(workspace_path, workspace_ref),
    files = COALESCE(files, ARRAY[]::TEXT[]),
    structured_files = COALESCE(structured_files, '{}'::jsonb)
WHERE bundle_root IS NULL
   OR workspace_path IS NULL
   OR files IS NULL
   OR structured_files IS NULL;

ALTER TABLE paper_parses_mineru_structured_extraction
    ALTER COLUMN bundle_root SET NOT NULL,
    ALTER COLUMN workspace_path SET NOT NULL,
    ALTER COLUMN files SET NOT NULL;

ALTER TABLE paper_parses_mineru_structured_extraction
    DROP COLUMN IF EXISTS workspace_ref;

ALTER TABLE parse_bundles_mineru_structured_extraction
    ADD COLUMN IF NOT EXISTS bundle_root TEXT;

UPDATE parse_bundles_mineru_structured_extraction
SET bundle_root = COALESCE(bundle_root, workspace_path)
WHERE bundle_root IS NULL;

ALTER TABLE parse_bundles_mineru_structured_extraction
    ALTER COLUMN bundle_root SET NOT NULL,
    ALTER COLUMN workspace_path SET NOT NULL;
