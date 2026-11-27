// One fresh upstream connection per request lets the Swarm VIP balance TCP connections.
import http from 'node:http';
import { readFileSync } from 'node:fs';

const assets = new Map(Object.entries({
  '/': ['index.html', 'text/html; charset=utf-8'],
  '/app.js': ['app.js', 'text/javascript; charset=utf-8'],
  '/style.css': ['style.css', 'text/css; charset=utf-8'],
  '/icon.svg': ['icon.svg', 'image/svg+xml'],
}).map(([path, [file, type]]) => [
  path, { type, data: readFileSync(new URL('./public/' + file, import.meta.url)) }
]));
const origins = (process.env.API_ORIGINS || 'http://api:8000').split(',').map(s => new URL(s));
let nextOrigin = 0;
function reply(res, status, value) {
  res.writeHead(status, {'content-type': 'application/json; charset=utf-8'});
  res.end(JSON.stringify(value));
}
async function proxy(req, res) {
  const headers = {};
  for (const key of ['content-type', 'idempotency-key']) {
    if (req.headers[key]) headers[key] = req.headers[key];
  }
  let body;
  if (req.method === 'POST') {
    const chunks = [];
    let size = 0;
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 2048) return reply(res, 413, {error: 'Túl nagy kérés.'});
      chunks.push(chunk);
    }
    body = Buffer.concat(chunks);
    headers['content-length'] = body.length;
  }
  const target = origins[nextOrigin];
  nextOrigin = (nextOrigin + 1) % origins.length;
  const upstream = http.request({
    hostname: target.hostname, port: target.port, path: req.url,
    method: req.method, agent: false, headers, timeout: 6500,
  }, incoming => {
    res.writeHead(incoming.statusCode, {'content-type': 'application/json; charset=utf-8'});
    incoming.on('error', () => res.destroy());
    incoming.pipe(res);
  });
  upstream.on('timeout', () => upstream.destroy(new Error('timeout')));
  upstream.on('error', () => {
    if (!res.headersSent) reply(res, 503, {error: 'Az API átmenetileg nem elérhető.'});
    else res.destroy();
  });
  upstream.end(body);
}
const server = http.createServer(async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
  if (req.method === 'GET' && req.url === '/health') return reply(res, 200, {ok: true});
  if (['GET','POST'].includes(req.method) && req.url.startsWith('/api/')) {
    try { await proxy(req, res); } catch { if (!res.headersSent) reply(res, 400, {error: 'Hiányos kérés.'}); }
    return;
  }
  const asset = req.method === 'GET' && assets.get(req.url);
  if (!asset) return reply(res, 404, {error: 'Ismeretlen oldal.'});
  res.writeHead(200, {'content-type': asset.type});
  res.end(asset.data);
});
server.requestTimeout = 10000;
server.headersTimeout = 10000;
server.listen(Number(process.env.PORT || 8080), process.env.BIND || '0.0.0.0');
