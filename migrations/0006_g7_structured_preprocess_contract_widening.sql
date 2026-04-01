-- G7 widen StructuredPreprocess formal contract columns.

ALTER TABLE clean_texts_text_cleaning
    ADD COLUMN IF NOT EXISTS table_slots JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS figure_slots JSONB NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE clean_tables_table_structuring
    ADD COLUMN IF NOT EXISTS structured_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS key_datapoints JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS text_rendering TEXT NOT NULL DEFAULT '';

ALTER TABLE clean_images_image_understanding
    ADD COLUMN IF NOT EXISTS structured_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS key_datapoints JSONB NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE fused_chunks_chunk_fusion
    ADD COLUMN IF NOT EXISTS raw_text TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS analytical_value TEXT NOT NULL DEFAULT 'medium',
    ADD COLUMN IF NOT EXISTS content_nature TEXT NOT NULL DEFAULT 'narrative',
    ADD COLUMN IF NOT EXISTS embedded_tables JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS embedded_figures JSONB NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN IF NOT EXISTS char_start INTEGER,
    ADD COLUMN IF NOT EXISTS char_end INTEGER;

ALTER TABLE cross_source_flags_cross_source_validation
    ADD COLUMN IF NOT EXISTS text_value TEXT,
    ADD COLUMN IF NOT EXISTS table_value TEXT,
    ADD COLUMN IF NOT EXISTS figure_value TEXT;
