#!/usr/bin/env python3
"""
Browser checks for the ShaloTrack website.

    python tests/serve.py &        # clean-URL server on :5500
    python tests/site_test.py      # or: python tests/site_test.py http://127.0.0.1:5500

Exits 1 on any failure.
"""
import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5500").rstrip("/")
PAGES = ["/", "/features", "/solutions", "/pricing", "/security", "/partners", "/about", "/contact",
         "/privacy", "/terms", "/warranty-and-support", "/delete-account"]
WIDTHS = [320, 390, 768, 1024, 1280, 1440]
OFFLINE_FONTS = False  # fonts are self-hosted now; kept for compatibility

fails, passes = [], 0


def check(ok, name):
    global passes
    if ok:
        passes += 1
    else:
        fails.append(name)
        print("  FAIL", name)


def route_fonts(ctx):
    if not OFFLINE_FONTS:
        return
    ctx.route("https://fonts.googleapis.com/**", lambda r: r.fulfill(status=200, content_type="text/css", body=""))
    ctx.route("https://fonts.gstatic.com/**", lambda r: r.abort())


# 0. Security policy: no inline styles anywhere, and the live policy doesn't allow them
import glob, os, re as _re
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _f in sorted(glob.glob(os.path.join(_ROOT, "*.html"))):
    _src = open(_f, encoding="utf-8").read()
    _n = len(_re.findall(r"\sstyle\s*=", _src)) + len(_re.findall(r"<style\b", _src))
    check(_n == 0, f"{os.path.basename(_f)}: no inline styles ({_n} found)")
_csp = _re.search(r"Content-Security-Policy:\s*(.+)", open(os.path.join(_ROOT, "_headers")).read()).group(1)
_style_src = _re.search(r"style-src([^;]*)", _csp).group(1)
check("'unsafe-inline'" not in _style_src and "'self'" in _style_src, f"_headers: style-src is self only ({_style_src.strip()})")

# 0b. Contact addresses: role inboxes only, each page links the right one, security.txt is valid
import json as _json, datetime as _dt
_pages = {os.path.basename(f): open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(_ROOT, "*.html"))}
for _name, _src in sorted(_pages.items()):
    _bad = sorted(set(_re.findall(r"[\w.+-]+@shalotrack\.com", _src)) - {"support@shalotrack.com", "sales@shalotrack.com", "security@shalotrack.com", "privacy@shalotrack.com"})
    check(not _bad, f"{_name}: only role addresses are published {_bad}")
check("mailto:security@shalotrack.com?subject=Security%20report" in _pages["security.html"], "security: 'Report it' goes to security@")
check("mailto:privacy@shalotrack.com" in _pages["privacy.html"], "privacy: requests go to privacy@")
check("mailto:support@shalotrack.com" in _pages["contact.html"] and "mailto:sales@shalotrack.com" in _pages["contact.html"], "contact: support@ and sales@ listed")
_ld = _json.loads(_re.search(r'<script\s+type="application/ld\+json">(.*?)</script>', _pages["index.html"], _re.S).group(1))
check(_ld.get("email") == "support@shalotrack.com" and {c.get("email") for c in _ld.get("contactPoint", [])} == {"support@shalotrack.com", "sales@shalotrack.com"},
      "home: business data lists support@ and sales@")
_sec = open(os.path.join(_ROOT, ".well-known", "security.txt"), encoding="utf-8").read()
_exp = _dt.datetime.fromisoformat(_re.search(r"^Expires:\s*(\S+)", _sec, _re.M).group(1).replace("Z", "+00:00"))
_now = _dt.datetime.now(_dt.timezone.utc)
check("Contact: mailto:security@shalotrack.com" in _sec, "security.txt: contact is security@")
check(_exp - _now > _dt.timedelta(days=30), f"security.txt: Expires {_exp.date()} is more than 30 days away (renew it if this fails)")
check(_exp - _now < _dt.timedelta(days=366), f"security.txt: Expires {_exp.date()} is within a year, as RFC 9116 asks")

import urllib.request as _ur
try:
    _r = _ur.urlopen(BASE + "/.well-known/security.txt", timeout=10)
    check(_r.status == 200 and "security@shalotrack.com" in _r.read().decode(), "security.txt is served at /.well-known/security.txt")
except Exception as _e:
    check(False, f"security.txt is served at /.well-known/security.txt ({_e})")

