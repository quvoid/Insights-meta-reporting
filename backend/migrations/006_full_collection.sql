-- Everything the research dashboard needs, collected on demand for any brand:
-- the brand's own YouTube channel, and the transcripts / image text read from its ads.
ALTER TABLE brands ADD COLUMN IF NOT EXISTS youtube text;   -- channel URL or @handle; found on the homepage when blank

ALTER TABLE workspaces ALTER COLUMN sources SET DEFAULT '{meta,google,instagram,youtube,transcripts}';
-- Live workspaces pick up the new sources on their next collection. Imported ones (origin set) keep theirs.
UPDATE workspaces SET sources = sources || ARRAY['youtube', 'transcripts']
 WHERE origin IS NULL AND NOT ('youtube' = ANY(sources));

CREATE INDEX IF NOT EXISTS observations_youtube_views ON observations (brand_id, ((data->>'views')::bigint) DESC NULLS LAST, id) WHERE source = 'youtube';
