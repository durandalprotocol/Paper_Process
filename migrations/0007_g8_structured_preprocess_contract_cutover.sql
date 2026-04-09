-- G8 complete StructuredPreprocess canonical contract cutover on live DB.

UPDATE fused_chunks_chunk_fusion
SET
    chunk_text = CASE
        WHEN COALESCE(chunk_text, '') = '' THEN COALESCE(fused_text, chunk_text, '')
        ELSE chunk_text
    END,
    source_text_node_ids = CASE
        WHEN COALESCE(array_length(source_text_node_ids, 1), 0) = 0 AND block_id IS NOT NULL
            THEN ARRAY[block_id]::uuid[]
        ELSE source_text_node_ids
    END
WHERE EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name = 'fused_chunks_chunk_fusion' AND column_name = 'block_id'
);

UPDATE cross_source_flags_cross_source_validation
SET chunk_ref = COALESCE(chunk_ref, chunk_id)
WHERE EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name = 'cross_source_flags_cross_source_validation' AND column_name = 'chunk_id'
)
  AND (chunk_ref IS NULL OR chunk_ref <> chunk_id);

ALTER TABLE IF EXISTS cross_source_flags_cross_source_validation
    ALTER COLUMN chunk_ref SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'cross_source_flags_chunk_ref_fkey'
    ) THEN
        ALTER TABLE cross_source_flags_cross_source_validation
            ADD CONSTRAINT cross_source_flags_chunk_ref_fkey
            FOREIGN KEY (chunk_ref)
            REFERENCES fused_chunks_chunk_fusion(chunk_id)
            ON DELETE CASCADE;
    END IF;
END $$;

ALTER TABLE IF EXISTS fused_chunks_chunk_fusion
    DROP COLUMN IF EXISTS block_id,
    DROP COLUMN IF EXISTS fused_text,
    DROP COLUMN IF EXISTS embedded_tables,
    DROP COLUMN IF EXISTS embedded_figures;

ALTER TABLE IF EXISTS cross_source_flags_cross_source_validation
    DROP COLUMN IF EXISTS chunk_id;
