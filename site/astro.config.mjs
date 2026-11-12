import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import react from '@astrojs/react';

// The public site: static HTML only. SITE_URL is the real domain once it is chosen.
export default defineConfig({
  site: process.env.SITE_URL || 'https://creatorads.in',
  trailingSlash: 'ignore',
  build: { format: 'directory' },
  integrations: [react(), sitemap({ filter: (p) => !p.includes('/404') })],
});
