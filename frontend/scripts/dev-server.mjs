// Servidor de desenvolvimento sem dependências: serve os arquivos estáticos e repassa /api para o backend,
// reproduzindo a "mesma origem" que o Nginx oferece em produção.
//   node scripts/dev-server.mjs            → http://localhost:5173  (API em http://127.0.0.1:8000)
//   PORT=8080 BACKEND_URL=http://127.0.0.1:8001 node scripts/dev-server.mjs
import { createReadStream, statSync } from "node:fs";
import http from "node:http";
import { extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const RAIZ = resolve(fileURLToPath(new URL("..", import.meta.url)));
const PORTA = Number(process.env.PORT || 5173);
const BACKEND = new URL(process.env.BACKEND_URL || "http://127.0.0.1:8000");
const TIPOS = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
  ".woff": "font/woff", ".woff2": "font/woff2", ".json": "application/json",
};

function proxy(req, res) {
  const opcoes = { hostname: BACKEND.hostname, port: BACKEND.port, path: req.url, method: req.method,
    headers: { ...req.headers, host: BACKEND.host, "x-forwarded-for": req.socket.remoteAddress } };
  const p = http.request(opcoes, (r) => {
    res.writeHead(r.statusCode, r.headers);
    r.pipe(res);
  });
  p.on("error", () => {
    res.writeHead(502, { "Content-Type": "application/problem+json" });
    res.end(JSON.stringify({ status: 502, codigo: "BACKEND_INDISPONIVEL", detail: `Backend indisponível em ${BACKEND.origin}` }));
  });
  req.pipe(p);
}

function estatico(req, res) {
  let caminho = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (caminho === "/") caminho = "/index.html";
  const arquivo = normalize(join(RAIZ, caminho));
  if (!arquivo.startsWith(RAIZ) || /[\\/](scripts|tests|node_modules)[\\/]/.test(arquivo.slice(RAIZ.length))) {
    res.writeHead(403).end();
    return;
  }
  try {
    if (!statSync(arquivo).isFile()) throw new Error();
  } catch {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" }).end("Não encontrado");
    return;
  }
  res.writeHead(200, { "Content-Type": TIPOS[extname(arquivo)] || "application/octet-stream", "Cache-Control": "no-cache" });
  createReadStream(arquivo).pipe(res);
}

http
  .createServer((req, res) => (req.url.startsWith("/api/") ? proxy(req, res) : estatico(req, res)))
  .listen(PORTA, () => console.log(`MyBar frontend em http://localhost:${PORTA} (API → ${BACKEND.origin})`));
