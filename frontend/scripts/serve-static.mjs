import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(process.argv[2] ?? "out");
const port = Number(process.argv[3] ?? process.env.PORT ?? 3000);

const contentTypes = new Map([
  [".css", "text/css; charset=utf-8"],
  [".html", "text/html; charset=utf-8"],
  [".js", "text/javascript; charset=utf-8"],
  [".json", "application/json; charset=utf-8"],
  [".png", "image/png"],
  [".svg", "image/svg+xml"],
  [".txt", "text/plain; charset=utf-8"],
  [".wasm", "application/wasm"],
]);

function candidatePaths(requestPath) {
  const decodedPath = decodeURIComponent(new URL(requestPath, "http://localhost").pathname);
  const cleanPath = decodedPath.replace(/^\/+/, "");
  return [
    path.join(root, cleanPath),
    path.join(root, `${cleanPath}.html`),
    path.join(root, cleanPath, "index.html"),
    path.join(root, "index.html"),
  ];
}

function resolveFile(requestPath) {
  for (const candidate of candidatePaths(requestPath)) {
    const resolved = path.resolve(candidate);
    if (!resolved.startsWith(`${root}${path.sep}`) && resolved !== root) {
      continue;
    }
    if (existsSync(resolved) && statSync(resolved).isFile()) {
      return resolved;
    }
  }
  return null;
}

createServer((request, response) => {
  const filePath = resolveFile(request.url ?? "/");
  if (filePath === null) {
    response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    response.end("Not found");
    return;
  }

  const contentType = contentTypes.get(path.extname(filePath)) ?? "application/octet-stream";
  const headers = { "Content-Type": contentType };
  if (filePath.includes(`${path.sep}_next${path.sep}static${path.sep}`)) {
    headers["Cache-Control"] = "public, max-age=31536000, immutable";
  }
  response.writeHead(200, headers);
  createReadStream(filePath).pipe(response);
}).listen(port, "0.0.0.0", () => {
  const script = path.relative(process.cwd(), fileURLToPath(import.meta.url));
  console.log(`${script} serving ${root} on http://0.0.0.0:${port}`);
});
