// Cache headers from src/worker.js, with the assets binding stubbed. Run: node --test tests/worker_cache.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(process.env.WORKER || new URL("../src/worker.js", import.meta.url), "utf8")
  .replace(/^import .*"cloudflare:email";$/m, "class EmailMessage {}");
const worker = (await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"))).default;
const REVALIDATE = "public, max-age=0, must-revalidate";
const DAY = "public, max-age=86400";
const YEAR = "public, max-age=31536000, immutable";

async function cache(path, status = 200) {
  const env = { ASSETS: { fetch: async () => new Response(status === 304 ? null : "x", { status, headers: { "Cache-Control": REVALIDATE } }) } };
  const res = await worker.fetch(new Request("https://get-lumic.com" + path), env, {});
  assert.equal(res.status, status);
  return res.headers.get("Cache-Control");
}

for (const status of [200, 304]) {
  test(`images and fonts keep their cache on a ${status}`, async () => {
    assert.equal(await cache("/img/founders/josh.jpg", status), DAY);
    assert.equal(await cache("/img/bridge.webp?v=1", status), YEAR);
    assert.equal(await cache("/fonts/a.2ee17598a9.woff2", status), YEAR);
  });
}
test("an error never gets a long cache", async () => {
  assert.equal(await cache("/img/gone.1234abcd.webp", 404), REVALIDATE);
  assert.equal(await cache("/img/bridge.webp?v=1", 500), REVALIDATE);
});
