// get-lumic.com: the static site, plus a thin layer for agents, films and headers.
// - Markdown for AI agents: a page with Accept: text/markdown, or "?mode=agent", returns its markdown copy (<path>index.md,
//   for the paths in MD_PAGES, which scripts/build_pages.py writes). A markdown request for a missing page gets a short
//   markdown 404.
// - Films: a byte-range request on /video/* gets 206 Partial Content (static assets return the whole file, and iPhone
//   Safari will not play a video that way).
// - Redirects: http:// and www.get-lumic.com -> https://get-lumic.com (same path and query), /about(/) -> /how-lumic-works/, the REDIRECTS map (old or short paths), and the assets' own 307s (/index.html,
//   /privacy) become 301s.
// - Headers: HSTS everywhere, a Link header on pages (llms.txt and the markdown copy), a day of browser cache on films
//   and images (their file names are reused when a film is replaced, so not longer than that). A versioned media URL gets
//   a year, immutable: a file name with a content hash in it (name.<8+ hex>.webp) or a ?v=<hash> query (the page's film
//   sources, which scripts/publish_keynote.py re-stamps when a film is replaced).
import { EmailMessage } from "cloudflare:email";

const APEX = "get-lumic.com";
// md-pages:start
const MD_PAGES = new Set(["/", "/ai-implementation/", "/managed-ai/", "/ai-consulting/", "/software-license-replacement/", "/ai-agent-skills/", "/services/", "/services/ap-automation/", "/services/ap-automation/po-matching/", "/services/cash-receipts-and-collections/", "/services/payroll/", "/services/month-end-close/", "/services/dashboards-and-reporting/", "/services/order-desk-and-customer-service/", "/portfolio/", "/how-lumic-works/", "/remote-ai-automation/", "/guardrails/", "/pricing/", "/industries/manufacturing/", "/industries/distribution/", "/industries/service-firms/", "/st-louis/", "/st-louis/ai-consulting/", "/st-louis/ai-automation/", "/st-louis/metro-east/", "/forward-deployed-engineers/", "/forward-deployed-engineers/small-business/", "/faq/", "/systems/", "/systems/quickbooks/", "/systems/netsuite/", "/systems/sage-100/", "/systems/sage-100/ap-automation/", "/systems/sage-100/ar-automation/", "/systems/sage-intacct/", "/systems/business-central/", "/systems/acumatica/", "/systems/xero/", "/systems/no-api/", "/resources/month-end-red-flags/", "/resources/how-to-implement-ai-in-a-small-business/", "/resources/ai-agent-for-accounting/", "/resources/how-to-choose-an-ai-implementation-partner/", "/resources/what-to-automate-first-in-a-st-louis-business/", "/resources/how-to-choose-an-ai-consultant-in-st-louis/", "/resources/how-much-does-ai-consulting-cost-in-st-louis/"]);
// md-pages:end
// Old or short paths -> their page (301), with and without the trailing slash. qa.py checks each one off localhost.
const REDIRECTS = {
  "/about": "/how-lumic-works/", "/about/": "/how-lumic-works/",
  "/retainer": "/managed-ai/", "/retainer/": "/managed-ai/",
  "/managed-agents": "/managed-ai/", "/managed-agents/": "/managed-ai/",
  "/managed-ai-agents": "/managed-ai/", "/managed-ai-agents/": "/managed-ai/",
  "/implementation": "/ai-implementation/", "/implementation/": "/ai-implementation/",
  "/consulting": "/ai-consulting/", "/consulting/": "/ai-consulting/",
  "/fde": "/forward-deployed-engineers/", "/fde/": "/forward-deployed-engineers/",
  "/installable-ai-jobs": "/ai-agent-skills/", "/installable-ai-jobs/": "/ai-agent-skills/",
  "/installable-jobs": "/ai-agent-skills/", "/installable-jobs/": "/ai-agent-skills/",
  "/agent-skills": "/ai-agent-skills/", "/agent-skills/": "/ai-agent-skills/",
  "/services/order-desk": "/services/order-desk-and-customer-service/", "/services/order-desk/": "/services/order-desk-and-customer-service/",
  "/team": "/how-lumic-works/#leadership", "/team/": "/how-lumic-works/#leadership",
  "/leadership": "/how-lumic-works/#leadership", "/leadership/": "/how-lumic-works/#leadership",
  "/contact": "/#contact", "/contact/": "/#contact",
};
// A target may carry a #fragment (/team -> /how-lumic-works/#leadership): the query goes before it, not into it.
function redirectTo(target, url) {
  const i = target.indexOf("#");
  const path = i < 0 ? target : target.slice(0, i), hash = i < 0 ? "" : target.slice(i);
  return new URL(path + url.search + hash, url).toString();
}
function mdFor(path) {
  if (path === "/index.html") return "/index.md";
  return MD_PAGES.has(path) ? path + "index.md" : null;
}
const NOT_FOUND_MD = `# Page not found

This page is not on get-lumic.com.

- Home: https://get-lumic.com/ (markdown: https://get-lumic.com/index.md)
- For AI agents: https://get-lumic.com/llms.txt
- Contact: hello@get-lumic.com or (618) 979-6837
`;
const HSTS = "max-age=31536000";
const link = (md) => '</llms.txt>; rel="describedby"; type="text/plain"' + (md ? `, <${md}>; rel="alternate"; type="text/markdown"` : "");
const MEDIA_CACHE = "public, max-age=86400";
const IMMUTABLE = "public, max-age=31536000, immutable";
const HASHED = /\.[0-9a-f]{8,}\.[a-z0-9]+$/i;
// CSS and JS: a year only when ?v= is this version's own hash. Any other ?v= (an old page during a promote, or a made-up one)
// keeps max-age=0, so a browser can never hold the wrong file for a year. scripts/build_pages.py writes the hashes.
// asset-v:start
const ASSET_V = {"/site.css": "71342bc4", "/home.css": "edbe6991", "/site.js": "c400d254"};
// asset-v:end
// Media cache: a year for a versioned URL (content-hash file name, or a ?v= query), else a day.
function mediaCache(url) {
  return HASHED.test(url.pathname) || url.searchParams.has("v") ? IMMUTABLE : MEDIA_CACHE;
}

