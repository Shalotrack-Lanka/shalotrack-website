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
         "/privacy", "/terms", "/warranty-and-support"]
WIDTHS = [320, 390, 768, 1024, 1280, 1440]
OFFLINE_FONTS = "--offline-fonts" in sys.argv   # for sandboxes with no internet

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
            .map(e => e.getAttribute('href') || e.getAttribute('src'))""")
        for r in refs:
            if not r or not r.startswith("/") or r.startswith("//"):
                continue
            u = r.split("#")[0]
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
    browser.close()

print(f"\n{passes} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
