/* ShaloTrack — site script. No dependencies. Everything here is progressive:
   with JavaScript off, every page still shows all of its content. */
(function () {
  "use strict";

  /* ── Clean URLs on the live site ───────────────────────────────
     Files link to each other as "about.html" so they also work opened from a
     folder. On http(s) we show "/about" instead, which Cloudflare serves
     directly (no redirect hop). */
  if (/^https?:$/.test(location.protocol)) {
    Array.prototype.forEach.call(document.querySelectorAll('a[href$=".html"], a[href*=".html#"]'), function (a) {
      var href = a.getAttribute("href");
      if (/^[a-z0-9-]+\.html(#.*)?$/i.test(href)) {
        a.setAttribute("href", "/" + href.replace(/^index\.html/, "").replace(/\.html/, ""));
      }
    });
  }

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ── Mobile menu ─────────────────────────────────────────────── */
  var burger = document.querySelector(".burger");
  var menu = document.getElementById("mmenu");
  function setMenu(open) {
    if (!burger || !menu) return;
    burger.setAttribute("aria-expanded", String(open));
    burger.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    menu.classList.toggle("open", open);
    document.body.classList.toggle("menu-open", open);
  }
  if (burger && menu) {
    burger.addEventListener("click", function () { setMenu(burger.getAttribute("aria-expanded") !== "true"); });
    menu.addEventListener("click", function (e) { if (e.target.closest("a")) setMenu(false); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") setMenu(false); });
    window.addEventListener("resize", function () { if (window.innerWidth > 1023) setMenu(false); });
  }

  /* ── Home: the phone story (screen follows the chapter in view) ── */
  var storyPhone = document.querySelector(".story-phone");
  var steps = Array.prototype.slice.call(document.querySelectorAll(".step"));
  if (storyPhone && steps.length && "IntersectionObserver" in window) {
    var setStep = function (i) {
      storyPhone.setAttribute("data-step", String(i));
      steps.forEach(function (s, k) { s.classList.toggle("is-on", k === i); });
    };
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) setStep(steps.indexOf(en.target));
      });
    }, {
      /* Desktop: the chapter crossing the middle of the screen. Phones: the phone is
         pinned at the top, so watch the readable band below it instead. */
      rootMargin: window.matchMedia("(max-width: 900px)").matches ? "-62% 0px -24% 0px" : "-45% 0px -45% 0px"
    });
    steps.forEach(function (s) { io.observe(s); });
  }

  /* ── Home: live telemetry headline ────────────────────────────── */
  var tele = document.querySelector("[data-telemetry]");
  if (tele && !reduceMotion) {
    var snaps = [
      ["Kandy Road,", "42 km/h,", "12 s ago.", "#16A34A", "13:42:08"],
      ["Kiribathgoda,", "idling,", "3 min.", "#2563EB", "13:45:31"],
      ["Kelaniya,", "38 km/h,", "just now.", "#16A34A", "13:49:02"],
      ["Colombo 07,", "parked,", "since 14:02.", "#021F4A", "14:02:47"]
    ];
    var lines = tele.querySelectorAll("span");
    var clock = document.querySelector("[data-telemetry-time]");
    var i = 0;
    var timer = setInterval(function () {
      if (document.hidden) return;
      i = (i + 1) % snaps.length;
      var s = snaps[i];
      for (var k = 0; k < 3; k++) {
        lines[k].classList.remove("swap");
        void lines[k].offsetWidth; /* restart the animation */
        lines[k].textContent = s[k];
        lines[k].classList.add("swap");
      }
      lines[1].style.color = s[3];
      if (clock) clock.textContent = s[4];
    }, 3800);
    window.addEventListener("pagehide", function () { clearInterval(timer); });
  }

  /* ── Forms → WhatsApp (no server, nothing stored by us) ───────── */
  var WA_NUMBER = "94716553852";
  function clean(v, max) {
    return String(v || "")
      .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F​-‏‪-‮⁦-⁩]/g, "")
      .replace(/[<>]/g, "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, max || 200);
  }
  function validPhone(v) {
    var d = v.replace(/[\s\-()]/g, "");
    return /^(?:\+?94|0)\d{9}$/.test(d);
  }
  Array.prototype.forEach.call(document.querySelectorAll("form[data-wa]"), function (form) {
    var msg = form.querySelector(".form-msg");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var ok = true, first = null, out = [form.getAttribute("data-wa")];
      Array.prototype.forEach.call(form.querySelectorAll("input, select, textarea"), function (el) {
        var max = parseInt(el.getAttribute("maxlength"), 10) || 200;
        var v = clean(el.value, max);
        var bad = (el.required && !v) || (el.type === "tel" && v && !validPhone(v)) ||
                  (el.type === "email" && v && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v));
        el.setAttribute("aria-invalid", bad ? "true" : "false");
        if (bad) { ok = false; if (!first) first = el; }
        if (v) out.push(el.getAttribute("data-label") + ": " + v);
      });
      if (!ok) {
        if (msg) { msg.className = "form-msg"; msg.textContent = "Please check the highlighted fields. Phone numbers look like 077 123 4567."; }
        first.focus();
        return;
      }
      if (msg) { msg.className = "form-msg ok"; msg.textContent = "Opening WhatsApp…"; }
      window.location.href = "https://wa.me/" + WA_NUMBER + "?text=" + encodeURIComponent(out.join("\n"));
    });
  });

  /* ── Scroll-linked numbers: Solutions 1 → 40, Pricing 0 → 8, About 5 → 6 ──
     Safari does not update CSS counters driven by animated custom properties, so the
     numbers are written here. The HTML already holds the final value: without
     scroll-driven animation support, or with reduced motion, nothing changes. */
  var canAnimate = window.CSS && CSS.supports && CSS.supports("animation-timeline: view()") &&
    !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
  if (canAnimate) {
    // [scroll progress %, value] pairs; must match the pinned scene's CSS timing
    var counters = [
      { num: ".s1-num", wrap: ".s1-wrap", stops: [[0, 1], [10, 1], [40, 12], [50, 12], [85, 40], [100, 40]] },
      { num: ".p1-num", wrap: ".p1-wrap", stops: [[0, 0], [8, 0], [88, 8], [100, 8]] },
      { num: ".a3-num", wrap: ".a3-wrap", stops: [[0, 5], [64, 5], [72, 6], [100, 6]] }
    ].map(function (c) {
      return { num: document.querySelector(c.num), wrap: document.querySelector(c.wrap), stops: c.stops, last: null };
    }).filter(function (c) { return c.num && c.wrap; });
    var valueAt = function (stops, p) {
      for (var i = 1; i < stops.length; i++) {
        if (p <= stops[i][0]) {
          var a = stops[i - 1], b = stops[i], t = b[0] === a[0] ? 1 : (p - a[0]) / (b[0] - a[0]);
          return Math.round(a[1] + (b[1] - a[1]) * t);
        }
      }
      return stops[stops.length - 1][1];
    };
    var queued = false;
    var updateCounters = function () {
      queued = false;
      counters.forEach(function (c) {
        var r = c.wrap.getBoundingClientRect(), range = r.height - window.innerHeight;
        var p = range > 0 ? Math.min(100, Math.max(0, -r.top / range * 100)) : 100;
        var v = valueAt(c.stops, p);
        if (v !== c.last) { c.num.textContent = String(v); c.last = v; }
      });
    };
    if (counters.length) {
      var queue = function () { if (!queued) { queued = true; requestAnimationFrame(updateCounters); } };
      window.addEventListener("scroll", queue, { passive: true });
      window.addEventListener("resize", queue);
      updateCounters();
    }
  }

  /* ── Live prices ──────────────────────────────────────────────────
     The HTML holds the current price list, so the page is right without this. When the admin
     portal changes a price, /api/prices (this site's own Worker, edge-cached) returns the new one
     and it is written in here. Any failure leaves the built-in prices untouched. */
  // Switched off until the owner confirms the admin portal's price list (3 Dec 2026). To turn on:
  // set to true, bump ?v= on every page, and update the built-in prices in the HTML to match.
  var LIVE_PRICES = false;
  var priceEls = document.querySelectorAll("[data-plan]");
  if (LIVE_PRICES && priceEls.length && window.fetch && location.protocol !== "file:") {
    var YEARS = { OneYear: 1, TwoYears: 2, ThreeYears: 3 };
    var lkr = function (n) { return "LKR " + Math.round(n).toLocaleString("en-US"); };
    var ok = function (n) { return typeof n === "number" && isFinite(n) && n > 0 && n < 1000000; };
    fetch("/api/prices", { credentials: "omit", headers: { Accept: "application/json" } })
      .then(function (r) { return r.status === 200 ? r.json() : null; })
      .then(function (data) {
        var plans = data && data.plans;
        if (!plans || typeof plans !== "object") return;
        Array.prototype.forEach.call(priceEls, function (el) {
          var p = plans[el.getAttribute("data-plan")];
          if (p && ok(p.priceLkr)) el.textContent = lkr(p.priceLkr);
        });
        var one = plans.OneYear && ok(plans.OneYear.priceLkr) ? plans.OneYear.priceLkr : null;
        Array.prototype.forEach.call(document.querySelectorAll("[data-plan-note]"), function (el) {
          var code = el.getAttribute("data-plan-note"), p = plans[code], years = YEARS[code];
          if (!p || !ok(p.priceLkr) || !years) return;
          var text = "≈ " + lkr(p.priceLkr / years) + " a year";
          var save = one ? one * years - p.priceLkr : 0;
          if (el.hasAttribute("data-save") && save > 0) text += " · save " + lkr(save);
          el.textContent = text;
        });
      })
      .catch(function () { /* keep the built-in prices */ });
  }

  /* ── Legal pages: highlight the section being read in "On this page" ── */
  var tocLinks = document.querySelectorAll(".doc-toc a[href^='#']");
  if (tocLinks.length && "IntersectionObserver" in window) {
    var byId = {};
    Array.prototype.forEach.call(tocLinks, function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var current = null;
    var mark = function (id) {
      if (current === id || !byId[id]) return;
      if (current && byId[current]) byId[current].classList.remove("on");
      byId[id].classList.add("on");
      current = id;
    };
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) mark(e.target.id); });
    }, { rootMargin: "-20% 0px -70% 0px" });
    Array.prototype.forEach.call(document.querySelectorAll(".doc-sec[id]"), function (s) { spy.observe(s); });
  }

  /* ── Footer year ──────────────────────────────────────────────── */
  Array.prototype.forEach.call(document.querySelectorAll("[data-year]"), function (el) {
    el.textContent = String(new Date().getFullYear());
  });
})();
