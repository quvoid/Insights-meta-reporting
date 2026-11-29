-- Keeps brand tables fast as workspaces grow: each source orders its rows by its own date field,
-- and the housekeeping deletes (old jobs, expired sessions) have an index to walk.
CREATE INDEX IF NOT EXISTS observations_meta_start ON observations (brand_id, (data->>'start_date') DESC NULLS LAST, id) WHERE source = 'meta';
CREATE INDEX IF NOT EXISTS observations_google_first ON observations (brand_id, (data->>'first_shown') DESC NULLS LAST, id) WHERE source = 'google';
CREATE INDEX IF NOT EXISTS observations_ig_date ON observations (brand_id, (data->>'date') DESC NULLS LAST, id) WHERE source = 'instagram';
CREATE INDEX IF NOT EXISTS jobs_finished ON jobs (finished_at) WHERE status IN ('done', 'failed', 'skipped');
CREATE INDEX IF NOT EXISTS sessions_expires ON sessions (expires_at);
CREATE INDEX IF NOT EXISTS briefs_ws_status ON briefs (workspace_id, status, id DESC);
