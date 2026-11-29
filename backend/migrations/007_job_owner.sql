-- Which worker process holds a running job (host:pid), so a restarted worker requeues the jobs of a
-- process that is gone at once instead of waiting 30 minutes for them to look stale.
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS claimed_by text;
