// Test harness for tests/property/test_prop_worker.py (LO-10 property-based regression tests).
// Usage: node worker_harness.mjs <path-to-worker.mjs>  (stdin: JSON array of cases; stdout: JSON array of results)
// The worker copy has its `cloudflare:email` import stubbed out by the Python fixture. No network: env.ASSETS.fetch
// is mocked from each case's "asset" spec, and LEADS / ALERT bindings are in-memory stubs.
//
// Case: {url, method?, headers?: {k: v}, asset?: {status, headers?: {k: v}, body_b64?, chunks?: [int], content_length?: bool}}
// Result: {status, headers: {k: v}, body_b64, asset_calls: [{url, method, headers}]} or {error}
import { pathToFileURL } from "node:url";

const workerPath = process.argv[2];
const worker = (await import(pathToFileURL(workerPath).href)).default;

const NULL_BODY = new Set([101, 103, 204, 205, 304]);

function assetResponse(spec) {
  const status = spec.status ?? 200;
  const headers = new Headers(spec.headers || {});
  if (NULL_BODY.has(status)) return new Response(null, { status, headers });
  const bytes = Buffer.from(spec.body_b64 || "", "base64");
  // Split the body into chunks of the given sizes (the remainder goes in a final chunk) to exercise sliceStream.
  const parts = [];
  let pos = 0;
  for (const n of spec.chunks || []) {
    if (pos >= bytes.length) break;
    if (n <= 0) continue;
    parts.push(new Uint8Array(bytes.subarray(pos, pos + n)));
    pos += n;
  }
  if (pos < bytes.length) parts.push(new Uint8Array(bytes.subarray(pos)));
  let i = 0;
  const body = new ReadableStream({
    pull(ctl) {
      if (i < parts.length) ctl.enqueue(parts[i++]);
      else ctl.close();
    },
  });
  if (spec.content_length) headers.set("Content-Length", String(bytes.length));
  return new Response(body, { status, headers });
}

async function runCase(c) {
  const calls = [];
  const env = {
    ASSETS: {
      async fetch(req) {
        const r = req instanceof Request ? req : new Request(req);
        calls.push({ url: r.url, method: r.method, headers: Object.fromEntries(r.headers) });
        return assetResponse(c.asset || { status: 404 });
      },
    },
    LEADS: { async put() {} },
    ALERT: { async send() {} },
  };
  const ctx = { waitUntil() {}, passThroughOnException() {} };
  const req = new Request(c.url, { method: c.method || "GET", headers: c.headers || {}, redirect: "manual" });
  const res = await worker.fetch(req, env, ctx);
  const buf = res.body ? Buffer.from(await res.arrayBuffer()) : Buffer.alloc(0);
  return {
    status: res.status,
    headers: Object.fromEntries(res.headers),
    body_b64: buf.toString("base64"),
    asset_calls: calls,
  };
}

let input = "";
for await (const chunk of process.stdin) input += chunk;
const cases = JSON.parse(input);
const out = [];
for (const c of cases) {
  try {
    out.push(await runCase(c));
  } catch (e) {
    out.push({ error: String((e && e.stack) || e) });
  }
}
process.stdout.write(JSON.stringify(out));
