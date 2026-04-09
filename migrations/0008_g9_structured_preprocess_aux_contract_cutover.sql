-- G9 finish canonical column cutover for auxiliary StructuredPreprocess tables.

ALTER TABLE IF EXISTS block_index_physical_splitting
    ADD COLUMN IF NOT EXISTS page_index INTEGER,
    ADD COLUMN IF NOT EXISTS bbox_norm JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS source_refs JSONB NOT NULL DEFAULT '[]'::jsonb;

UPDATE block_index_physical_splitting
SET page_index = COALESCE(
    page_index,
    NULLIF(payload ->> 'page_index', '')::integer,
    0
)
WHERE page_index IS NULL;

ALTER TABLE IF EXISTS block_index_physical_splitting
    ALTER COLUMN page_index SET NOT NULL;

ALTER TABLE IF EXISTS block_index_physical_splitting
    DROP COLUMN IF EXISTS block_id;

ALTER TABLE IF EXISTS clean_texts_text_cleaning
    ADD COLUMN IF NOT EXISTS canonical_text_node_id UUID;

UPDATE clean_texts_text_cleaning
SET canonical_text_node_id = COALESCE(canonical_text_node_id, block_id)
WHERE canonical_text_node_id IS NULL;

DELETE FROM clean_texts_text_cleaning AS rows
WHERE NOT EXISTS (
    SELECT 1
    FROM canonical_text_nodes_physical_splitting AS parent
    WHERE parent.canonical_text_node_id = rows.canonical_text_node_id
);

ALTER TABLE IF EXISTS clean_texts_text_cleaning
    ALTER COLUMN canonical_text_node_id SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'clean_texts_canonical_text_node_id_fkey'
    ) THEN
        ALTER TABLE clean_texts_text_cleaning
            ADD CONSTRAINT clean_texts_canonical_text_node_id_fkey
            FOREIGN KEY (canonical_text_node_id)
            REFERENCES canonical_text_nodes_physical_splitting(canonical_text_node_id)
            ON DELETE CASCADE;
    END IF;
END $$;

ALTER TABLE IF EXISTS clean_texts_text_cleaning
    DROP COLUMN IF EXISTS block_id;

ALTER TABLE IF EXISTS clean_tables_table_structuring
    ADD COLUMN IF NOT EXISTS canonical_table_bundle_id UUID;

UPDATE clean_tables_table_structuring
SET canonical_table_bundle_id = COALESCE(canonical_table_bundle_id, raw_table_id)
WHERE canonical_table_bundle_id IS NULL;

DELETE FROM clean_tables_table_structuring AS rows
WHERE NOT EXISTS (
    SELECT 1
    FROM canonical_table_bundles_physical_splitting AS parent
    WHERE parent.canonical_table_bundle_id = rows.canonical_table_bundle_id
);

ALTER TABLE IF EXISTS clean_tables_table_structuring
    ALTER COLUMN canonical_table_bundle_id SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'clean_tables_canonical_table_bundle_id_fkey'
    ) THEN
        ALTER TABLE clean_tables_table_structuring
            ADD CONSTRAINT clean_tables_canonical_table_bundle_id_fkey
            FOREIGN KEY (canonical_table_bundle_id)
            REFERENCES canonical_table_bundles_physical_splitting(canonical_table_bundle_id)
            ON DELETE CASCADE;
    END IF;
END $$;

ALTER TABLE IF EXISTS clean_tables_table_structuring
    DROP COLUMN IF EXISTS raw_table_id;

ALTER TABLE IF EXISTS clean_images_image_understanding
    ADD COLUMN IF NOT EXISTS canonical_image_bundle_id UUID;

UPDATE clean_images_image_understanding
SET canonical_image_bundle_id = COALESCE(canonical_image_bundle_id, raw_image_id)
WHERE canonical_image_bundle_id IS NULL;

DELETE FROM clean_images_image_understanding AS rows
WHERE NOT EXISTS (
    SELECT 1
    FROM canonical_image_bundles_physical_splitting AS parent
    WHERE parent.canonical_image_bundle_id = rows.canonical_image_bundle_id
);

ALTER TABLE IF EXISTS clean_images_image_understanding
    ALTER COLUMN canonical_image_bundle_id SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'clean_images_canonical_image_bundle_id_fkey'
    ) THEN
        ALTER TABLE clean_images_image_understanding
            ADD CONSTRAINT clean_images_canonical_image_bundle_id_fkey
            FOREIGN KEY (canonical_image_bundle_id)
            REFERENCES canonical_image_bundles_physical_splitting(canonical_image_bundle_id)
            ON DELETE CASCADE;
    END IF;
END $$;

ALTER TABLE IF EXISTS clean_images_image_understanding
    DROP COLUMN IF EXISTS raw_image_id;