# 0c. Legal pages are finished: no draft wording, indexable, in the sitemap, linked from every footer
_sitemap = open(os.path.join(_ROOT, "sitemap.xml"), encoding="utf-8").read()
for _name, _path in [("privacy.html", "/privacy"), ("terms.html", "/terms"), ("delete-account.html", "/delete-account")]:
    _src = _pages[_name]
    _text = _re.sub(r"<[^>]+>", " ", _src)
    check(not _re.search(r"\[confirm|\bdraft\b|awaiting approval|TODO|TBD", _text, _re.I), f"{_name}: no draft or placeholder wording")
    check('name="robots"' not in _src, f"{_name}: indexable (no noindex)")
    check(f"<loc>https://shalotrack.com{_path}</loc>" in _sitemap, f"{_name}: listed in sitemap.xml")
for _name, _src in sorted(_pages.items()):
    check('href="/delete-account"' in _src or 'href="delete-account.html"' in _src, f"{_name}: footer links to Delete account")
check("5/2 6th Lane Wellahena, Welisara Ragama, Gampaha 11010" in _pages["privacy.html"], "privacy: names the registered address")
check("within 14 days" in _pages["privacy.html"], "privacy: promises a reply within 14 days")
check("Personal Data Protection Act, No. 9 of 2022" in _pages["privacy.html"], "privacy: names the PDPA")
check("not registered for VAT" in _pages["terms.html"] and "cancel before your tracker is installed" in _pages["terms.html"], "terms: VAT and refund rule stated")
check("competent courts of Sri Lanka" in _pages["terms.html"], "terms: courts of Sri Lanka")
check("Monday to Saturday, 8:30" in _pages["warranty-and-support.html"] and "Monday to Saturday, 8:30" in _pages["contact.html"], "support hours on warranty and contact pages")
check("More</strong>, then under Account tap <strong>Delete account" in _pages["delete-account.html"], "delete-account: in-app path matches the app (More > Account > Delete account)")
for _price in ["LKR 2,999", "LKR 5,499", "LKR 7,999"]:
    check(_price in _pages["pricing.html"], f"pricing: built-in fallback price {_price} present")
check(len(_re.findall(r'data-plan="(?:OneYear|TwoYears|ThreeYears)"', _pages["pricing.html"])) == 3, "pricing: three prices tagged for live updates")
_wr = open(os.path.join(_ROOT, "wrangler.jsonc"), encoding="utf-8").read()
check('"run_worker_first": ["/api/*"]' in _wr and '"main": "worker/index.js"' in _wr, "wrangler: Worker runs only for /api/*")
_ai = open(os.path.join(_ROOT, ".assetsignore"), encoding="utf-8").read().split()
check("worker" in _ai, ".assetsignore: Worker source is not published")

