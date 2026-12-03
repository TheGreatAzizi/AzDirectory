/* AzDirectory - shared helpers */
(function () {
  "use strict";

  var base = (window.AZDIR && window.AZDIR.base) || document.body.getAttribute("data-base") || "";
  var catalogPromise = null;
  var releasesPromise = null;
  var listPromises = {};

  function assetUrl(path) {
    return base + path;
  }

  function loadJSON(path) {
    return fetch(assetUrl(path), { cache: "no-cache" }).then(function (response) {
      if (!response.ok) throw new Error(path + " -> HTTP " + response.status);
      return response.json();
    });
  }

  /* The slim catalogue carries everything the UI renders - a filter, a sort,
     a search index or a card never reads the repository badges or the update
     timestamp that the full catalogue.json holds for API consumers.  It is a
     third smaller, so every page starts faster. */
  function loadCatalog() {
    if (!catalogPromise) {
      catalogPromise = loadJSON("data/catalog.slim.json").catch(function (error) {
        catalogPromise = null;
        throw error;
      });
    }
    return catalogPromise;
  }

  /* A listing page only needs the applications of one facet; the server has
     already grouped them, so fetch that slice instead of filtering in the
     browser.  ``kind`` is "os", "format" or "category". */
  function loadList(kind, value) {
    var key = kind + ":" + value;
    if (!listPromises[key]) {
      listPromises[key] = loadJSON("data/list/" + kind + "/" + encodeURIComponent(value) + ".json")
        .catch(function (error) {
          listPromises[key] = null;
          throw error;
        });
    }
    return listPromises[key];
  }

  function loadStats() {
    return loadJSON("data/stats.json");
  }

  function loadReleases() {
    if (!releasesPromise) {
      releasesPromise = loadJSON("data/releases.json").catch(function (error) {
        releasesPromise = null;
        throw error;
      });
    }
    return releasesPromise;
  }

  /* HTML entities are built from char codes so this file stays readable. */
  var ENT_AMP = String.fromCharCode(38, 97, 109, 112, 59);       /* & */
  var ENT_LT = String.fromCharCode(38, 108, 116, 59);           /* < */
  var ENT_GT = String.fromCharCode(38, 103, 116, 59);           /* > */
  var ENT_QUOT = String.fromCharCode(38, 35, 51, 52, 59);       /* &#34; */
  var ENT_APOS = String.fromCharCode(38, 35, 51, 57, 59);       /* ' */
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
      tgz: "tgz", txz: "txz", sh: "Shell", bat: "BAT", cmd: "CMD", ps1: "PowerShell",
      iso: "ISO image", img: "Disk image", "img.gz": "Disk image (gzip)",
      "img.xz": "Disk image (xz)", "img.bz2": "Disk image (bzip2)",
      "img.zst": "Disk image (zstd)", vhd: "VHD", vhdx: "VHDX", vmdk: "VMDK",
      vdi: "VDI", qcow2: "QCOW2", ova: "OVA", ovf: "OVF", wim: "WIM"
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

  var MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function pad2(value) {
    return (value < 10 ? "0" : "") + value;
  }

  function releaseRow(item, compact) {
    var href = base + "app/" + encodeURIComponent(item.slug) + "/";
    var date = item.published_at ? new Date(item.published_at) : null;
    var valid = date && !isNaN(date.getTime());
    var day = valid ? pad2(date.getUTCDate()) : "--";
    var month = valid ? MONTHS_SHORT[date.getUTCMonth()] : "";
    var meta = Number(item.assets || 0) + " file" + (Number(item.assets) === 1 ? "" : "s");
    return '<li class="release-row' + (compact ? " is-compact" : "") + '">' +
      '<time class="release-date" datetime="' + escapeHtml(item.published_at || "") + '">' +
        '<span class="release-day">' + day + "</span>" +
        '<span class="release-date-month">' + month + "</span>" +
      "</time>" +
      '<span class="release-mark" aria-hidden="true">' + monogram(item.name) + "</span>" +
      '<div class="release-body">' +
        '<div class="release-head">' +
          '<a class="release-app" href="' + href + '">' + escapeHtml(item.name) + "</a>" +
          (item.tag ? '<span class="release-tag">' + escapeHtml(item.tag) + "</span>" : "") +
          (item.prerelease ? '<span class="badge badge-pre">pre-release</span>' : "") +
        "</div>" +
        '<p class="release-meta">' + escapeHtml(item.id) + " \u00b7 " + meta + "</p>" +
        '<div class="badges">' + badges(item.platforms, 4) + formatBadges(item.formats, 2) + "</div>" +
      "</div>" +
      '<a class="btn btn-small release-download" href="' + escapeHtml(item.url) + '" rel="noopener" target="_blank">Release</a>' +
    "</li>";
  }

  function appCard(app) {
    var description = app.description || "";
    return "" +
      '<a class="app-card" href="' + base + "app/" + encodeURIComponent(app.slug) + '/">' +
        monogram(app.name) +
        '<div class="app-body">' +
          "<h3>" + escapeHtml(app.name) + "</h3>" +
          '<p class="app-owner">' + escapeHtml(app.id) + "</p>" +
          '<p class="app-desc">' + escapeHtml(description) + "</p>" +
          '<div class="badges">' + badges(app.platforms, 4) +
            (app.archived ? '<span class="badge badge-archived">archived</span>' : "") +
          "</div>" +
          '<div class="app-meta">' +
            '<span class="meta-stars"><svg class="meta-icon" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 1.6l1.9 3.9 4.3.6-3.1 3 .7 4.3L8 11.4l-3.8 2 .7-4.3-3.1-3 4.3-.6z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>' + formatNumber(app.stars) + "</span>" +
            "<span>" + escapeHtml(app.language || "-") + "</span>" +
            (app.license ? "<span>" + escapeHtml(app.license) + "</span>" : "") +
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

  /* ----------------------------------------------------- catalogue search */
  /* Every word of the query must occur somewhere in the record, but the words
     do not have to sit next to each other: "video linux" finds a video editor
     whose release files target Linux.  The whole phrase still ranks higher
     when it appears verbatim.  Stars only break ties, logarithmically, so a
     very popular project cannot bury an exact name match. */
  function searchCatalogue(catalog, query) {
    var phrase = String(query || "").trim().toLowerCase();
    if (!phrase) return [];
    var terms = phrase.split(/\s+/).filter(function (term) { return term.length > 0; });
    var matches = [];

    /* One or two letter words are matched as whole words.  Otherwise "c"
       matches every record with a "c" anywhere and "ai" matches "email". */
    var strict = {};
    terms.forEach(function (term) {
      if (term.length <= 2) {
        strict[term] = new RegExp("(^|[^a-z0-9])" + term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "([^a-z0-9+#]|$)");
      }
    });
    function contains(text, term) {
      return strict[term] ? strict[term].test(text) : text.indexOf(term) !== -1;
    }

    (catalog || []).forEach(function (app) {
      var name = String(app.name || "").toLowerCase();
      var id = String(app.id || "").toLowerCase();
      var description = String(app.description || "").toLowerCase();
      var tags = (app.tags || []).join(" ").toLowerCase();
      var extra = [app.category, app.language, (app.platforms || []).join(" "), (app.formats || []).join(" ")]
        .join(" ").toLowerCase();
      var haystack = name + " " + id + " " + description + " " + tags + " " + extra;
      var i;

      for (i = 0; i < terms.length; i += 1) {
        if (!contains(haystack, terms[i])) return;
      }

      var score = 0;
      if (name === phrase) score += 140;
      else if (name.indexOf(phrase) === 0) score += 80;
      else if (name.indexOf(phrase) !== -1) score += 55;

      var nameWords = name.split(/[^a-z0-9]+/);
      for (i = 0; i < terms.length; i += 1) {
        var term = terms[i];
        if (nameWords.indexOf(term) !== -1) score += 20;
        else if (contains(name, term)) score += 10;
        if (contains(tags, term)) score += 7;
        if (contains(id, term)) score += 5;
        if (contains(description, term)) score += 3;
        if (String(app.language || "").toLowerCase() === term) score += 25;
        if (String(app.category || "").toLowerCase() === term) score += 15;
        if ((app.platforms || []).indexOf(term) !== -1) score += 12;
        if ((app.formats || []).indexOf(term) !== -1) score += 10;
      }
      if (terms.length > 1 && nameWords.join(" ").indexOf(phrase) !== -1) score += 15;

      score += Math.min(10, Math.log((app.stars || 0) + 1) / Math.LN10);
      matches.push({ app: app, score: score });
    });

    matches.sort(function (a, b) {
      return b.score - a.score || (b.app.stars || 0) - (a.app.stars || 0);
    });
    return matches;
  }

  /* ------------------------------------------------------ command palette */

  function setupCommandPalette() {
    var trigger = document.querySelector("[data-cmdk-open]");
    if (!trigger) return;

    var root = document.createElement("div");
    root.className = "cmdk";
    root.setAttribute("hidden", "");
    root.innerHTML =
      '<div class="cmdk-backdrop" data-cmdk-close></div>' +
      '<div class="cmdk-dialog" role="dialog" aria-modal="true" aria-labelledby="cmdk-title">' +
        '<h2 class="sr-only" id="cmdk-title">Search the catalogue</h2>' +
        '<div class="cmdk-input-row">' +
          '<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true" focusable="false"><circle cx="7" cy="7" r="4.4"/><path d="M10.3 10.3L14 14" stroke-linecap="round"/></svg>' +
          '<input id="cmdk-input" type="search" autocomplete="off" spellcheck="false" placeholder="Search applications, tags, formats..." aria-controls="cmdk-results" aria-autocomplete="list">' +
          '<kbd>Esc</kbd>' +
        "</div>" +
        '<ul class="cmdk-results" id="cmdk-results" role="listbox" aria-label="Search results"></ul>' +
        '<div class="cmdk-foot">' +
          "<span><kbd>Up</kbd><kbd>Down</kbd> navigate</span>" +
          "<span><kbd>Enter</kbd> open</span>" +
          '<a class="cmdk-all" id="cmdk-all" href="' + base + 'browse.html">See all results</a>' +
        "</div>" +
      "</div>";
    document.body.appendChild(root);

    var input = document.getElementById("cmdk-input");
    var results = document.getElementById("cmdk-results");
    var all = document.getElementById("cmdk-all");
    var items = [];
    var selected = 0;
    var catalog = null;
    var loading = false;
    var loaded = false;

    function isOpen() {
      return !root.hasAttribute("hidden");
    }

    function open() {
      root.removeAttribute("hidden");
      document.body.classList.add("cmdk-open");
      input.value = "";
      renderQuick();
      input.focus();
      ensureCatalog();
    }

    function close() {
      if (!isOpen()) return;
      root.setAttribute("hidden", "");
      document.body.classList.remove("cmdk-open");
      trigger.focus();
    }

    function ensureCatalog() {
      if (loaded || loading) return;
      loading = true;
      loadCatalog().then(function (data) {
        catalog = data || [];
        loaded = true;
        loading = false;
        if (input.value.trim()) renderSearch(input.value);
      }).catch(function () {
        loading = false;
        results.innerHTML = '<li class="cmdk-empty">The catalogue could not be loaded.</li>';
      });
    }

    function paint() {
      results.innerHTML = items.map(function (item, index) {
        return '<li class="cmdk-item' + (index === selected ? " is-selected" : "") + '" role="option" aria-selected="' + (index === selected) + '" data-href="' + escapeHtml(item.href) + '">' +
          '<a href="' + escapeHtml(item.href) + '" tabindex="-1">' +
            '<span class="cmdk-mark" aria-hidden="true">' + monogram(item.title) + "</span>" +
            '<span class="cmdk-item-body">' +
              '<span class="cmdk-item-name">' + escapeHtml(item.title) + "</span>" +
              '<span class="cmdk-item-meta">' + escapeHtml(item.meta || "") + "</span>" +
            "</span>" +
          "</a></li>";
      }).join("");
      if (!items.length) {
        results.innerHTML = '<li class="cmdk-empty">No application matches that search.</li>';
      }
      var active = results.querySelector(".cmdk-item.is-selected");
      if (active) active.scrollIntoView({ block: "nearest" });
    }

    function setItems(next) {
      items = next;
      selected = 0;
      paint();
    }

    function renderQuick() {
      setItems([
        { href: base + "browse.html", title: "Browse the catalogue", meta: "Filter by operating system, format, category and licence" },
        { href: base + "releases.html", title: "Latest releases", meta: "The newest version of every project" },
        { href: base + "stats.html", title: "Catalogue statistics", meta: "Counts by platform, format, language and licence" },
        { href: base + "about.html", title: "About AzDirectory", meta: "How the catalogue is built and kept current" }
      ]);
      all.href = base + "browse.html";
      all.textContent = "See all results";
    }

    function renderSearch(raw) {
      var query = String(raw || "").trim().toLowerCase();
      if (!query) { renderQuick(); return; }
      all.href = base + "browse.html?q=" + encodeURIComponent(raw.trim());
      all.textContent = "See all results in Browse";
      if (!loaded) {
        results.innerHTML = '<li class="cmdk-empty">Loading the catalogue...</li>';
        return;
      }
      var matches = searchCatalogue(catalog, raw);
      setItems(matches.slice(0, 8).map(function (match) {
        var app = match.app;
        return {
          href: base + "app/" + encodeURIComponent(app.slug) + "/",
          title: app.name,
          meta: app.id + " \u00b7 " + String(app.category || "").replace(/-/g, " ") + " \u00b7 " + formatNumber(app.stars) + " stars"
        };
      }));
    }

    function move(delta) {
      if (!items.length) return;
      selected = (selected + delta + items.length) % items.length;
      paint();
    }

    function openSelected() {
      if (!items.length) return;
      window.location.href = items[selected].href;
    }

    trigger.addEventListener("click", open);
    root.querySelector("[data-cmdk-close]").addEventListener("click", close);
    results.addEventListener("click", function (event) {
      var link = event.target.closest ? event.target.closest("a") : null;
      if (!link) return;
      event.preventDefault();
      window.location.href = link.getAttribute("href");
    });

    input.addEventListener("input", debounce(function () {
      renderSearch(input.value);
    }, 90));

    input.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown") { event.preventDefault(); move(1); }
      else if (event.key === "ArrowUp") { event.preventDefault(); move(-1); }
      else if (event.key === "Enter") { event.preventDefault(); openSelected(); }
      else if (event.key === "Escape") { event.preventDefault(); close(); }
    });

    document.addEventListener("keydown", function (event) {
      if ((event.ctrlKey || event.metaKey) && (event.key === "k" || event.key === "K")) {
        event.preventDefault();
        if (isOpen()) close(); else open();
      }
      if (event.key === "Escape" && isOpen()) close();
    });

    root.addEventListener("keydown", function (event) {
      if (event.key !== "Tab") return;
      var focusable = root.querySelectorAll('a[href], button, input');
      if (!focusable.length) return;
      var first = focusable[0];
      var last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });
  }

  /* ------------------------------------------------------ copy buttons */

  function setupCopyButtons() {
    document.addEventListener("click", function (event) {
      var button = event.target.closest ? event.target.closest("[data-copy]") : null;
      if (!button) return;
      var value = button.getAttribute("data-copy") || "";
      var original = button.textContent;

      function done() {
        button.textContent = "Copied";
        button.disabled = true;
        setTimeout(function () {
          button.textContent = original;
          button.disabled = false;
        }, 1400);
      }

      function fallback() {
        var area = document.createElement("textarea");
        area.value = value;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try { document.execCommand("copy"); done(); } catch (error) { /* ignore */ }
        document.body.removeChild(area);
      }

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(value).then(done, fallback);
      } else {
        fallback();
      }
    });
  }

  function setupRandomApp() {
    document.addEventListener("click", function (event) {
      var link = event.target.closest ? event.target.closest("[data-random-app]") : null;
      if (!link) return;
      event.preventDefault();
      loadCatalog().then(function (catalog) {
        if (!catalog || !catalog.length) return;
        var app = catalog[Math.floor(Math.random() * catalog.length)];
        window.location.href = base + "app/" + encodeURIComponent(app.slug) + "/";
      });
    });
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
    setupCommandPalette();
    setupCopyButtons();
    setupRandomApp();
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
    loadList: loadList,
    loadStats: loadStats,
    loadReleases: loadReleases,
    escapeHtml: escapeHtml,
    formatNumber: formatNumber,
    formatBytes: formatBytes,
    formatLabel: formatLabel,
    platformLabel: platformLabel,
    badges: badges,
    formatBadges: formatBadges,
    monogram: monogram,
    releaseRow: releaseRow,
    appCard: appCard,
    renderGrid: renderGrid,
    searchCatalogue: searchCatalogue,
    debounce: debounce
  };
})();
