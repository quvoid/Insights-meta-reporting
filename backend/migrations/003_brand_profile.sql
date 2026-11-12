-- Strategist-written brand profile: {line, archetype, weak[], beat[], threat}. Empty = use the data-derived defaults.
ALTER TABLE brands ADD COLUMN profile jsonb NOT NULL DEFAULT '{}';
-- Where a workspace's data came from when it wasn't collected live (e.g. "Imported from the Schbang dashboard").
ALTER TABLE workspaces ADD COLUMN origin text;
