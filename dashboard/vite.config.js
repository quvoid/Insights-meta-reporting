import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { cpSync, existsSync, statSync, createReadStream } from 'node:fs';
import { homedir } from 'node:os';
import { extname, join, normalize } from 'node:path';

// Data is produced outside the app (the _shared build scripts write data.js, ig.js…, the lookup
// service writes lookups/). Keep those paths exactly as they are and copy them into dist on build.
const DATA = ['data.js', 'ig.js', 'insights.js', 'summary.js', 'regional.js', 'media', 'lookups', 'regional-data', 'raw-transcripts'];

const copyData = () => ({
  name: 'copy-data',
  apply: 'build',
  // The production server (~/Desktop/rivalbrief/prod.sh) serves the data from here instead, so it skips this 3 GB copy.
  closeBundle() {
    if (process.env.SKIP_DATA_COPY) return;
    for (const p of DATA) if (existsSync(p)) cpSync(p, `dist/${p}`, { recursive: true });
  },
});

// One address for everything locally (localhost:5180):
//   /, /features, /pricing, /legal, robots.txt, sitemap → the public site (built files in ~/Desktop/rivalbrief/site/dist)
//   /app, /login, /signup, /w/…, /intel… → this React app
//   /api → the workspace API; /logos → workspace brand logos
// In production these split into creatorads.in (public) and app.creatorads.in (app), served by Caddy.
const RB = join(homedir(), 'Desktop', 'rivalbrief');
const SITE = join(RB, 'site', 'dist');
const LOGOS = join(RB, 'frontend', 'public', 'logos');
const PUBLIC = /^\/($|features(\/|$)|pricing(\/|$)|legal(\/|$)|_astro\/|robots\.txt$|sitemap[^/]*\.xml$|favicon\.svg$)/;
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml',
  '.xml': 'application/xml', '.txt': 'text/plain', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp' };

function sendFile(res, file) {
  res.setHeader('Content-Type', TYPES[extname(file)] || 'application/octet-stream');
  createReadStream(file).pipe(res);
}
function inside(root, rel) {
  const f = normalize(join(root, rel));
  return f.startsWith(root) ? f : null; // no ../ escapes
}
const oneOrigin = () => ({
  name: 'one-origin',
  configureServer(server) {
    server.middlewares.use((req, res, next) => {
      const path = decodeURIComponent((req.url || '/').split('?')[0]);
      if (path.startsWith('/logos/')) {
        const f = inside(LOGOS, path.slice('/logos/'.length));
        if (f && existsSync(f) && statSync(f).isFile()) return sendFile(res, f);
        res.statusCode = 404; return res.end();
      }
      if (!PUBLIC.test(path)) return next();
      if (!existsSync(SITE)) { res.statusCode = 503; return res.end('Public site not built. Run: cd ~/Desktop/rivalbrief/site && npm run build'); }
      let f = inside(SITE, path);
      if (f && existsSync(f) && statSync(f).isDirectory()) f = join(f, 'index.html');
      if (f && existsSync(f)) return sendFile(res, f);
      res.statusCode = 404; return sendFile(res, join(SITE, '404.html'));
    });
  },
});

export default defineConfig({
  plugins: [oneOrigin(), react(), copyData()],
  publicDir: false,
  define: { __BUILD__: JSON.stringify(String(Date.now())) },
  server: {
    port: Number(process.env.PORT) || 5180,
    proxy: { '/api': 'http://127.0.0.1:8020' }, // workspace API (sign-in, setup, briefs)
  },
});
