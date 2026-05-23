import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const root = path.resolve(import.meta.dirname, "..");
const chunksDir = path.join(root, ".next", "static", "chunks");
const budgets = {
  totalJsGzipBytes: 1_100_000,
  largestJsGzipBytes: 350_000,
  totalJsRawBytes: 3_500_000,
};

function walk(dir) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const fullPath = path.join(dir, entry.name);
    return entry.isDirectory() ? walk(fullPath) : [fullPath];
  });
}

const jsFiles = walk(chunksDir).filter((file) => file.endsWith(".js"));
if (jsFiles.length === 0) {
  throw new Error("No Next.js JavaScript chunks found. Run pnpm build first.");
}

const chunks = jsFiles.map((file) => {
  const buffer = fs.readFileSync(file);
  return {
    file: path.relative(root, file),
    rawBytes: buffer.length,
    gzipBytes: zlib.gzipSync(buffer).length,
  };
});

const totalJsRawBytes = chunks.reduce((sum, chunk) => sum + chunk.rawBytes, 0);
const totalJsGzipBytes = chunks.reduce((sum, chunk) => sum + chunk.gzipBytes, 0);
const largest = chunks.reduce((max, chunk) => (chunk.gzipBytes > max.gzipBytes ? chunk : max));

const report = {
  budgets,
  actual: {
    chunkCount: chunks.length,
    totalJsRawBytes,
    totalJsGzipBytes,
    largestJsChunk: largest,
  },
};

const failures = [];
if (totalJsRawBytes > budgets.totalJsRawBytes) {
  failures.push(`total raw JS ${totalJsRawBytes} > ${budgets.totalJsRawBytes}`);
}
if (totalJsGzipBytes > budgets.totalJsGzipBytes) {
  failures.push(`total gzip JS ${totalJsGzipBytes} > ${budgets.totalJsGzipBytes}`);
}
if (largest.gzipBytes > budgets.largestJsGzipBytes) {
  failures.push(
    `largest gzip JS ${largest.file} ${largest.gzipBytes} > ${budgets.largestJsGzipBytes}`,
  );
}

console.log(JSON.stringify(report, null, 2));
if (failures.length > 0) {
  throw new Error(`Frontend budget check failed: ${failures.join("; ")}`);
}
