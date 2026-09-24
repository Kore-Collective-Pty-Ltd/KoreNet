/*
 * KoreNet Tenant Portal — UX enhancement layer (client runtime).
 * Vanilla JS, no dependencies. Loaded from base.html with `defer`.
 *
 * Features wired here (all fail-safe — a backend outage degrades the
 * feature, never the page):
 *   - Theme toggle (light/dark/system) persisted in localStorage + cookie
 *   - Command palette + universal search  (⌘K / Ctrl-K, or "/")
 *   - Keyboard shortcut cheat sheet        ("?")
 *   - Notification center                  (bell, /api/portal/notifications)
 *   - Contextual help drawer               (/api/portal/help)
 *   - Favorites / bookmarks                (/api/portal/favorites)
 *   - Toast queue with aria-live
 *   - Global progress bar on navigation + fetch
 *   - Relative time rendering
 *   - Focus management for all overlays (trap + restore + ESC)
 */
(function () {
  "use strict";

  var API = "/api/portal";
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------------------------ utils */
  function h(tag, attrs, children) {
    var el = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (k === "class") el.className = attrs[k];
        else if (k === "text") el.textContent = attrs[k];
        else if (k === "html") el.innerHTML = attrs[k];
        else if (k.slice(0, 2) === "on" && typeof attrs[k] === "function")
          el.addEventListener(k.slice(2).toLowerCase(), attrs[k]);
        else if (attrs[k] != null) el.setAttribute(k, attrs[k]);
      });
    }
    (children || []).forEach(function (c) {
      if (c == null) return;
      el.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return el;
  }
  function esc(s) {
    var d = document.createElement("div");
    d.textContent = s == null ? "" : String(s);
    return d.innerHTML;
  }
  function highlight(text, q) {
    if (!q) return esc(text);
    var i = String(text).toLowerCase().indexOf(q.toLowerCase());
    if (i < 0) return esc(text);
    return esc(text.slice(0, i)) + "<mark>" + esc(text.slice(i, i + q.length)) +
      "</mark>" + esc(text.slice(i + q.length));
  }
  function debounce(fn, ms) {
    var t;
    return function () {
      var args = arguments, self = this;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(self, args); }, ms);
    };
  }
  function getCookie(name) {
    var m = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
    return m ? decodeURIComponent(m.pop()) : null;
  }
  function setCookie(name, value, days) {
    var d = new Date();
    d.setTime(d.getTime() + (days || 365) * 864e5);
    document.cookie = name + "=" + encodeURIComponent(value) +
      ";expires=" + d.toUTCString() + ";path=/;SameSite=Lax;Secure";
  }
  function apiFetch(path, opts) {
    return fetch(API + path, Object.assign({
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch", "Accept": "application/json" },
    }, opts || {})).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  /* --------------------------------------------------------------- progress */
  var progress = { el: null, timer: null, value: 0 };
  function progressStart() {
    if (!progress.el) return;
    progress.value = 8;
    progress.el.classList.add("active");
    progress.el.style.width = "8%";
    clearInterval(progress.timer);
    progress.timer = setInterval(function () {
      progress.value = Math.min(progress.value + Math.random() * 12, 90);
      progress.el.style.width = progress.value + "%";
    }, 240);
  }
  function progressDone() {
    if (!progress.el) return;
    clearInterval(progress.timer);
    progress.el.style.width = "100%";
    setTimeout(function () {
      progress.el.classList.remove("active");
      progress.el.style.width = "0";
    }, 260);
  }

  /* ------------------------------------------------------------------ toast */
  var toastRegion;
  function toast(message, opts) {
    opts = opts || {};
    if (!toastRegion) return;
    var kind = opts.kind || "info";
    var body = h("div", { class: "ux-toast-body" }, [
      h("div", { text: message }),
    ]);
    if (opts.action && typeof opts.onAction === "function") {
      body.appendChild(h("button", {
        class: "ux-toast-action", type: "button", text: opts.action,
        onclick: function () { opts.onAction(); remove(); },
      }));
    }
    var el = h("div", {
      class: "ux-toast " + kind, role: kind === "error" ? "alert" : "status",
    }, [
      body,
      h("button", {
        class: "ux-toast-x", type: "button", "aria-label": "Dismiss",
        text: "×", onclick: function () { remove(); },
      }),
    ]);
    toastRegion.appendChild(el);
    var timer = setTimeout(remove, opts.duration || (kind === "error" ? 8000 : 5000));
    function remove() {
      clearTimeout(timer);
      if (!el.parentNode) return;
      el.classList.add("leaving");
      setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, reduceMotion ? 0 : 220);
    }
    return remove;
  }
  window.KoreToast = toast; // exposed for pages/templates

  /* ------------------------------------------------------------ focus trap */
  var lastFocus = null;
  function trap(container) {
    lastFocus = document.activeElement;
    var sel = 'a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])';
    function onKey(e) {
      if (e.key !== "Tab") return;
      var items = Array.prototype.filter.call(container.querySelectorAll(sel),
        function (n) { return n.offsetParent !== null; });
      if (!items.length) return;
      var first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
    container.addEventListener("keydown", onKey);
    return function () { container.removeEventListener("keydown", onKey); };
  }
  function restoreFocus() { if (lastFocus && lastFocus.focus) try { lastFocus.focus(); } catch (e) {} }

  /* --------------------------------------------------------------- overlay */
  var overlay;
  var openLayer = null; // {close: fn}
  function showOverlay() { if (overlay) overlay.classList.add("open"); }
  function hideOverlayIfIdle() { if (overlay && !openLayer) overlay.classList.remove("open"); }

  /* ----------------------------------------------------- command palette */
  var palette = {};
  var staticCommands = [];
  function buildStaticCommands() {
    // Nav links become navigable commands.
    Array.prototype.forEach.call(document.querySelectorAll("header.top nav a[href]"), function (a) {
      var label = a.textContent.trim();
      if (label) staticCommands.push({ type: "Navigate", title: label, sub: a.getAttribute("href"), href: a.getAttribute("href"), icon: "→" });
    });
    staticCommands.push(
      { type: "Action", title: "Toggle dark / light theme", icon: "◐", run: cycleTheme },
      { type: "Action", title: "Open notifications", icon: "🔔", run: function () { openDrawer("notifications"); } },
      { type: "Action", title: "Open help", icon: "❓", run: function () { openDrawer("help"); } },
      { type: "Action", title: "Keyboard shortcuts", icon: "⌨", run: openCheatsheet },
      { type: "Action", title: "Print this page", icon: "🖨", run: function () { window.print(); } }
    );
  }

  function openPalette() {
    if (!palette.root) return;
    openLayer = { close: closePalette };
    showOverlay();
    palette.root.classList.add("open");
    palette.input.value = "";
    renderResults(staticCommands.slice(0, 8), "");
    palette.releaseTrap = trap(palette.root);
    setTimeout(function () { palette.input.focus(); }, 10);
  }
  function closePalette() {
    if (!palette.root) return;
    palette.root.classList.remove("open");
    openLayer = null;
    hideOverlayIfIdle();
    if (palette.releaseTrap) palette.releaseTrap();
    restoreFocus();
  }
  function renderResults(items, q) {
    palette.results.innerHTML = "";
    palette.activeIndex = -1;
    if (!items.length) {
      palette.results.appendChild(h("div", { class: "ux-palette-empty", text: q ? 'No matches for "' + q + '"' : "Type to search…" }));
      return;
    }
    var groups = {};
    items.forEach(function (it) { (groups[it.type] = groups[it.type] || []).push(it); });
    var flat = [];
    Object.keys(groups).forEach(function (g) {
      palette.results.appendChild(h("div", { class: "ux-result-group-label", text: g }));
      groups[g].forEach(function (it) {
        var row = h("div", {
          class: "ux-result", role: "option", tabindex: "-1",
          onclick: function () { runItem(it); },
        }, [
          h("span", { class: "ux-result-icon", text: it.icon || "•" }),
          h("div", { class: "ux-result-body" }, [
            h("div", { class: "ux-result-title", html: highlight(it.title, q) }),
            it.sub ? h("div", { class: "ux-result-sub", html: highlight(it.sub, q) }) : null,
          ]),
        ]);
        row._item = it;
        flat.push(row);
        palette.results.appendChild(row);
      });
    });
    palette.flat = flat;
  }
  function runItem(it) {
    closePalette();
    if (typeof it.run === "function") it.run();
    else if (it.href) { progressStart(); window.location.href = it.href; }
  }
  var doSearch = debounce(function (q) {
    var local = staticCommands.filter(function (c) {
      return c.title.toLowerCase().indexOf(q.toLowerCase()) >= 0;
    });
    if (!q) { renderResults(staticCommands.slice(0, 8), ""); return; }
    // Server-side record search (permission-scoped) merged with local commands.
    apiFetch("/search?q=" + encodeURIComponent(q)).then(function (data) {
      var records = (data.results || []).map(function (r) {
        return { type: r.group || "Records", title: r.title, sub: r.subtitle, href: r.href, icon: r.icon || "▪" };
      });
      renderResults(local.concat(records), q);
    }).catch(function () {
      renderResults(local, q); // degrade gracefully to local commands only
    });
  }, 160);

  function paletteKeydown(e) {
    if (!palette.flat) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      var dir = e.key === "ArrowDown" ? 1 : -1;
      palette.activeIndex = Math.max(0, Math.min(palette.flat.length - 1, palette.activeIndex + dir));
      palette.flat.forEach(function (r, i) {
        r.classList.toggle("active", i === palette.activeIndex);
        if (i === palette.activeIndex) r.scrollIntoView({ block: "nearest" });
      });
    } else if (e.key === "Enter") {
      e.preventDefault();
      var row = palette.flat[palette.activeIndex] || palette.flat[0];
      if (row && row._item) runItem(row._item);
    }
  }

  /* --------------------------------------------------------------- drawers */
  var drawer = { el: null, current: null };
  function openDrawer(kind) {
    if (!drawer.el) return;
    drawer.current = kind;
    openLayer = { close: closeDrawer };
    showOverlay();
    drawer.el.classList.add("open");
    drawer.releaseTrap = trap(drawer.el);
    if (kind === "notifications") loadNotifications();
    else if (kind === "help") loadHelp();
    setTimeout(function () { drawer.closeBtn.focus(); }, 10);
  }
  function closeDrawer() {
    if (!drawer.el) return;
    drawer.el.classList.remove("open");
    openLayer = null;
    hideOverlayIfIdle();
    if (drawer.releaseTrap) drawer.releaseTrap();
    restoreFocus();
  }

  /* ---------------------------------------------------------- notifications */
  var notif = { badge: null };
  function refreshNotifBadge() {
    apiFetch("/notifications?unread_only=1").then(function (data) {
      var n = (data.notifications || []).length;
      if (!notif.badge) return;
      notif.badge.textContent = n > 99 ? "99+" : String(n);
      notif.badge.classList.toggle("show", n > 0);
    }).catch(function () {});
  }
  function loadNotifications() {
    drawer.title.textContent = "Notifications";
    drawer.body.innerHTML = "";
    for (var i = 0; i < 3; i++) drawer.body.appendChild(h("div", { class: "ux-skeleton line" }));
    drawer.foot.innerHTML = "";
    apiFetch("/notifications").then(function (data) {
      drawer.body.innerHTML = "";
      var list = data.notifications || [];
      if (!list.length) {
        drawer.body.appendChild(emptyState("🔔", "You're all caught up", "No notifications right now."));
        return;
      }
      list.forEach(function (n) {
        drawer.body.appendChild(h("div", { class: "ux-notif " + (n.read ? "" : "unread") }, [
          h("div", { class: "ux-notif-dot" }),
          h("div", { class: "ux-notif-body" }, [
            h("div", { class: "ux-notif-title" }, [
              n.severity ? h("span", { class: "ux-sev " + n.severity, text: n.severity }) : null,
              document.createTextNode(" " + (n.title || "")),
            ]),
            h("div", { class: "ux-notif-text", text: n.body || "" }),
            h("time", { class: "ux-notif-time", "data-ux-time": n.timestamp || "", datetime: n.timestamp || "" }, [n.timestamp || ""]),
          ]),
        ]));
      });
      renderRelativeTimes(drawer.body);
      drawer.foot.appendChild(h("button", {
        type: "button", text: "Mark all read",
        onclick: function () {
          apiFetch("/notifications/read", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ all: true }) })
            .then(function () { loadNotifications(); refreshNotifBadge(); toast("All notifications marked read", { kind: "success" }); })
            .catch(function () { toast("Could not update notifications", { kind: "error" }); });
        },
      }));
    }).catch(function () {
      drawer.body.innerHTML = "";
      drawer.body.appendChild(emptyState("⚠", "Unable to load", "Notifications are temporarily unavailable."));
    });
  }

  /* ------------------------------------------------------------------ help */
  function loadHelp() {
    drawer.title.textContent = "Help";
    drawer.body.innerHTML = "";
    for (var i = 0; i < 2; i++) drawer.body.appendChild(h("div", { class: "ux-skeleton block" }));
    drawer.foot.innerHTML = "";
    var key = document.body.getAttribute("data-page-key") || window.location.pathname;
    apiFetch("/help?key=" + encodeURIComponent(key)).then(function (data) {
      drawer.body.innerHTML = "";
      var arts = data.articles || [];
      if (!arts.length) {
        drawer.body.appendChild(emptyState("❓", "No help yet", "There's no contextual help for this page."));
        return;
      }
      arts.forEach(function (a) {
        var art = h("div", { class: "ux-help-article" }, [h("h4", { text: a.title })]);
        // Server returns pre-sanitized safe HTML fragments.
        var frag = h("div"); frag.innerHTML = a.body_html || "";
        art.appendChild(frag);
        drawer.body.appendChild(art);
      });
    }).catch(function () {
      drawer.body.innerHTML = "";
      drawer.body.appendChild(emptyState("⚠", "Unable to load", "Help is temporarily unavailable."));
    });
  }

  /* ------------------------------------------------------------- favorites */
  function initFavorites() {
    // Any element with data-fav-id + data-fav-title becomes bookmarkable.
    apiFetch("/favorites").then(function (data) {
      var ids = {};
      (data.favorites || []).forEach(function (f) { ids[f.id] = true; });
      Array.prototype.forEach.call(document.querySelectorAll("[data-fav-id]"), function (host) {
        var id = host.getAttribute("data-fav-id");
        var title = host.getAttribute("data-fav-title") || id;
        var href = host.getAttribute("data-fav-href") || window.location.pathname;
        var star = h("button", {
          class: "ux-fav-star" + (ids[id] ? " active" : ""),
          type: "button", "aria-pressed": ids[id] ? "true" : "false",
          "aria-label": "Toggle favorite", title: "Favorite", text: ids[id] ? "★" : "☆",
        });
        star.addEventListener("click", function () {
          var active = star.classList.contains("active");
          var method = active ? "DELETE" : "POST";
          apiFetch("/favorites", {
            method: method, headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id: id, title: title, href: href }),
          }).then(function () {
            star.classList.toggle("active");
            var on = star.classList.contains("active");
            star.textContent = on ? "★" : "☆";
            star.setAttribute("aria-pressed", on ? "true" : "false");
            toast(on ? "Added to favorites" : "Removed from favorites", { kind: "success" });
          }).catch(function () { toast("Could not update favorites", { kind: "error" }); });
        });
        host.appendChild(star);
      });
    }).catch(function () {});
  }

  /* ---------------------------------------------------------- empty helper */
  function emptyState(icon, title, text) {
    return h("div", { class: "ux-empty" }, [
      h("div", { class: "ux-empty-icon", text: icon }),
      h("h3", { text: title }),
      h("p", { text: text }),
    ]);
  }

  /* --------------------------------------------------------------- theming */
  function applyTheme(mode) {
    var effective = mode;
    if (mode === "system") {
      effective = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    document.documentElement.setAttribute("data-theme", effective);
    document.documentElement.setAttribute("data-theme-pref", mode);
  }
  function cycleTheme() {
    var order = ["light", "dark", "system"];
    var cur = document.documentElement.getAttribute("data-theme-pref") || "system";
    var next = order[(order.indexOf(cur) + 1) % order.length];
    try { localStorage.setItem("kore-theme", next); } catch (e) {}
    setCookie("kore_theme", next);
    applyTheme(next);
    toast("Theme: " + next, { kind: "info", duration: 1600 });
  }

  /* -------------------------------------------------------- relative time */
  function renderRelativeTimes(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll("time[data-ux-time]"), function (t) {
      var raw = t.getAttribute("data-ux-time") || t.getAttribute("datetime");
      if (!raw) return;
      var d = new Date(raw);
      if (isNaN(d.getTime())) return;
      var diff = (Date.now() - d.getTime()) / 1000;
      var rel;
      if (diff < 60) rel = "just now";
      else if (diff < 3600) rel = Math.floor(diff / 60) + "m ago";
      else if (diff < 86400) rel = Math.floor(diff / 3600) + "h ago";
      else if (diff < 2592000) rel = Math.floor(diff / 86400) + "d ago";
      else rel = d.toLocaleDateString();
      t.textContent = rel;
      t.setAttribute("title", d.toLocaleString());
    });
  }

  /* --------------------------------------------------------- cheat sheet */
  var cheatsheet;
  function openCheatsheet() {
    if (!cheatsheet) return;
    openLayer = { close: closeCheatsheet };
    showOverlay();
    cheatsheet.classList.add("open");
    cheatReleaseTrap = trap(cheatsheet);
    var btn = cheatsheet.querySelector("button");
    if (btn) setTimeout(function () { btn.focus(); }, 10);
  }
  var cheatReleaseTrap;
  function closeCheatsheet() {
    if (!cheatsheet) return;
    cheatsheet.classList.remove("open");
    openLayer = null;
    hideOverlayIfIdle();
    if (cheatReleaseTrap) cheatReleaseTrap();
    restoreFocus();
  }

  /* ---------------------------------------------------------- global keys */
  function isTyping(e) {
    var t = e.target;
    return t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable);
  }
  document.addEventListener("keydown", function (e) {
    if ((e.metaKey || e.ctrlKey) && (e.key === "k" || e.key === "K")) { e.preventDefault(); openPalette(); return; }
    if (e.key === "Escape" && openLayer) { e.preventDefault(); openLayer.close(); return; }
    if (isTyping(e)) return;
    if (e.key === "/") { e.preventDefault(); openPalette(); }
    else if (e.key === "?") { e.preventDefault(); openCheatsheet(); }
    else if (e.key === "g") { window.__uxG = true; setTimeout(function () { window.__uxG = false; }, 800); }
    else if (window.__uxG && (e.key === "h")) { window.location.href = "/"; }
    else if (window.__uxG && (e.key === "d")) { window.location.href = "/dashboard"; }
    else if (window.__uxG && (e.key === "s")) { window.location.href = "/settlements"; }
  });

  /* ------------------------------------------------------- nav progress */
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    var href = a.getAttribute("href");
    if (!href || href[0] === "#" || a.target === "_blank" || href.indexOf("javascript:") === 0) return;
    if (a.hostname && a.hostname !== window.location.hostname) return;
    progressStart();
  });
  window.addEventListener("pageshow", progressDone);
  window.addEventListener("beforeunload", function () {});

  /* --------------------------------------------------------------- build UI */
  function buildChrome() {
    // Overlay + toast region + progress bar.
    overlay = h("div", { class: "ux-overlay", "aria-hidden": "true", onclick: function () { if (openLayer) openLayer.close(); } });
    toastRegion = h("div", { class: "ux-toast-region", role: "region", "aria-live": "polite", "aria-label": "Notifications" });
    progress.el = h("div", { class: "ux-progress", role: "progressbar", "aria-hidden": "true" });

    // Command palette.
    palette.input = h("input", {
      type: "text", placeholder: "Search deals, settlements, actions…  (type to search)",
      "aria-label": "Command palette search", autocomplete: "off", spellcheck: "false",
    });
    palette.input.addEventListener("input", function () { doSearch(palette.input.value.trim()); });
    palette.input.addEventListener("keydown", paletteKeydown);
    palette.results = h("div", { class: "ux-results", role: "listbox", "aria-label": "Results" });
    palette.root = h("div", { class: "ux-palette", role: "dialog", "aria-modal": "true", "aria-label": "Command palette" }, [
      palette.input, palette.results,
      h("div", { class: "ux-palette-foot" }, [
        h("span", { html: "<span class='ux-kbd-key'>↑</span> <span class='ux-kbd-key'>↓</span> navigate" }),
        h("span", { html: "<span class='ux-kbd-key'>↵</span> open" }),
        h("span", { html: "<span class='ux-kbd-key'>esc</span> close" }),
      ]),
    ]);

    // Drawer (notifications / help).
    drawer.title = h("h3", { text: "Notifications" });
    drawer.closeBtn = h("button", { class: "ux-drawer-close", type: "button", "aria-label": "Close", text: "×", onclick: closeDrawer });
    drawer.body = h("div", { class: "ux-drawer-body" });
    drawer.foot = h("div", { class: "ux-drawer-foot" });
    drawer.el = h("div", { class: "ux-drawer", role: "dialog", "aria-modal": "true", "aria-label": "Panel" }, [
      h("div", { class: "ux-drawer-head" }, [drawer.title, drawer.closeBtn]),
      drawer.body, drawer.foot,
    ]);

    // Cheat sheet.
    cheatsheet = h("div", { class: "ux-cheatsheet", role: "dialog", "aria-modal": "true", "aria-label": "Keyboard shortcuts" }, [
      h("h3", { text: "Keyboard shortcuts" }),
      h("dl", {}, [
        h("dt", { html: "<span class='ux-kbd-key'>⌘</span>/<span class='ux-kbd-key'>Ctrl</span> <span class='ux-kbd-key'>K</span>" }), h("dd", { text: "Open command palette" }),
        h("dt", { html: "<span class='ux-kbd-key'>/</span>" }), h("dd", { text: "Search" }),
        h("dt", { html: "<span class='ux-kbd-key'>?</span>" }), h("dd", { text: "This cheat sheet" }),
        h("dt", { html: "<span class='ux-kbd-key'>g</span> <span class='ux-kbd-key'>h</span>" }), h("dd", { text: "Go home" }),
        h("dt", { html: "<span class='ux-kbd-key'>g</span> <span class='ux-kbd-key'>d</span>" }), h("dd", { text: "Go to dashboard" }),
        h("dt", { html: "<span class='ux-kbd-key'>g</span> <span class='ux-kbd-key'>s</span>" }), h("dd", { text: "Go to settlements" }),
        h("dt", { html: "<span class='ux-kbd-key'>esc</span>" }), h("dd", { text: "Close any overlay" }),
      ]),
      h("div", { style: "text-align:right;margin-top:16px" }, [
        h("button", { type: "button", text: "Close", onclick: closeCheatsheet }),
      ]),
    ]);

    var root = h("div");
    [overlay, palette.root, drawer.el, cheatsheet, toastRegion, progress.el].forEach(function (n) { root.appendChild(n); });
    document.body.appendChild(root);

    // Skip link + main landmark id.
    var main = document.querySelector("main");
    if (main && !main.id) main.id = "ux-main";
    var skip = h("a", { class: "ux-skip-link", href: "#" + (main ? main.id : "ux-main"), text: "Skip to main content" });
    document.body.insertBefore(skip, document.body.firstChild);
  }

  function buildToolbar() {
    var nav = document.querySelector("header.top nav");
    if (!nav) return;
    var searchBtn = h("button", {
      class: "ux-search-trigger", type: "button", "aria-label": "Open search",
      onclick: openPalette,
    }, [
      h("span", { text: "🔍" }),
      h("span", { class: "ux-search-label", text: "Search" }),
      h("span", { class: "ux-kbd", text: (navigator.platform.indexOf("Mac") >= 0 ? "⌘K" : "Ctrl K") }),
    ]);
    notif.badge = h("span", { class: "ux-badge", text: "0" });
    var bellBtn = h("button", { class: "ux-icon-btn", type: "button", title: "Notifications", "aria-label": "Notifications", onclick: function () { openDrawer("notifications"); } }, [document.createTextNode("🔔"), notif.badge]);
    var helpBtn = h("button", { class: "ux-icon-btn", type: "button", title: "Help", "aria-label": "Help", onclick: function () { openDrawer("help"); } }, [document.createTextNode("❓")]);
    var themeBtn = h("button", { class: "ux-icon-btn", type: "button", title: "Toggle theme", "aria-label": "Toggle theme", onclick: cycleTheme }, [document.createTextNode("◐")]);
    var toolbar = h("div", { class: "ux-toolbar" }, [searchBtn, bellBtn, helpBtn, themeBtn]);
    nav.insertBefore(toolbar, nav.firstChild);
  }

  /* --------------------------------------------------------------- bootstrap */
  function init() {
    buildChrome();
    buildToolbar();
    buildStaticCommands();
    renderRelativeTimes(document);
    initFavorites();
    refreshNotifBadge();
    setInterval(refreshNotifBadge, 60000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
