/* AzDirectory - shared helpers */
(function () {
  "use strict";

  var base = (window.AZDIR && window.AZDIR.base) || document.body.getAttribute("data-base") || "";
  var catalogPromise = null;

  function assetUrl(path) {
    return base + path;
  }

  function loadJSON(path) {
    return fetch(assetUrl(path), { cache: "no-cache" }).then(function (response) {
      if (!response.ok) throw new Error(path + " -> HTTP " + response.status);
      return response.json();
    });
  }

  function loadCatalog() {
    if (!catalogPromise) {
      catalogPromise = loadJSON("data/catalog.json").catch(function (error) {
        catalogPromise = null;
        throw error;
      });
    }
    return catalogPromise;
  }

  function loadStats() {
    return loadJSON("data/stats.json");
  }

  /* HTML entities are built from char codes so this file stays readable. */
  var ENT_AMP = String.fromCharCode(38, 38);      /* &#38; */
  var ENT_LT = String.fromCharCode(38, 60);       /* &#60; */
  var ENT_GT = String.fromCharCode(38, 62);       /* &#62; */
  var ENT_QUOT = String.fromCharCode(38, 34);     /* &#34; */
  var ENT_APOS = String.fromCharCode(38, 39);     /* ' */
  var ENT_MAP = { "&": ENT_AMP, "<": ENT_LT, ">": ENT_GT, "\"": ENT_QUOT, "'": ENT_APOS };

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value).replace(/[&<>"']/g, function (character) {
      return ENT_MAP[character];
    });
  }

  function formatNumber(value) {
    return Number(value || 0).toLocaleString("en-US");
  }

  function formatBytes(bytes) {
    var size = Number(bytes || 0);
    var units = ["B", "KB", "MB", "GB", "TB"];
    var index = 0;
    while (size >= 1024 && index < units.length - 1) { size /= 1024; index += 1; }
    return (index === 0 ? size : size.toFixed(1)) + " " + units[index];
  }

  function platformLabel(platform) {
    if (window.AzI18n) {
      var translated = window.AzI18n.t("platform_" + platform);
      if (translated !== "platform_" + platform) return translated;
    }
    return platform;
  }

  function formatLabel(format) {
    var special = {
      appimage: "AppImage", msi: "MSI", msix: "MSIX", appx: "APPX", exe: "EXE", deb: "DEB",
      rpm: "RPM", snap: "Snap", flatpak: "Flatpak", dmg: "DMG", pkg: "PKG", apk: "APK",
      ipa: "IPA", jar: "JAR", wasm: "WASM", tar: "TAR", "tar.gz": "tar.gz", "tar.xz": "tar.xz",
      "tar.bz2": "tar.bz2", "tar.zst": "tar.zst", zip: "ZIP", "7z": "7z", rar: "RAR",
      tgz: "tgz", txz: "txz", sh: "Shell", bat: "BAT", cmd: "CMD", ps1: "PowerShell"
    };
    return special[format] || String(format || "").toUpperCase();
  }

  function badges(platforms, limit) {
    return (platforms || []).slice(0, limit || platforms.length).map(function (platform) {
      return '<span class="badge badge-' + escapeHtml(platform) + '">' + escapeHtml(platformLabel(platform)) + "</span>";
    }).join("");
  }

  function formatBadges(formats, limit) {
    return (formats || []).slice(0, limit || formats.length).map(function (format) {
      return '<span class="badge badge-format">' + escapeHtml(formatLabel(format)) + "</span>";
    }).join("");
  }

  /* Project mark: a monogram derived from the project name.  We deliberately
   do not use the GitHub owner avatar, because that is the maintainer's
   identity, not the project's. */
  function monogram(name) {
    var match = /[A-Za-z0-9]/.exec(String(name || ""));
    var letter = match ? match[0].toUpperCase() : "?";
    return '<svg class="app-mono" viewBox="0 0 24 24" width="42" height="42" aria-hidden="true" focusable="false">' +
      '<rect x="1" y="1" width="22" height="22" rx="6" fill="var(--color-canvas-inset)" stroke="currentColor" stroke-width="1.2"/>' +
      '<text x="12" y="16.4" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" ' +
      'font-size="12" font-weight="700" fill="currentColor">' + escapeHtml(letter) + "</text></svg>";
  }

  function appCard(app) {
    var description = app.description || "";
    var tags = (app.tags || []).slice(0, 4).map(function (tag) {
      return "<span>" + escapeHtml(tag) + "</span>";
    }).join("");
    return "" +
      '<a class="app-card" href="' + base + "app/" + encodeURIComponent(app.slug) + '/">' +
        monogram(app.name) +
        '<div class="app-body">' +
          "<h3>" + escapeHtml(app.name) + "</h3>" +
          '<p class="app-owner">' + escapeHtml(app.id) + "</p>" +
          '<p class="app-desc">' + escapeHtml(description) + "</p>" +
          '<div class="badges">' + badges(app.platforms, 4) + "</div>" +
          '<div class="app-meta"><span><svg class="meta-icon" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 1.6l1.9 3.9 4.3.6-3.1 3 .7 4.3L8 11.4l-3.8 2 .7-4.3-3.1-3 4.3-.6z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>' + formatNumber(app.stars) + "</span>" +
            "<span>" + escapeHtml(app.language || "-") + "</span>" +
            (app.license ? "<span>" + escapeHtml(app.license) + "</span>" : "") +
            (tags ? "<span>" + tags + "</span>" : "") +
          "</div>" +
        "</div>" +
      "</a>";
  }

  function renderGrid(container, apps, limit) {
    if (!apps.length) {
      container.innerHTML = '<p class="empty">' + escapeHtml(window.AzI18n ? window.AzI18n.t("no_results") : "No results") + "</p>";
      return;
    }
    var slice = limit ? apps.slice(0, limit) : apps;
    container.innerHTML = slice.map(appCard).join("");
  }

  function debounce(fn, delay) {
    var timer = null;
    return function () {
      var args = arguments, self = this;
      clearTimeout(timer);
      timer = setTimeout(function () { fn.apply(self, args); }, delay || 180);
    };
  }

  function setupTheme() {
    var stored = null;
    try { stored = localStorage.getItem("azdir-theme"); } catch (err) { /* ignore */ }
    var prefersLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;
    var theme = stored || (prefersLight ? "light" : "dark");
    document.documentElement.setAttribute("data-theme", theme);

    var button = document.querySelector("[data-theme-toggle]");
    if (button) {
      button.addEventListener("click", function () {
        var next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
        document.documentElement.setAttribute("data-theme", next);
        try { localStorage.setItem("azdir-theme", next); } catch (err) { /* ignore */ }
      });
    }
  }

  function setupNav() {
    var toggle = document.querySelector(".nav-toggle");
    var nav = document.getElementById("site-nav");
    if (toggle && nav) {
      toggle.addEventListener("click", function () {
        var open = nav.classList.toggle("open");
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }
    var current = window.location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll(".site-nav > a").forEach(function (link) {
      var href = link.getAttribute("href") || "";
      if (href.indexOf(current) !== -1 && current !== "index.html") link.classList.add("active");
    });
  }

  function setupSearchShortcut() {
    document.addEventListener("keydown", function (event) {
      if (event.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
        var input = document.querySelector("[data-search-input], #search, #quick-search");
        if (input) { event.preventDefault(); input.focus(); input.select(); }
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    setupTheme();
    setupNav();
    setupSearchShortcut();
    var search = document.querySelector("[data-search-input]");
    if (search) {
      search.addEventListener("keydown", function (event) {
        if (event.key === "Enter") {
          event.preventDefault();
          var query = search.value.trim();
          window.location.href = base + "browse.html" + (query ? "?q=" + encodeURIComponent(query) : "");
        }
      });
    }
  });

  window.Az = {
    base: base,
    loadJSON: loadJSON,
    loadCatalog: loadCatalog,
    loadStats: loadStats,
    escapeHtml: escapeHtml,
    formatNumber: formatNumber,
    formatBytes: formatBytes,
    formatLabel: formatLabel,
    platformLabel: platformLabel,
    badges: badges,
    formatBadges: formatBadges,
    appCard: appCard,
    renderGrid: renderGrid,
    debounce: debounce
  };
})();
