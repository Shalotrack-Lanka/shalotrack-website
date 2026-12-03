// Unit checks for the website Worker (worker/index.js), with Cloudflare's cache and the API faked.
//     node tests/worker_test.mjs
// Exits 1 on any failure.
import worker from "../worker/index.js";

let passes = 0;
const fails = [];
const check = (ok, name) => { if (ok) passes++; else { fails.push(name); console.log("  FAIL", name); } };

// Fake caches.default: a Map keyed by URL that honours nothing but presence (enough for these checks).
const store = new Map();
globalThis.caches = {
  default: {
    match: async (key) => { const r = store.get(String(key)); return r ? r.clone() : undefined; },
    put: async (key, res) => { store.set(String(key), res.clone()); },
  },
};
const pending = [];
const ctx = { waitUntil: (p) => pending.push(p) };
const settle = async () => { await Promise.all(pending.splice(0)); };

let apiCalls = 0;
let apiReply = () => new Response("{}", { status: 500 });
globalThis.fetch = async (url) => { apiCalls++; check(String(url) === "https://api.shalotrack.com/api/public/prices", "Worker calls only the API's public price list"); return apiReply(); };

const get = (path, method = "GET") => worker.fetch(new Request("https://shalotrack.com" + path, { method }), {}, ctx);
const API_OK = {
  currency: "LKR", generatedAt: "2026-12-03T00:00:00Z",
  plans: [
    { duration: "OneYear", label: "1 year", months: 12, priceLkr: 2999, warrantyMonths: 12 },
    { duration: "TwoYears", label: "2 years", months: 24, priceLkr: 5499.0, warrantyMonths: 24 },
    { duration: "ThreeYears", label: "3 years", months: 36, priceLkr: 7999, warrantyMonths: 36, dealerMargin: 900 },
    { duration: "Lifetime", months: 999, priceLkr: 1 },
    { duration: "SixMonths", months: 6, priceLkr: -10 },
  ],
};

// 1. Only GET/HEAD /api/prices; anything else is refused
check((await get("/api/other")).status === 404, "unknown /api/* path -> 404");
check((await get("/api/prices", "POST")).status === 405, "POST /api/prices -> 405");

// 2. API down and nothing cached -> 503, never cached
apiReply = () => new Response("oops", { status: 502 });
let r = await get("/api/prices");
check(r.status === 204 && r.headers.get("Cache-Control") === "no-store", "API down, no copy -> 204 no-store (no console error)");
await settle();
check(store.size === 0, "a failure is never cached");

// 3. Good answer: cleaned, only known plans and fields, cached
apiReply = () => new Response(JSON.stringify(API_OK), { status: 200, headers: { "Content-Type": "application/json" } });
r = await get("/api/prices");
const body = await r.json();
await settle();
check(r.status === 200, "API up -> 200");
check(r.headers.get("Content-Type").startsWith("application/json") && r.headers.get("X-Content-Type-Options") === "nosniff", "JSON with nosniff");
check(JSON.stringify(Object.keys(body.plans)) === JSON.stringify(["OneYear", "TwoYears", "ThreeYears"]), `only valid known plans kept (${Object.keys(body.plans)})`);
check(body.plans.TwoYears.priceLkr === 5499 && body.plans.ThreeYears.dealerMargin === undefined, "prices kept, unknown fields dropped");
check(store.size === 2, "fresh and last-good copies cached");

// 4. Cached: the API is not asked again, whatever the query string
const before = apiCalls;
await get("/api/prices?bust=" + Math.random());
await get("/api/prices?x=1");
check(apiCalls === before, "cached answer served; query strings can't force an API call");

// 5. Fresh copy gone, API down -> last good copy served
for (const k of [...store.keys()]) if (k.includes("fresh")) store.delete(k);
apiReply = () => { throw new Error("network"); };
r = await get("/api/prices");
check(r.status === 200 && (await r.json()).plans.OneYear.priceLkr === 2999, "API down -> last good copy served");

// 6. Garbage from the API is rejected, last good copy still served
for (const k of [...store.keys()]) if (k.includes("fresh")) store.delete(k);
apiReply = () => new Response('{"plans":[{"duration":"OneYear","months":12,"priceLkr":"<script>"}]}', { status: 200 });
r = await get("/api/prices");
check(r.status === 200 && (await r.json()).plans.OneYear.priceLkr === 2999, "malformed API answer ignored");
apiReply = () => new Response("x".repeat(30000), { status: 200 });
for (const k of [...store.keys()]) if (k.includes("fresh")) store.delete(k);
r = await get("/api/prices");
check(r.status === 200, "oversized API answer ignored");

// 7. HEAD has no body
r = await get("/api/prices", "HEAD");
check(r.status === 200 && (await r.text()) === "", "HEAD -> 200 with no body");

console.log(`\n${passes} passed, ${fails.length} failed`);
process.exit(fails.length ? 1 : 0);