function wantsMarkdown(req, url) {
  return url.searchParams.get("mode") === "agent" || /\btext\/markdown\b/i.test(req.headers.get("Accept") || "");
}

function finish(res, extra) {
  const r = new Response(res.body, res);
  r.headers.set("Strict-Transport-Security", HSTS);
  for (const [k, v] of Object.entries(extra || {})) {
    if (k === "Vary") r.headers.append(k, v); else r.headers.set(k, v);
  }
  return r;
}

// Stream bytes [start, end] of body without buffering the whole film.
function sliceStream(body, start, end) {
  let pos = 0;
  const reader = body.getReader();
  return new ReadableStream({
    async pull(ctl) {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) { ctl.close(); return; }
        const from = pos, to = pos + value.length - 1;
        pos += value.length;
        if (to < start) continue;
        if (from > end) { reader.cancel(); ctl.close(); return; }
        ctl.enqueue(value.subarray(Math.max(0, start - from), Math.min(value.length, end - from + 1)));
        if (to >= end) { reader.cancel(); ctl.close(); }
        return;
      }
    },
    cancel() { reader.cancel(); },
  });
}

const RANGE = /^bytes=(\d*)-(\d*)$/;

async function serveVideo(req, env) {
  const range = req.headers.get("Range");
  const plain = new Headers(req.headers);
  plain.delete("Range");
  const res = await env.ASSETS.fetch(new Request(req.url, { method: "GET", headers: plain, redirect: "manual" }));
  if (!res.ok) return finish(res);
  const h = new Headers(res.headers);
  h.set("Accept-Ranges", "bytes");
  h.set("Cache-Control", mediaCache(new URL(req.url)));
  h.set("Strict-Transport-Security", HSTS);
  const m = range && RANGE.exec(range.trim());
  if (!m || (m[1] === "" && m[2] === "")) {
    return new Response(req.method === "HEAD" ? null : res.body, { status: 200, headers: h });
  }
  let size = Number(res.headers.get("Content-Length")), buf = null;
  if (!size) {  // no length on the asset response (chunked): read it once to learn the size
    buf = new Uint8Array(await res.arrayBuffer());
    size = buf.length;
  }
  let start, end;
  if (m[1] === "") { start = Math.max(0, size - Number(m[2])); end = size - 1; }       // bytes=-N: the last N bytes
  else { start = Number(m[1]); end = m[2] === "" ? size - 1 : Math.min(Number(m[2]), size - 1); }
  const drop = () => { if (!buf) res.body.cancel(); };
  if (start >= size || start > end) {
    drop();
    return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${size}`, "Accept-Ranges": "bytes", "Strict-Transport-Security": HSTS } });
  }
  h.set("Content-Range", `bytes ${start}-${end}/${size}`);
  h.set("Content-Length", String(end - start + 1));
  if (req.method === "HEAD") { drop(); return new Response(null, { status: 206, headers: h }); }
  const body = buf ? buf.subarray(start, end + 1) : sliceStream(res.body, start, end);
  return new Response(body, { status: 206, headers: h });
}


// Checklist email capture: POST /api/checklist (one email field plus a hidden honeypot). A valid email is stored in the
// LEADS KV namespace as {email, ts, page, ua} and hello@ gets an alert (notify below); a filled honeypot gets a normal-looking success and nothing is stored.
// JSON callers get {ok, pdf, page}; a plain form post (no JS) gets a 303 to the checklist page.
const CHECKLIST_PAGE = "/resources/month-end-red-flags/";
const CHECKLIST_PDF = "/resources/month-end-red-flags.pdf";
const EMAIL_RE = /^[^\s@<>()[\]\,;:"]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;

async function checklist(req, env, url, ctx) {
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405, headers: { Allow: "POST", "Strict-Transport-Security": HSTS } });
  const json = /application\/json/i.test(req.headers.get("Content-Type") || "");
  let f = {};
  try {
    if (json) f = await req.json();
    else f = Object.fromEntries(await req.formData());
  } catch (e) { f = {}; }
  const ok = () => json
    ? new Response(JSON.stringify({ ok: true, pdf: CHECKLIST_PDF, page: CHECKLIST_PAGE }), { status: 200, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "Strict-Transport-Security": HSTS } })
    : new Response(null, { status: 303, headers: { Location: new URL(CHECKLIST_PAGE, url).toString(), "Strict-Transport-Security": HSTS } });
  if (String(f.website || "").trim()) return ok();                  // honeypot filled: a bot. Pretend success, store nothing.
  const email = String(f.email || "").trim().toLowerCase();
  if (email.length > 254 || !EMAIL_RE.test(email)) {
    return json
      ? new Response(JSON.stringify({ ok: false, error: "Enter a valid email address." }), { status: 400, headers: { "Content-Type": "application/json", "Strict-Transport-Security": HSTS } })
      : new Response("Enter a valid email address.", { status: 400, headers: { "Content-Type": "text/plain; charset=utf-8", "Strict-Transport-Security": HSTS } });
  }
  const ts = new Date().toISOString();
  const page = String(f.page || "").slice(0, 200);
  const ua = (req.headers.get("User-Agent") || "").slice(0, 300);
  if (env.LEADS) await env.LEADS.put(`lead:${ts}:${email}`, JSON.stringify({ email, ts, page, ua }));
  if (env.ALERT) ctx.waitUntil(notify(env, { email, ts, page }).catch((e) => console.error("signup alert failed:", e && e.message)));
  return ok();
}

// Sign-up alert: one plain-text email to hello@ per stored lead, through Cloudflare Email Routing on the
// notify.get-lumic.com subdomain (the apex MX stays on Microsoft 365). The ALERT binding can only send to
// hello@get-lumic.com, a verified destination. A failure is logged and never reaches the visitor.
const ALERT_FROM = "alerts@notify.get-lumic.com";
const ALERT_TO = "hello@get-lumic.com";

async function notify(env, { email, ts, page }) {
  const clean = (s) => String(s).replace(/[\r\n]+/g, " ");
  const id = `<${crypto.randomUUID()}@notify.get-lumic.com>`;
  const raw = [
    `From: get-lumic.com <${ALERT_FROM}>`,
    `To: ${ALERT_TO}`,
    `Reply-To: ${clean(email)}`,
    `Subject: New website sign-up: ${clean(email)}`,
    `Message-ID: ${id}`,
    `Date: ${new Date(ts).toUTCString()}`,
    "MIME-Version: 1.0",
    "Content-Type: text/plain; charset=utf-8",
    "",
    "A visitor signed up for the month-end checklist on get-lumic.com.",
    "",
    `Email: ${clean(email)}`,
    `Page:  ${clean(page || "(not given)")}`,
    `Time:  ${ts}`,
    "",
    "Stored in the LEADS KV namespace.",
  ].join("\r\n");
  await env.ALERT.send(new EmailMessage(ALERT_FROM, ALERT_TO, raw));
}

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.hostname === "www." + APEX || (url.hostname === APEX && url.protocol === "http:")) {
      url.hostname = APEX;
      url.protocol = "https:";
      return new Response(null, { status: 301, headers: { Location: url.toString(), "Strict-Transport-Security": HSTS } });
    }
    if (url.pathname === "/api/checklist") return checklist(req, env, url, ctx);
    const get = req.method === "GET" || req.method === "HEAD";
    if (get && REDIRECTS[url.pathname]) {
      return new Response(null, { status: 301, headers: { Location: redirectTo(REDIRECTS[url.pathname], url), "Strict-Transport-Security": HSTS } });
    }
    // Search engine ownership files: served at their exact .html path (the assets would redirect "x.html" to "x").
    if (get && /^\/google[0-9a-f]+\.html$/.test(url.pathname)) {
      const f = await env.ASSETS.fetch(new Request(new URL(url.pathname.replace(/\.html$/, ""), url), req), { redirect: "manual" });
      if (f.ok) return finish(f, { "Content-Type": "text/html; charset=utf-8" });
    }
    if (get && url.pathname.startsWith("/video/")) return serveVideo(req, env);

    const md = get && wantsMarkdown(req, url);
    const mdPath = mdFor(url.pathname);
    if (md && mdPath) {
      const res = await env.ASSETS.fetch(new Request(new URL(mdPath, url), req), { redirect: "manual" });
      if (res.ok) return finish(res, { "Content-Type": "text/markdown; charset=utf-8", "Vary": "Accept", "Link": link(mdPath) });
    }
    const res = await env.ASSETS.fetch(req, { redirect: "manual" });
    if (res.status === 307 || res.status === 302) {          // the assets' trailing-slash and /index.html redirects
      const loc = res.headers.get("Location");
      if (loc) return new Response(null, { status: 301, headers: { Location: new URL(loc, url).toString(), "Strict-Transport-Security": HSTS } });
    }
    if (md && res.status === 404) {
      return new Response(NOT_FOUND_MD, { status: 404, headers: { "Content-Type": "text/markdown; charset=utf-8", "Vary": "Accept", "Strict-Transport-Security": HSTS } });
    }
    const extra = {};
    if (mdPath || res.status === 404) extra.Vary = "Accept";
    if (/^text\/html/i.test(res.headers.get("Content-Type") || "")) extra.Link = link(mdPath);
    const good = res.ok || res.status === 304;   // a 304 replaces the headers the browser stored, so it carries the long cache too
    if ((url.pathname.startsWith("/img/") || url.pathname.startsWith("/fonts/")) && good) extra["Cache-Control"] = mediaCache(url);   // never a long cache on an error
    if (good && ASSET_V[url.pathname] && ASSET_V[url.pathname] === url.searchParams.get("v")) extra["Cache-Control"] = IMMUTABLE;
    return finish(res, extra);
  },
};