with sync_playwright() as p:
    browser = p.chromium.launch()

    # 1. Every page: loads, one h1, title + description, alt text, no console errors, no sideways scroll
    for w in WIDTHS:
        ctx = browser.new_context(viewport={"width": w, "height": 860})
        route_fonts(ctx)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        for path in PAGES:
            resp = page.goto(BASE + path, wait_until="load")
            check(resp and resp.status == 200, f"{path} @{w}: HTTP 200")
            over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            check(over <= 1, f"{path} @{w}: no horizontal overflow (got {over}px)")
            clipped = page.evaluate("""() => [...document.querySelectorAll('.display, .h2, .h3, .num, .statement, .telemetry span')]
                .filter(e => e.offsetParent && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim().slice(0, 24))""")
            check(not clipped, f"{path} @{w}: no headline wider than its box {clipped[:3]}")
            broken = page.evaluate("""() => [...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src'))""")
            check(not broken, f"{path} @{w}: every image loads {broken[:3]}")
            if w == 1280:
                check(page.locator("h1").count() == 1, f"{path}: exactly one h1")
                check(len(page.title()) > 10, f"{path}: has a title")
                check(page.locator('meta[name="description"]').count() == 1, f"{path}: has a meta description")
                check(page.locator("img:not([alt])").count() == 0, f"{path}: every img has alt")
                check(page.locator("html[lang=en]").count() == 1, f"{path}: lang=en")
        check(not errors, f"@{w}: no console errors {errors[:3]}")
        ctx.close()

    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    route_fonts(ctx)
    page = ctx.new_page()

    # 2. Every internal link and asset resolves
    seen = set()
    for path in PAGES:
        page.goto(BASE + path, wait_until="load")
        refs = page.evaluate("""() => [...document.querySelectorAll('a[href], link[href], script[src], img[src]')]
            .map(e => new URL(e.getAttribute('href') || e.getAttribute('src'), location.href))
            .filter(u => u.origin === location.origin).map(u => u.pathname + u.search)""")
        for r in refs:
            u = r
            if not u or u in seen:
                continue
            seen.add(u)
            st = page.request.get(BASE + u).status
            check(st == 200, f"link/asset {u} from {path} -> {st}")
    check(page.request.get(BASE + "/no-such-page").status == 404, "unknown URL returns 404")

    # 3. Home: the phone story follows the chapter in view
    page.goto(BASE + "/", wait_until="load")
    steps = page.locator(".step")
    check(steps.count() == 5, "home: five story chapters")
    steps.nth(2).scroll_into_view_if_needed()
    page.evaluate("document.querySelectorAll('.step')[2].scrollIntoView({block: 'center'})")
    page.wait_for_timeout(600)
    check(page.get_attribute(".story-phone", "data-step") == "2", "home: phone shows chapter 3 when it is in view")

    sizes = page.evaluate("[...document.querySelectorAll('.numbers .num')].map(e => parseFloat(getComputedStyle(e).fontSize))")
    check(len(sizes) == 3 and min(sizes) >= 100, f"home: giant numbers are giant {sizes}")

    # 4. Contact form: blocks bad input, then opens WhatsApp with the message
    page.goto(BASE + "/contact", wait_until="load")
    page.click("form[data-wa] button[type=submit]")
    check(page.get_attribute("input[name=name]", "aria-invalid") == "true", "contact: empty name is flagged")
    page.fill("input[name=name]", "Nimal <b>Perera</b>")
    page.fill("input[name=phone]", "12345")
    page.click("form[data-wa] button[type=submit]")
    check(page.get_attribute("input[name=phone]", "aria-invalid") == "true", "contact: bad phone is flagged")
    page.fill("input[name=phone]", "077 123 4567")
    captured = []
    page.route("https://wa.me/**", lambda r: (captured.append(r.request.url), r.abort()))
    page.click("form[data-wa] button[type=submit]")
    page.wait_for_timeout(500)
    check(len(captured) == 1 and urlparse(captured[0]).path == "/94716553852", "contact: opens WhatsApp to the right number")
    check(captured and "%3C" not in captured[0] and "Perera" in captured[0], "contact: markup stripped from the message")
    ctx.close()

    # 5a. Phone: the story chapter being shown is readable below the pinned phone
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    route_fonts(ctx)
    page = ctx.new_page()
    page.goto(BASE + "/", wait_until="load")
    for k in range(5):
        y = page.evaluate(f"""() => {{ const h = document.querySelectorAll('.step')[{k}].querySelector('h2');
            const stage = document.querySelector('.story-stage').getBoundingClientRect();
            return h.getBoundingClientRect().top + window.scrollY - window.innerHeight * 0.66; }}""")
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(400)
        shown = page.get_attribute(".story-phone", "data-step")
        vis = page.evaluate(f"""() => {{ const h = document.querySelectorAll('.step')[{k}].querySelector('h2').getBoundingClientRect();
            const s = document.querySelector('.story-stage').getBoundingClientRect();
            return h.top >= s.bottom - 2 && h.bottom <= window.innerHeight; }}""")
        check(shown == str(k) and vis, f"phone: chapter {k + 1} text visible while its screen shows (shown={shown}, visible={vis})")
    ctx.close()

    # 5. Mobile menu opens and closes
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    route_fonts(ctx)
    page = ctx.new_page()
    page.goto(BASE + "/pricing", wait_until="load")
    check(page.is_visible(".burger"), "mobile: menu button visible")
    page.click(".burger")
    check(page.is_visible("#mmenu"), "mobile: menu opens")
    check(page.get_attribute(".burger", "aria-expanded") == "true", "mobile: aria-expanded true")
    page.keyboard.press("Escape")
    check(not page.is_visible("#mmenu"), "mobile: Escape closes the menu")
    ctx.close()

    # 6. Pages are styled and navigable when opened straight from the folder (file://)
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    route_fonts(ctx)
    page = ctx.new_page()
    for f in ["index.html", "pricing.html", "privacy.html"]:
        page.goto(root.joinpath(f).as_uri(), wait_until="load")
        bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
        check(bg == "rgb(246, 247, 249)", f"file:// {f}: stylesheet applied (body {bg})")
    page.goto(root.joinpath("index.html").as_uri(), wait_until="load")
    page.click("nav.nav a[href='about.html']")
    check(page.url.endswith("/about.html"), "file://: header link opens about.html")
    ctx.close()

    # 7. Home reveals: every pinned scene fits between the header and the bottom of the screen
    PINS = {"/": [("n-wrap", "n-pin"), ("m-wrap", "m-pin"), ("i-wrap", "i-pin"), ("t-wrap", "t-pin")],
            "/features": [("f1-wrap", "f1-pin"), ("f2-wrap", "f2-pin")], "/solutions": [("s1-wrap", "s1-pin")],
            "/pricing": [("p1-wrap", "p1-pin")], "/security": [("x1-wrap", "x1-pin"), ("x2-wrap", "x2-pin")],
            "/partners": [("pa-wrap", "pa-pin")], "/about": [("a3-wrap", "a3-pin")], "/contact": [("ct-wrap", "ct-pin")]}
    for (w, h), (path, pins) in [(size, item) for size in [(1440, 900), (1280, 860), (1024, 768), (390, 844), (375, 667), (320, 640)] for item in PINS.items()]:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        route_fonts(ctx)
        page = ctx.new_page()
        page.goto(BASE + path, wait_until="load")
        hdr = page.evaluate("document.querySelector('.site-header').getBoundingClientRect().bottom")
        for wrap, pin in pins:
            for f in (0.1, 0.5, 0.95):
                page.evaluate(f"""() => {{ const r = document.querySelector('.{wrap}').getBoundingClientRect();
                    scrollTo({{top: r.top + scrollY + (r.height - innerHeight) * {f}, behavior: 'instant'}}); }}""")
                page.wait_for_timeout(150)
                box = page.evaluate(f"""() => {{ let t = 1e9, b = -1e9, l = 1e9, r = -1e9;
                    for (const c of document.querySelector('.{pin}').children) {{ const q = c.getBoundingClientRect();
                      if (!q.height) continue; t = Math.min(t, q.top); b = Math.max(b, q.bottom); l = Math.min(l, q.left); r = Math.max(r, q.right); }}
                    return [t, b, l, r]; }}""")
                ok = box[0] >= hdr - 2 and box[1] <= h + 2 and box[2] >= -2 and box[3] <= w + 2
                check(ok, f"reveal {path} {pin} @{w}x{h} at {int(f * 100)}%: fits below the header {[round(v) for v in box]}")
        ctx.close()

    # 8. Home reveals with reduced motion: the final state is shown, nothing stuck invisible
    ctx = browser.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce")
    route_fonts(ctx)
    page = ctx.new_page()
    page.goto(BASE + "/", wait_until="load")
    hidden = page.evaluate("""() => ['.n-n1', '.n-n2', '.n-l3', '.m-h2', '.m-side', '.i-route', '.i-c6', '.t-x3', '.t-L4']
        .filter(s => { const e = document.querySelector(s); return !e || parseFloat(getComputedStyle(e).opacity) < 1; })""")
    check(not hidden, f"reduced motion: reveal end states visible {hidden}")
    END = {"/features": ['.f1-scr.s0', '.f2-names > div.k4', '.f3-caps > div'], "/solutions": ['.s1-caps > p.c2', '.s1-m.m39'],
           "/pricing": ['.p1-it.i7'], "/security": ['.x1-body', '.x1-shackle', '.x2-sh'], "/partners": ['.pa-card.c2'],
           "/about": ['.a2-v.v2', '.a1-card.c4', '.a3-m.m4', '.a3-thx', '.a3-p.new'],
           "/contact": ['.ct-s.s1', '.ct-s.s2', '.ct-s.s3', '.ct-sheet', '.ct-marker']}
    for path, sels in END.items():
        page.goto(BASE + path, wait_until="load")
        bad = page.evaluate("(sels) => sels.filter(s => { const e = document.querySelector(s); return !e || parseFloat(getComputedStyle(e).opacity) < 1; })", sels)
        check(not bad, f"reduced motion {path}: end states visible {bad}")
    page.goto(BASE + "/contact", wait_until="load")
    check(page.evaluate("getComputedStyle(document.querySelector('.ct-chat')).display") == "none", "reduced motion /contact: chat hidden, installed car shown")
    page.goto(BASE + "/pricing", wait_until="load")
    check(page.evaluate("document.querySelector('.p1-num').textContent.trim()") == "8", "reduced motion: pricing counter shows 8")
    page.goto(BASE + "/about", wait_until="load")
    check(page.evaluate("document.querySelector('.a3-num').textContent.trim()") == "6", "reduced motion: team counter shows 6")
    check(page.evaluate("document.body.innerText.includes('Nethmi Wijekoon')"), "about: Nethmi Wijekoon credited")
    page.goto(BASE + "/solutions", wait_until="load")
    check(page.evaluate("document.querySelector('.s1-num').textContent.trim()") == "40", "reduced motion: solutions counter shows 40")
    ctx.close()

    # 9a. Scroll-linked numbers follow the scroll (set by site.js, so they also work in Safari)
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    route_fonts(ctx)
    page = ctx.new_page()
    for path, wrap, num, cases in [("/solutions", ".s1-wrap", ".s1-num", [(0.02, "1"), (0.45, "12"), (0.95, "40")]),
                                   ("/pricing", ".p1-wrap", ".p1-num", [(0.02, "0"), (0.48, "4"), (0.95, "8")]),
                                   ("/about", ".a3-wrap", ".a3-num", [(0.3, "5"), (0.9, "6")])]:
        page.goto(BASE + path, wait_until="load")
        for f, want in cases:
            page.evaluate(f"""() => {{ const r = document.querySelector('{wrap}').getBoundingClientRect();
                scrollTo({{top: r.top + scrollY + (r.height - innerHeight) * {f}, behavior: 'instant'}}); }}""")
            page.wait_for_timeout(150)
            got = page.evaluate(f"document.querySelector('{num}').textContent.trim()")
            check(got == want, f"{path} number at {int(f * 100)}% scroll is {want} (got {got})")
    ctx.close()

    # 9. Features chips jump to the right screen of the eight-screen phone
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    route_fonts(ctx)
    page = ctx.new_page()
    for k, anchor in enumerate(["live", "alerts", "history", "places", "sharing", "reports", "sos", "renewals"]):
        page.goto(BASE + "/features#" + anchor, wait_until="load")
        page.wait_for_timeout(1500)  # let the smooth scroll to the anchor finish
        shown = page.evaluate("""() => { const p = document.querySelector('.f1-stage').getBoundingClientRect();
            return [...document.querySelectorAll('.f1-scr')].map(e => Math.abs(e.getBoundingClientRect().top - p.top) < 40); }""")
        top_shown = max(i for i, v in enumerate(shown) if v)
        check(top_shown == k, f"features #{anchor}: phone shows screen {k + 1} (got {top_shown + 1})")
    # the tracker's wires plug into its case (a squashed wire drawing leaves them floating)
    page.goto(BASE + "/", wait_until="load")
    for w, h in [(1280, 860), (390, 844)]:
        page.set_viewport_size({"width": w, "height": h})
        page.evaluate("""() => { const r = document.querySelector('.t-wrap').getBoundingClientRect();
            scrollTo({top: r.top + scrollY + (r.height - innerHeight) * 0.95, behavior: 'instant'}); }""")
        page.wait_for_timeout(150)
        joined = page.evaluate("""() => { const f = document.querySelector('.t-L0 .t-face').getBoundingClientRect();
            const c = document.querySelector('.t-L0 .t-face svg + svg rect').getBoundingClientRect();
            return c.right > f.left && c.left < f.right && c.bottom > f.top && c.top < f.bottom; }""")
        check(joined, f"tracker @{w}: wires plug into the case")
    ctx.close()

    # 10. Live prices: new prices from /api/prices replace the built-in ones; a failure keeps them.
    #     While LIVE_PRICES is off in site.js, the built-in prices must stay whatever the API says.
    ctx = browser.new_context(viewport={"width": 1280, "height": 860})
    route_fonts(ctx)
    page = ctx.new_page()
    live_on = "var LIVE_PRICES = true;" in open(os.path.join(_ROOT, "JS", "site.js"), encoding="utf-8").read()
    if not live_on:
        page.route("**/JS/site.js*", lambda r: r.fulfill(status=200, content_type="application/javascript",
            body=open(os.path.join(_ROOT, "JS", "site.js"), encoding="utf-8").read()))
        page.route("**/api/prices", lambda r: r.fulfill(status=200, content_type="application/json",
            body='{"plans":{"OneYear":{"months":12,"priceLkr":3200},"TwoYears":{"months":24,"priceLkr":5900},"ThreeYears":{"months":36,"priceLkr":8400}}}'))
        page.goto(BASE + "/pricing", wait_until="load")
        page.wait_for_timeout(400)
        got = page.evaluate("[...document.querySelectorAll('.rows [data-plan]')].map(e => e.textContent.trim())")
        check(got == ["LKR 2,999", "LKR 5,499", "LKR 7,999"], f"pricing: live prices switched off, built-in prices kept {got}")
        # exercise the price code itself by switching it on in this browser only
        page.unroute("**/JS/site.js*")
        page.route("**/JS/site.js*", lambda r: r.fulfill(status=200, content_type="application/javascript",
            body=open(os.path.join(_ROOT, "JS", "site.js"), encoding="utf-8").read().replace("var LIVE_PRICES = false;", "var LIVE_PRICES = true;")))
        page.unroute("**/api/prices")
    live = '{"currency":"LKR","plans":{"OneYear":{"months":12,"priceLkr":3200,"warrantyMonths":12},"TwoYears":{"months":24,"priceLkr":5900,"warrantyMonths":24},"ThreeYears":{"months":36,"priceLkr":8400,"warrantyMonths":36}}}'
    page.route("**/api/prices", lambda r: r.fulfill(status=200, content_type="application/json", body=live))
    page.goto(BASE + "/pricing", wait_until="load")
    page.wait_for_timeout(400)
    got = page.evaluate("[...document.querySelectorAll('.rows [data-plan]')].map(e => e.textContent.trim())")
    check(got == ["LKR 3,200", "LKR 5,900", "LKR 8,400"], f"pricing: live prices applied {got}")
    notes = page.evaluate("[...document.querySelectorAll('[data-plan-note]')].map(e => e.textContent.trim())")
    check(notes == ["≈ LKR 2,950 a year · save LKR 500", "≈ LKR 2,800 a year · save LKR 1,200"], f"pricing: per-year and savings recalculated {notes}")
    page.goto(BASE + "/", wait_until="load")
    page.wait_for_timeout(400)
    got = page.evaluate("[...document.querySelectorAll('.rows [data-plan]')].map(e => e.textContent.trim())")
    check(got == ["LKR 3,200", "LKR 5,900", "LKR 8,400"], f"home: live prices applied {got}")
    page.unroute("**/api/prices")
    page.route("**/api/prices", lambda r: r.fulfill(status=200, content_type="application/json", body='{"plans":{"OneYear":{"priceLkr":-5},"TwoYears":{"priceLkr":"<b>1</b>"}}}'))
    page.goto(BASE + "/pricing", wait_until="load")
    page.wait_for_timeout(400)
    got = page.evaluate("[...document.querySelectorAll('.rows [data-plan]')].map(e => e.textContent.trim())")
    check(got == ["LKR 2,999", "LKR 5,499", "LKR 7,999"], f"pricing: bad data ignored, built-in prices kept {got}")
    page.unroute("**/api/prices")
    page.route("**/api/prices", lambda r: r.fulfill(status=503, body=""))
    page.goto(BASE + "/pricing", wait_until="load")
    page.wait_for_timeout(400)
    got = page.evaluate("[...document.querySelectorAll('.rows [data-plan]')].map(e => e.textContent.trim())")
    check(got == ["LKR 2,999", "LKR 5,499", "LKR 7,999"], f"pricing: API down, built-in prices kept {got}")

    # 11. Legal pages: "On this page" follows the section being read
    page.goto(BASE + "/privacy", wait_until="load")
    page.evaluate("document.getElementById('keep').scrollIntoView({behavior: 'instant'})")
    page.wait_for_timeout(400)
    on = page.evaluate("(document.querySelector('.doc-toc a.on') || {}).getAttribute ? document.querySelector('.doc-toc a.on').getAttribute('href') : null")
    check(on == "#keep", f"privacy: contents highlights the section in view (got {on})")
    for path in ["/privacy", "/terms", "/warranty-and-support", "/delete-account"]:
        page.goto(BASE + path, wait_until="load")
        ids = page.evaluate("[...document.querySelectorAll('.doc-toc a')].map(a => !!document.getElementById(a.getAttribute('href').slice(1)))")
        check(ids and all(ids), f"{path}: every contents link has its section")
    page.goto(BASE + "/no-such-page", wait_until="load")
    check(page.locator(".nf-links a").count() >= 4, "404: offers links to popular pages")
    ctx.close()
    browser.close()

print(f"\n{passes} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
