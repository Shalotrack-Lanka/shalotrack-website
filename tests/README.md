# Site checks

    pip install playwright && playwright install chromium
    python tests/serve.py &                 # clean URLs on :5500, unknown paths -> 404.html
    python tests/site_test.py               # add --offline-fonts if the machine has no internet

Checks, on every page at 320 / 390 / 768 / 1024 / 1280 / 1440 px:
HTTP 200, no horizontal scroll, no console errors, one h1, title and meta description,
alt on every image. Plus: every internal link and asset resolves, unknown URLs return 404,
the home phone story follows the chapter in view, the contact form rejects bad input and
opens WhatsApp with markup stripped, and the mobile menu opens and closes with Escape.

Exits 1 on any failure, so it can gate a deploy.
