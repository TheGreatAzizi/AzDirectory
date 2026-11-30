/* AzDirectory - home page */
(function () {
  "use strict";

  var PLATFORM_META = [
    { id: "windows", icon: "\u25A3", href: "browse.html?os=windows" },
    { id: "linux", icon: "\u2699", href: "browse.html?os=linux" },
    { id: "macos", icon: "\u25CF", href: "browse.html?os=macos" },
    { id: "android", icon: "\u25B2", href: "browse.html?os=android" },
    { id: "ios", icon: "\u25E6", href: "browse.html?os=ios" },
    { id: "bsd", icon: "\u2696", href: "browse.html?os=bsd" },
    { id: "solaris", icon: "\u2600", href: "browse.html?os=solaris" },
    { id: "java", icon: "\u2615", href: "browse.html?os=java" },
    { id: "web", icon: "\u25CE", href: "browse.html?os=web" },
    { id: "any", icon: "\u25C8", href: "browse.html?os=any" }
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
    var platforms = Object.keys(stats.by_platform || {}).length;
    var formats = Object.keys(stats.by_format || {}).length;
    var downloads = stats.total_downloads || 0;
    target.innerHTML =
      '<div class="stat"><strong>' + window.Az.formatNumber(stats.apps || 0) + "</strong><span>" + window.Az.escapeHtml(t("stat_apps", "indexed applications")) + "</span></div>" +
      '<div class="stat"><strong>' + platforms + "</strong><span>" + window.Az.escapeHtml(t("stat_platforms", "operating systems")) + "</span></div>" +
      '<div class="stat"><strong>' + formats + "</strong><span>" + window.Az.escapeHtml(t("stat_formats", "file formats")) + "</span></div>" +
      '<div class="stat"><strong>' + window.Az.formatNumber(downloads) + "</strong><span>" + window.Az.escapeHtml(t("stat_downloads", "recorded downloads")) + "</span></div>";
  }

  function fillPlatforms(stats) {
    var target = document.getElementById("os-tiles");
    if (!target) return;
    var counts = (stats && stats.by_platform) || {};
    target.innerHTML = PLATFORM_META.map(function (meta) {
      var count = counts[meta.id] || 0;
      return '<a class="tile os-tile" data-os="' + meta.id + '" href="' + window.Az.base + meta.href + '">' +
        '<span class="tile-icon">' + meta.icon + "</span>" +
        "<h3>" + window.Az.escapeHtml(window.Az.platformLabel(meta.id)) + "</h3>" +
        '<p>' + window.Az.escapeHtml(t("browse_by_os", "Browse by operating system")) + "</p>" +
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
    var recent = document.getElementById("recent-apps");
    var popular = document.getElementById("popular-apps");
    if (!recent && !popular) return;

    var apps = (catalog || []).slice();
    if (recent) {
      var byDate = apps.slice().sort(function (a, b) {
        return String(b.last_release_at || "").localeCompare(String(a.last_release_at || ""));
      });
      window.Az.renderGrid(recent, byDate.slice(0, 12));
    }
    if (popular) {
      var byStars = apps.slice().sort(function (a, b) { return (b.stars || 0) - (a.stars || 0); });
      window.Az.renderGrid(popular, byStars.slice(0, 12));
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    window.Az.loadStats().then(fillHeroStats).catch(function () { /* the hero simply stays empty */ });
    window.Az.loadCatalog().then(function (catalog) {
      fillCategories(catalog);
      fillLists(catalog);
    }).catch(function () { /* ignore */ });
    window.Az.loadStats().then(fillPlatforms).catch(function () { /* ignore */ });
    window.Az.loadStats().then(fillFormats).catch(function () { /* ignore */ });
  });

  window.addEventListener("azdir:language", function () {
    window.Az.loadStats().then(function (stats) {
      fillHeroStats(stats); fillPlatforms(stats); fillFormats(stats);
    }).catch(function () { /* ignore */ });
    window.Az.loadCatalog().then(function (catalog) {
      fillCategories(catalog); fillLists(catalog);
    }).catch(function () { /* ignore */ });
  });
})();
