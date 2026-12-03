# ShaloTrack website

Static marketing site for **shalotrack.com**, deployed on Cloudflare (Workers static assets).
No build step, no framework: what is in this folder is what is served. One small Worker
(`worker/index.js`) runs only for `/api/*`, to serve live prices.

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
| `/contact` | `contact.html` (installation booking, "what happens next" reveal) |
| `/privacy` | `privacy.html` — privacy policy (the app and Fleet link here) |
| `/terms` | `terms.html` — terms of service |
| `/delete-account` | `delete-account.html` — account deletion (the URL Google Play asks for) |
| `/warranty-and-support` | `warranty-and-support.html` — `noindex` until the warranty wording is confirmed |
| `/api/prices` | `worker/index.js` — live price list (see Prices) |
| anything else | `404.html` |

Clean URLs work because `wrangler.jsonc` uses `html_handling: auto-trailing-slash`.

## Structure

    CSS/site.css     the only stylesheet (design tokens, components, motion, responsive)
    JS/site.js       the only script (menu, phone story, live headline, WhatsApp forms)
    IMG/             logos and icons
    _headers         security headers (CSP, HSTS, frame-ancestors) and caching
    .assetsignore    files that must never be published (tests, *.md, config)
    worker/index.js  Worker for /api/* only (not published as a file)
    tests/           browser checks and Worker checks (not deployed)

The header and footer are repeated in every HTML file. **If you change one, change all
thirteen pages.** Bump `?v=` on the CSS/JS links whenever those files change (they are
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

Plan prices are written into `index.html`, `pricing.html` and `solutions.html` (1 year LKR 2,999,
2 years LKR 5,499, 3 years LKR 7,999). These are the fallback.

On load, `site.js` asks `/api/prices` (same origin, so the CSP stays `connect-src 'self'`) and,
if it answers, writes the current prices into every `[data-plan]` element and recalculates the
"a year" and "save" notes. `/api/prices` is `worker/index.js`:

- it reads the API's public price list (`GET https://api.shalotrack.com/api/public/prices`), which
  is the admin portal's renewal price master: offered plans only, no margins;
- it keeps a copy at the Cloudflare edge for 10 minutes, so visitors never reach the API, plus a
  last-good copy for 7 days that is used if the API is down;
- it checks every value and passes on only plan, months, price and warranty months;
- with nothing to give it answers `204`, and the pages keep their built-in prices.

A price changed in the admin portal shows on the site within about 15 minutes. Keep the
built-in numbers in the HTML up to date anyway: they are what search engines and the page
titles show.

## Legal pages

`privacy.html`, `terms.html`, `delete-account.html` and `warranty-and-support.html` describe what
the app, API, Fleet portal and admin portal actually do (checked against the code on 3 Dec 2026).
They must stay true:

- **When a feature changes how data is collected, shared or kept, update the privacy policy and
  its "Last updated" date in the same release.** That includes new outside services (add them to
  the providers table) and new permissions in the Android app.
- Retention promises depend on production switches in the API (`GpsArchive:PurgeDryRun`,
  `RawPacketRetention:DryRun`, `SubscriptionReminders:DryRun`). The pages only claim a time limit
  once its switch is confirmed on in production.
- Google Play's Data safety form must match the privacy policy. The privacy policy URL is
  `https://shalotrack.com/privacy` and the account-deletion URL is `https://shalotrack.com/delete-account`.
- The in-app paths named on `delete-account.html` (More → Account → Delete account) must match
  the app's menu.

## Checks before deploying

    pip install playwright && playwright install chromium
    python tests/serve.py &          # local server with clean URLs on :5500
    python tests/site_test.py
    node tests/worker_test.mjs       # the /api/prices Worker, with the API and cache faked

Each exits `1` on any failure. `tests/serve.py` answers `/api/prices` with the built-in prices,
like the Worker would.
