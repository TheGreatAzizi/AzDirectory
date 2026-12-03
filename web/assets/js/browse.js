/* AzDirectory - catalogue browser (filters, search, sorting, pagination) */
(function () {
  "use strict";

  var PAGE_SIZE = 200;

  var state = {
    apps: [],
    filtered: [],
    query: "",
    os: [],
    format: [],
    category: [],
    arch: [],
    language: [],
    license: [],
    // "relevance" is a real sort when a query is present and falls back to
    // stars for an empty search, so the browser can keep one default that
    // behaves the way people expect in both states.
    sort: "relevance",
    shown: PAGE_SIZE
  };

  var els = {};

  function t(key, fallback) {
    if (window.AzI18n) {
      var value = window.AzI18n.t(key);
      if (value !== key) return value;
    }
    return fallback || key;
  }

  /* ----------------------------------------------------------- filtering */

  function matches(app) {
    if (state.os.length && !state.os.some(function (p) { return (app.platforms || []).indexOf(p) !== -1; })) return false;
    if (state.format.length && !state.format.some(function (f) { return (app.formats || []).indexOf(f) !== -1; })) return false;
    if (state.category.length && state.category.indexOf(app.category) === -1) return false;
    if (state.arch.length && !state.arch.some(function (a) { return (app.arches || []).indexOf(a) !== -1; })) return false;
    if (state.language.length && state.language.indexOf(app.language || "") === -1) return false;
    if (state.license.length && state.license.indexOf(app.license || "") === -1) return false;
    return true;
  }

  function sortApps(apps) {
    var list = apps.slice();
    if (state.sort === "stars" || state.sort === "relevance") {
      list.sort(function (a, b) { return (b.stars || 0) - (a.stars || 0); });
    } else if (state.sort === "updated") {
      list.sort(function (a, b) { return String(b.last_release_at || "").localeCompare(String(a.last_release_at || "")); });
    } else if (state.sort === "downloads") {
      list.sort(function (a, b) { return (b.total_downloads || 0) - (a.total_downloads || 0); });
    } else if (state.sort === "name") {
      list.sort(function (a, b) { return String(a.name || "").localeCompare(String(b.name || "")); });
    }
    return list;
  }

  function apply() {
    var scores = null;
    if (state.query) {
      scores = {};
      window.Az.searchCatalogue(state.apps, state.query).forEach(function (match) {
        scores[match.app.slug] = match.score;
      });
    }
    state.filtered = state.apps.filter(function (app) {
      if (!matches(app)) return false;
      return !scores || Object.prototype.hasOwnProperty.call(scores, app.slug);
    });
    if (state.sort === "relevance" && scores) {
      state.filtered.sort(function (a, b) {
        return (scores[b.slug] - scores[a.slug]) || ((b.stars || 0) - (a.stars || 0));
      });
    } else {
      state.filtered = sortApps(state.filtered);
    }
    state.shown = PAGE_SIZE;
    render();
    syncUrl();
  }

  /* ------------------------------------------------------------- filters */

  function countBy(key) {
    var counts = {};
    state.apps.forEach(function (app) {
      var value = app[key];
      var list = Array.isArray(value) ? value : (value ? [value] : []);
      list.forEach(function (entry) {
        counts[entry] = (counts[entry] || 0) + 1;
      });
    });
    return counts;
  }

  function renderFilterGroup(container, key, values, selected, labelFn) {
    container.innerHTML = "";
    values.forEach(function (value) {
      var label = document.createElement("label");
      var input = document.createElement("input");
      input.type = "checkbox";
      input.value = value;
      input.checked = selected.indexOf(value) !== -1;
      input.addEventListener("change", function () {
        var index = selected.indexOf(value);
        if (input.checked && index === -1) selected.push(value);
        if (!input.checked && index !== -1) selected.splice(index, 1);
        state.shown = PAGE_SIZE;
        apply();
      });
      var text = document.createElement("span");
      text.textContent = labelFn ? labelFn(value) : value;
      var count = document.createElement("span");
      count.className = "count";
      count.textContent = String(countsFor(key)[value] || 0);
      label.appendChild(input);
      label.appendChild(text);
      label.appendChild(count);
      container.appendChild(label);
    });
  }

  var countsCache = {};

  function countsFor(key) {
    if (!countsCache[key]) countsCache[key] = countBy(key);
    return countsCache[key];
  }

  function renderFilters() {
    var osCounts = countsFor("platforms");
    var osOrder = ["windows", "linux", "macos", "android", "ios", "bsd", "solaris", "java", "web", "source", "any"];
    var osValues = Object.keys(osCounts).sort(function (a, b) {
      var ia = osOrder.indexOf(a), ib = osOrder.indexOf(b);
      if (ia === -1) ia = 99;
      if (ib === -1) ib = 99;
      return ia - ib || osCounts[b] - osCounts[a];
    });
    renderFilterGroup(els.osFilters, "platforms", osValues, state.os, window.Az.platformLabel);

    var formatCounts = countsFor("formats");
    var formatValues = Object.keys(formatCounts).sort(function (a, b) { return formatCounts[b] - formatCounts[a]; });
    renderFilterGroup(els.formatFilters, "formats", formatValues, state.format, window.Az.formatLabel);

    var categoryCounts = countsFor("category");
    var categoryValues = Object.keys(categoryCounts).sort(function (a, b) { return categoryCounts[b] - categoryCounts[a]; });
    renderFilterGroup(els.categoryFilters, "category", categoryValues, state.category, function (value) {
      return value.replace(/-/g, " ");
    });

    var archCounts = countsFor("arches");
    var archValues = Object.keys(archCounts).sort(function (a, b) { return archCounts[b] - archCounts[a]; });
    renderFilterGroup(els.archFilters, "arches", archValues, state.arch, function (value) {
      return value;
    });

    var languageCounts = countsFor("language");
    var languageValues = Object.keys(languageCounts).sort(function (a, b) { return languageCounts[b] - languageCounts[a]; }).slice(0, 18);
    renderFilterGroup(els.languageFilters, "language", languageValues, state.language, function (value) {
      return value;
    });

    var licenseCounts = countsFor("license");
    var licenseValues = Object.keys(licenseCounts).filter(Boolean).sort(function (a, b) {
      return licenseCounts[b] - licenseCounts[a];
    }).slice(0, 16);
    renderFilterGroup(els.licenseFilters, "license", licenseValues, state.license, function (value) {
      return value;
    });
  }

  /* --------------------------------------------------------------- chips */

  function renderChips() {
    var chips = [];
    function add(kind, value, label) {
      chips.push('<span class="chip">' + window.Az.escapeHtml(label) +
        '<button type="button" data-chip-kind="' + kind + '" data-chip-value="' + window.Az.escapeHtml(value) +
        '" aria-label="Remove filter">&times;</button></span>');
    }
    state.os.forEach(function (v) { add("os", v, window.Az.platformLabel(v)); });
    state.format.forEach(function (v) { add("format", v, window.Az.formatLabel(v)); });
    state.category.forEach(function (v) { add("category", v, v.replace(/-/g, " ")); });
    state.arch.forEach(function (v) { add("arch", v, v); });
    state.language.forEach(function (v) { add("language", v, v); });
    state.license.forEach(function (v) { add("license", v, v); });

    els.chips.innerHTML = chips.join("");
    els.chips.querySelectorAll("[data-chip-kind]").forEach(function (button) {
      button.addEventListener("click", function () {
        var kind = button.getAttribute("data-chip-kind");
        var value = button.getAttribute("data-chip-value");
        var list = state[kind];
        var index = list.indexOf(value);
        if (index !== -1) list.splice(index, 1);
        renderFilters();
        apply();
      });
    });
  }

  /* --------------------------------------------------------------- render */

  function render() {
    var list = state.filtered.slice(0, state.shown);
    window.Az.renderGrid(els.results, list);
    els.count.textContent = window.Az.formatNumber(state.filtered.length) + " " +
      (state.filtered.length === 1 ? t("result_one", "result") : t("results", "results"));
    els.more.hidden = state.shown >= state.filtered.length;
    if (els.export) els.export.disabled = !state.filtered.length;
    if (els.filterCount) {
      var active = state.os.length + state.format.length + state.category.length +
        state.arch.length + state.language.length + state.license.length;
      els.filterCount.textContent = active ? active + " active" : "";
    }
    renderChips();
  }

  /* ------------------------------------------------------------------ url */

  function syncUrl() {
    if (!window.history || !window.history.replaceState) return;
    var params = new URLSearchParams();
    if (state.query) params.set("q", state.query);
    if (state.os.length) params.set("os", state.os.join(","));
    if (state.format.length) params.set("format", state.format.join(","));
    if (state.category.length) params.set("category", state.category.join(","));
    if (state.arch.length) params.set("arch", state.arch.join(","));
    if (state.language.length) params.set("lang", state.language.join(","));
    if (state.license.length) params.set("lic", state.license.join(","));
    if (state.sort && state.sort !== "relevance") params.set("sort", state.sort);
    var query = params.toString();
    window.history.replaceState(null, "", window.location.pathname + (query ? "?" + query : ""));
  }

  function readUrl() {
    var params = new URLSearchParams(window.location.search);
    state.query = params.get("q") || "";
    state.os = (params.get("os") || "").split(",").filter(Boolean);
    state.format = (params.get("format") || "").split(",").filter(Boolean);
    state.category = (params.get("category") || "").split(",").filter(Boolean);
    state.arch = (params.get("arch") || "").split(",").filter(Boolean);
    state.language = (params.get("lang") || "").split(",").filter(Boolean);
    state.license = (params.get("lic") || "").split(",").filter(Boolean);
    var sort = params.get("sort") || "relevance";
    state.sort = ["relevance", "stars", "updated", "downloads", "name"].indexOf(sort) === -1 ? "relevance" : sort;
  }

  /* --------------------------------------------------------------- export */

  function csvCell(value) {
    return '"' + String(value === null || value === undefined ? "" : value).replace(/"/g, '""') + '"';
  }

  function exportCsv() {
    if (!state.filtered.length) return;
    var rows = [["Name", "Repository", "Category", "Platforms", "Formats", "Stars", "Language", "Licence", "Last release", "Repository URL"]];
    state.filtered.forEach(function (app) {
      rows.push([
        app.name, app.id, app.category,
        (app.platforms || []).join(" "), (app.formats || []).join(" "),
        app.stars || 0, app.language || "", app.license || "",
        app.last_release_at || "", app.repo_url || ""
      ]);
    });
    var csv = "\ufeff" + rows.map(function (row) {
      return row.map(csvCell).join(",");
    }).join("\r\n");
    var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    var url = window.URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = "azdirectory-" + new Date().toISOString().slice(0, 10) + ".csv";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(function () { window.URL.revokeObjectURL(url); }, 1000);
  }

  /* ----------------------------------------------------------------- init */

  function initBrowser() {
    els.results = document.getElementById("results");
    if (!els.results) return;

    els.osFilters = document.getElementById("filter-os");
    els.formatFilters = document.getElementById("filter-format");
    els.categoryFilters = document.getElementById("filter-category");
    els.archFilters = document.getElementById("filter-arch");
    els.languageFilters = document.getElementById("filter-language");
    els.licenseFilters = document.getElementById("filter-license");
    els.chips = document.getElementById("chips");
    els.count = document.getElementById("result-count");
    els.more = document.getElementById("load-more");
    els.search = document.getElementById("browser-search");
    els.sort = document.getElementById("sort-select");
    els.reset = document.getElementById("reset-filters");
    els.random = document.getElementById("random-app");
    els.export = document.getElementById("export-csv");
    els.filterDetails = document.getElementById("filters-details");
    els.filterCount = document.getElementById("filters-count");
    if (els.filterDetails && window.matchMedia && window.matchMedia("(max-width: 780px)").matches) {
      els.filterDetails.removeAttribute("open");
    }

    readUrl();

    if (els.search) {
      els.search.value = state.query;
      els.search.addEventListener("input", window.Az.debounce(function () {
        state.query = els.search.value.trim();
        state.shown = PAGE_SIZE;
        apply();
      }, 200));
    }
    if (els.sort) {
      els.sort.value = state.sort;
      els.sort.addEventListener("change", function () {
        state.sort = els.sort.value;
        apply();
      });
    }
    if (els.more) {
      els.more.addEventListener("click", function () {
        state.shown += PAGE_SIZE;
        render();
      });
    }
    if (els.reset) {
      els.reset.addEventListener("click", function () {
        state.os = []; state.format = []; state.category = []; state.arch = []; state.language = []; state.license = [];
        state.query = ""; state.sort = "relevance";
        if (els.search) els.search.value = "";
        if (els.sort) els.sort.value = "relevance";
        renderFilters();
        apply();
      });
    }
    if (els.random) {
      els.random.addEventListener("click", function () {
        if (!state.filtered.length) return;
        var app = state.filtered[Math.floor(Math.random() * state.filtered.length)];
        window.location.href = window.Az.base + "app/" + encodeURIComponent(app.slug) + "/";
      });
    }
    if (els.export) {
      els.export.addEventListener("click", exportCsv);
    }

    window.Az.loadCatalog().then(function (catalog) {
      state.apps = catalog || [];
      renderFilters();
      apply();
    }).catch(function (error) {
      els.results.innerHTML = '<p class="empty">Could not load the catalogue: ' + window.Az.escapeHtml(error.message) + "</p>";
    });
  }

  /* ------------------------------------------------------- listing pages */

  function initListing() {
    var container = document.getElementById("listing");
    if (!container) return;
    var kind = container.getAttribute("data-listing-kind");
    var value = container.getAttribute("data-listing-value");
    var more = document.getElementById("listing-more");
    var shown = PAGE_SIZE;

    window.Az.loadCatalog().then(function (catalog) {
      var apps = (catalog || []).filter(function (app) {
        if (kind === "os") return (app.platforms || []).indexOf(value) !== -1;
        if (kind === "format") return (app.formats || []).indexOf(value) !== -1;
        if (kind === "category") return app.category === value;
        return true;
      });
      apps.sort(function (a, b) { return (b.stars || 0) - (a.stars || 0); });

      function paint() {
        window.Az.renderGrid(container, apps.slice(0, shown));
        if (more) more.hidden = shown >= apps.length;
      }

      if (more) {
        more.addEventListener("click", function () {
          shown += PAGE_SIZE;
          paint();
        });
      }
      paint();
    }).catch(function (error) {
      container.innerHTML = '<p class="empty">Could not load the catalogue: ' + window.Az.escapeHtml(error.message) + "</p>";
    });

    var quick = document.getElementById("quick-search");
    if (quick) {
      quick.addEventListener("keydown", function (event) {
        if (event.key === "Enter") {
          var query = quick.value.trim();
          window.location.href = window.Az.base + "browse.html" +
            (query ? "?q=" + encodeURIComponent(query) : "") +
            (kind === "os" ? "&os=" + encodeURIComponent(value) : "") +
            (kind === "format" ? "&format=" + encodeURIComponent(value) : "") +
            (kind === "category" ? "&category=" + encodeURIComponent(value) : "");
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initBrowser();
    initListing();
  });

  window.addEventListener("azdir:language", function () {
    if (els.results) { renderFilters(); render(); }
  });
})();
