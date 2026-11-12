-- The Facebook advertiser page a brand resolves to (matched by name once, then reused).
ALTER TABLE brands ADD COLUMN fb_page_id text, ADD COLUMN fb_page_name text;
CREATE INDEX observations_brand_source ON observations (brand_id, source);
