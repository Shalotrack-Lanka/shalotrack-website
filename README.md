# ShaloTrack website

Static marketing site for **shalotrack.com**, deployed on Cloudflare (Workers static assets).
No build step, no framework: what is in this folder is what is served.

## Pages

| URL | File |
|---|---|
| `/` | `index.html` — home (live headline, pinned phone story, reveals) |
| `/features` | `features.html` |
| `/solutions` | `solutions.html` (anchors `#personal`, `#fleet`, `#business`) |
| `/pricing` | `pricing.html` |
| `/security` | `security.html` |
| `/partners` | `partners.html` (dealer / distributor application) |
| `/about` | `about.html` |
| `/contact` | `contact.html` (installation booking) |
| `/privacy`, `/terms`, `/warranty-and-support` | draft legal frameworks (`noindex`) |
| anything else | `404.html` |

Clean URLs work because `wrangler.jsonc` uses `html_handling: auto-trailing-slash`.

## Structure

    CSS/site.css     the only stylesheet (design tokens, components, motion, responsive)
    JS/site.js       the only script (menu, phone story, live headline, WhatsApp forms)
    IMG/             logos and icons
    _headers         security headers (CSP, HSTS, frame-ancestors) and caching
    .assetsignore    files that must never be published (tests, *.md, config)
    tests/           browser checks (not deployed)

The header and footer are repeated in every HTML file. **If you change one, change all
eleven pages.** Bump `?v=` on the CSS/JS links whenever those files change (they are
cached for a year).

## Design rules

- Palette = the Android app: navy `#021F4A`, deep navy `#011634`, orange `#FA6908`,
  canvas `#F6F7F9`. Orange is for the primary action and the route line only.
- Status colours are data: moving green, idling blue, parked navy, offline amber, alert red.
- Type: Archivo (display, condensed), Inter (text), JetBrains Mono (labels).
- Motion uses one easing curve, `cubic-bezier(.16,1,.3,1)`. Scroll-driven effects
  (phone tilt-up, fan, flip, text light-up, the four pinned home reveals, and the inner-page
  reveals on Features, Solutions, Pricing, Security, Partners and About) run only where the browser
  supports `animation-timeline` and are switched off for `prefers-reduced-motion`.
  Everywhere else the page is complete, just static: each reveal shows its last frame.
- The pinned reveals sit below the sticky header (`--hdr`, 113px desktop / 107px phones) and
  scale to the screen height. `tests/site_test.py` checks every reveal fits at six screen
  sizes; rerun it after changing the header height or a reveal.

## No inline styles (security policy)

The site's Content-Security-Policy (`_headers`) only allows styles from `CSS/site.css`:
`style="..."` attributes and `<style>` blocks are blocked by the browser. Style everything
with classes in `site.css`.

- The `u-xxxxxx` classes at the end of `site.css` (between the "Generated at build time"
  markers) are produced from the page markup on each build. Don't edit that block by hand.
- `tests/serve.py` sends the same policy, and `tests/site_test.py` fails on any inline style
  or policy violation, so run the tests before deploying.

## Contact addresses

The site only publishes role addresses (Google Groups in Google Workspace), never a person's inbox:

| Address | Used for | On the site |
|---|---|---|
| support@shalotrack.com | Customer help | Footer, Contact, terms, warranty, Google business data |
| sales@shalotrack.com | Fleet and partner enquiries | Contact, Google business data |
| security@shalotrack.com | Vulnerability reports | Security page, `/.well-known/security.txt` |
| privacy@shalotrack.com | Privacy and account-deletion requests | Privacy policy |

`/.well-known/security.txt` (RFC 9116) must be renewed before its `Expires` date, at least once a
year. The tests start failing 30 days before it expires, as a reminder.

## Formatting

HTML is formatted with VS Code's built-in HTML formatter using the settings in
`.vscode/settings.json` (2-space indent, 120-character lines). Format before committing
so diffs only show real changes.

## Forms

The contact and partner forms do not send anything to a server. On submit, `site.js`
validates the fields, strips control and markup characters, and opens WhatsApp
(`wa.me/94716553852`) with the message pre-filled.

## Prices

Plan prices are written into `index.html` and `pricing.html` (1 year LKR 2,999,
2 years LKR 5,499, 3 years LKR 7,999). They are planned to come from the API's
renewal packages later; keep the current numbers as the fallback when that happens.

## Checks before deploying

    pip install playwright && playwright install chromium
    python tests/serve.py &          # local server with clean URLs on :5500
    python tests/site_test.py

Exits `1` on any failure.
