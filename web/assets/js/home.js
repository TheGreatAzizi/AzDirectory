/* AzDirectory - home page */
(function () {
  "use strict";

  var PLATFORM_MARKS = {
    windows: "W", linux: "L", macos: "M", android: "A", ios: "i",
    bsd: "B", solaris: "S", java: "J", web: "@", any: "*"
  };

  function platformMark(id) {
    var letter = PLATFORM_MARKS[id] || "?";
    return '<svg class="tile-glyph" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false">' +
      '<rect x="1.25" y="1.25" width="21.5" height="21.5" rx="5" fill="none" stroke="currentColor" stroke-width="1.4"/>' +
      '<text x="12" y="16.6" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" ' +
      'font-size="11.5" font-weight="700" fill="currentColor">' + window.Az.escapeHtml(letter) + "</text></svg>";
  }

  var PLATFORM_META = [
    { id: "windows", href: "browse.html?os=windows" },
    { id: "linux", href: "browse.html?os=linux" },
    { id: "macos", href: "browse.html?os=macos" },
    { id: "android", href: "browse.html?os=android" },
    { id: "ios", href: "browse.html?os=ios" },
    { id: "bsd", href: "browse.html?os=bsd" },
    { id: "solaris", href: "browse.html?os=solaris" },
    { id: "java", href: "browse.html?os=java" },
    { id: "web", href: "browse.html?os=web" },
    { id: "any", href: "browse.html?os=any" }
  ];

  function t(key, fallback) {
    if (window.AzI18n) {
      var value = window.AzI18n.t(key);
      if (value !== key) return value;
    }
    return fallback || key;
  }

  function fillHeroStats(stats) {
    var target = document.getElementById("hero-stats");
    if (!target || !stats) return;
    var categories = stats.by_category || {};
    // "Operating systems" is the number of distributions and appliance images
    // that are catalogued, not the number of platform pages - those are
    // listed in the "By operating system" tiles below.
    var systems = categories["operating-systems"] || 0;
    var formats = Object.keys(stats.by_format || {}).length;
    var downloads = stats.total_downloads || 0;
    var rows = [
      [stats.apps || 0, t("stat_apps", "indexed applications"), "browse.html"],
      [systems, t("stat_systems", "operating systems indexed"), "category/operating-systems/"],
      [formats, t("stat_formats", "file formats"), "browse.html"],
      [downloads, t("stat_downloads", "recorded downloads"), ""]
    ];
    target.innerHTML = rows.map(function (row) {
      var label = window.Az.escapeHtml(String(row[1]));
      if (row[2]) {
        label = '<a href="' + window.Az.escapeHtml(window.Az.base + row[2]) + '">' + label + "</a>";
      }
      return "<div class=\"panel-row\"><dt>" + label + "</dt><dd>" + window.Az.formatNumber(row[0]) + "</dd></div>";
    }).join("");
  }

  function fillPlatforms(stats) {
    var target = document.getElementById("os-tiles");
    if (!target) return;
    var counts = (stats && stats.by_platform) || {};
    target.innerHTML = PLATFORM_META.map(function (meta) {
      var count = counts[meta.id] || 0;
      return '<a class="tile os-tile" data-os="' + meta.id + '" href="' + window.Az.base + meta.href + '">' +
        '<span class="tile-icon">' + platformMark(meta.id) + "</span>" +
        "<h3>" + window.Az.escapeHtml(window.Az.platformLabel(meta.id)) + "</h3>" +
        '<span class="tile-count">' + window.Az.formatNumber(count) + " " + window.Az.escapeHtml(t("applications", "applications")) + "</span>" +
        "</a>";
    }).join("");
  }

  function fillFormats(stats) {
    var target = document.getElementById("format-tiles");
    if (!target) return;
    var counts = (stats && stats.by_format) || {};
    var preferred = ["exe", "msi", "msix", "appx", "appimage", "deb", "rpm", "snap", "flatpak", "dmg", "pkg", "apk", "ipa", "tar.gz", "zip"];
    var values = preferred.filter(function (format) { return counts[format]; });
    Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; }).forEach(function (format) {
      if (values.indexOf(format) === -1 && values.length < 22) values.push(format);
    });
    target.innerHTML = values.map(function (format) {
      return '<a class="tile" href="' + window.Az.base + "browse.html?format=" + encodeURIComponent(format) + '">' +
        "<h3>" + window.Az.escapeHtml(window.Az.formatLabel(format)) + "</h3>" +
        '<span class="tile-count">' + window.Az.formatNumber(counts[format]) + " " + window.Az.escapeHtml(t("applications", "applications")) + "</span>" +
        "</a>";
    }).join("");
  }

  function fillCategories(catalog) {
    var target = document.getElementById("category-tiles");
    if (!target) return;
    var counts = {};
    (catalog || []).forEach(function (app) {
      counts[app.category] = (counts[app.category] || 0) + 1;
    });
    var values = Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; });
    target.innerHTML = values.map(function (category) {
      return '<a class="tile" href="' + window.Az.base + "browse.html?category=" + encodeURIComponent(category) + '">' +
        "<h3>" + window.Az.escapeHtml(category.replace(/-/g, " ")) + "</h3>" +
        '<span class="tile-count">' + window.Az.formatNumber(counts[category]) + " " + window.Az.escapeHtml(t("applications", "applications")) + "</span>" +
        "</a>";
    }).join("");
  }

  function fillLists(catalog) {
    var popular = document.getElementById("popular-apps");
    if (!popular) return;
    var byStars = (catalog || []).slice().sort(function (a, b) { return (b.stars || 0) - (a.stars || 0); });
    window.Az.renderGrid(popular, byStars.slice(0, 24));
  }

  function fillLatestReleases(items) {
    var target = document.getElementById("latest-releases");
    if (!target) return;
    target.innerHTML = (items || []).slice(0, 8).map(function (item) {
      return window.Az.releaseRow(item, true);
    }).join("");
  }

  document.addEventListener("DOMContentLoaded", function () {
    window.Az.loadStats().then(fillHeroStats).catch(function () { /* the hero simply stays empty */ });
    window.Az.loadCatalog().then(function (catalog) {
      fillCategories(catalog);
      fillLists(catalog);
    }).catch(function () { /* ignore */ });
    window.Az.loadStats().then(fillPlatforms).catch(function () { /* ignore */ });
    window.Az.loadStats().then(fillFormats).catch(function () { /* ignore */ });
    window.Az.loadReleases().then(fillLatestReleases).catch(function () { /* ignore */ });
  });

  window.addEventListener("azdir:language", function () {
    window.Az.loadStats().then(function (stats) {
      fillHeroStats(stats); fillPlatforms(stats); fillFormats(stats);
    }).catch(function () { /* ignore */ });
    window.Az.loadCatalog().then(function (catalog) {
      fillCategories(catalog); fillLists(catalog);
    }).catch(function () { /* ignore */ });
    window.Az.loadReleases().then(fillLatestReleases).catch(function () { /* ignore */ });
  });
})();
