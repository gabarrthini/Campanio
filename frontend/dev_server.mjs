import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND_DIR = path.dirname(fileURLToPath(import.meta.url));
const HOST = '127.0.0.1';
const PORT = 5173;
const API_HOST = '127.0.0.1';
const API_PORT = 5000;

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.ico': 'image/x-icon',
};

function proxyApi(req, res) {
  const proxyReq = http.request(
    {
      hostname: API_HOST,
      port: API_PORT,
      path: req.url,
      method: req.method,
      headers: { ...req.headers, host: `${API_HOST}:${API_PORT}` },
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res);
    },
  );
  proxyReq.on('error', () => {
    if (!res.headersSent) {
      res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' });
    }
    res.end(JSON.stringify({ error: 'Backend server unavailable on 127.0.0.1:5000.' }));
  });
  req.pipe(proxyReq);
}

async function serveStatic(req, res, url) {
  let relPath = decodeURIComponent(url.pathname);
  if (relPath === '/') relPath = '/index.html';

  const candidate = path.resolve(FRONTEND_DIR, `.${relPath}`);
  if (candidate !== FRONTEND_DIR && !candidate.startsWith(FRONTEND_DIR + path.sep)) {
    res.writeHead(403);
    res.end('Forbidden');
    return;
  }

  let filePath = candidate;
  try {
    const st = await fs.stat(filePath);
    if (st.isDirectory()) filePath = path.join(FRONTEND_DIR, 'index.html');
  } catch {
    // Fall back to index.html for SPA routes without a file extension
    if (path.extname(relPath)) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    filePath = path.join(FRONTEND_DIR, 'index.html');
  }

  const ext = path.extname(filePath).toLowerCase();
  if (ext === '.css' && req.headers['sec-fetch-dest'] === 'script' && !url.searchParams.has('raw')) {
    const href = `${url.pathname}?raw=1`;
    res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8' });
    res.end(
      `const l = document.createElement('link');\nl.rel = 'stylesheet';\nl.href = ${JSON.stringify(href)};\ndocument.head.appendChild(l);\n`,
    );
    return;
  }

  const data = await fs.readFile(filePath);
  res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
  res.end(data);
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url || '/', `http://${HOST}:${PORT}`);
  if (url.pathname === '/api' || url.pathname.startsWith('/api/')) {
    proxyApi(req, res);
    return;
  }
  serveStatic(req, res, url).catch(() => {
    if (!res.headersSent) res.writeHead(500);
    res.end('Internal server error');
  });
});

server.listen(PORT, HOST, () => {
  console.log(`Campanio frontend dev server running at http://${HOST}:${PORT}/ (proxying /api -> http://${API_HOST}:${API_PORT})`);
});
