// ShaloTrack website Worker. Everything on the site is a static file served by Cloudflare's asset
// handler; this script runs ONLY for /api/* (see "run_worker_first" in wrangler.jsonc).
//
// GET /api/prices: the current customer prices for the Pricing and Home pages.
//   - Asks the ShaloTrack API's public price list, at most about once every 10 minutes per Cloudflare
//     location (edge cache), so visitors never reach the API directly.
//   - Passes on only the plan, months, price and warranty months, after checking each value.
//   - If the API is down or answers something odd, it serves the last good answer (kept for 7 days);
//     with no good answer at all it returns 204 (no content) and the pages keep the prices in their HTML.
//   - Same origin as the pages, so the site's Content-Security-Policy (connect-src 'self') stays as is.

const SOURCE = "https://api.shalotrack.com/api/public/prices";
const FRESH_KEY = "https://shalotrack.com/__cache/prices-fresh";
const STALE_KEY = "https://shalotrack.com/__cache/prices-stale";
const FRESH_SECONDS = 600; // edge copy younger than this is served without asking the API
const STALE_SECONDS = 7 * 24 * 3600; // last good copy, used only when the API fails
const BROWSER_SECONDS = 300;
const TIMEOUT_MS = 4000;

const DURATIONS = new Set(["ThreeMonths", "SixMonths", "OneYear", "TwoYears", "ThreeYears", "SixYears"]);

const SECURITY_HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "X-Content-Type-Options": "nosniff",
  "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
  "Referrer-Policy": "no-referrer",
  "X-Robots-Tag": "noindex",
};

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (url.pathname !== "/api/prices") {
      return json({ error: "Not found" }, 404, "no-store");
    }
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response(null, { status: 405, headers: { ...SECURITY_HEADERS, Allow: "GET, HEAD" } });
    }

    const body = await prices(ctx);
    // No prices to give: 204, not an error status, so visitors' consoles stay clean. The pages keep
    // the prices written in their HTML.
    if (!body) return new Response(null, { status: 204, headers: { ...SECURITY_HEADERS, "Cache-Control": "no-store" } });
    const res = json(body, 200, `public, max-age=${BROWSER_SECONDS}`);
    return request.method === "HEAD" ? new Response(null, res) : res;
  },
};

// Fixed cache keys: query strings and headers from the visitor can never create new cache entries
// or force a call to the API.
async function prices(ctx) {
  const cache = caches.default;

  const fresh = await cache.match(FRESH_KEY);
  if (fresh) return fresh.json();

  const live = await fetchFromApi();
  if (live) {
    ctx.waitUntil(Promise.all([
      cache.put(FRESH_KEY, cacheable(live, FRESH_SECONDS)),
      cache.put(STALE_KEY, cacheable(live, STALE_SECONDS)),
    ]));
    return live;
  }

  const stale = await cache.match(STALE_KEY);
  return stale ? stale.json() : null;
}

async function fetchFromApi() {
  try {
    const res = await fetch(SOURCE, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!res.ok) return null;
    const text = await res.text();
    if (text.length > 20000) return null; // the real answer is under 1 KB
    return clean(JSON.parse(text));
  } catch {
    return null;
  }
}

// Keep only well-formed plans and only the four fields the pages need.
function clean(data) {
  if (!data || !Array.isArray(data.plans)) return null;
  const plans = {};
  for (const p of data.plans.slice(0, 20)) {
    if (!p || !DURATIONS.has(p.duration)) continue;
    const price = Number(p.priceLkr);
    const months = Number(p.months);
    const warranty = Number(p.warrantyMonths);
    if (!Number.isFinite(price) || price <= 0 || price >= 1000000) continue;
    if (!Number.isInteger(months) || months <= 0 || months > 120) continue;
    plans[p.duration] = {
      months,
      priceLkr: Math.round(price),
      warrantyMonths: Number.isInteger(warranty) && warranty >= 0 && warranty <= 120 ? warranty : 0,
    };
  }
  if (Object.keys(plans).length === 0) return null;
  return { currency: "LKR", plans, generatedAt: new Date().toISOString() };
}

function cacheable(body, seconds) {
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${seconds}` },
  });
}

function json(body, status, cacheControl) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...SECURITY_HEADERS, "Cache-Control": cacheControl },
  });
}
