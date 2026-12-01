/* AzDirectory - statistics page: summary band and a tabbed distribution ledger */
(function () {
  "use strict";

  var DIMENSIONS = {
    platform: { source: "by_platform", label: "platformLabel" },
    format: { source: "by_format", label: "formatLabel" },
    category: { source: "by_category", label: "categoryLabel" },
    arch: { source: "by_arch", label: "plainLabel" },
    language: { source: "by_language", label: "plainLabel" }
  };

  function resolveLabel(kind, value) {
    if (kind === "platformLabel") return window.Az.platformLabel(value);
    if (kind === "formatLabel") return window.Az.formatLabel(value);
    if (kind === "categoryLabel") return String(value).replace(/-/g, " ");
    return String(value);
  }

  var activeDim = "platform";

  function formatNumber(value) {
    return window.Az.formatNumber(value);
  }

  function renderSummary(stats) {
    var apps = document.getElementById("stat-apps");
    if (apps) apps.textContent = formatNumber(stats.apps || 0);

    var side = document.getElementById("stat-side");
    if (!side) return;
    var platforms = Object.keys(stats.by_platform || {}).length;
    var formats = Object.keys(stats.by_format || {}).length;
    var items = [
      ["releases", stats.releases || 0],
      ["binary files", stats.assets || 0],
      ["operating systems", platforms],
      ["file formats", formats],
      ["recorded downloads", stats.total_downloads || 0]
    ];
    side.innerHTML = items.map(function (item) {
      return '<div class="summary-item"><dt>' + window.Az.escapeHtml(String(item[0])) +
        '</dt><dd>' + formatNumber(item[1]) + '</dd></div>';
    }).join("");
  }

  function renderLedger(stats, dim) {
    var config = DIMENSIONS[dim];
    var body = document.getElementById("ledger-body");
    if (!body || !config) return;

    var entries = stats[config.source] || {};
    var keys = Object.keys(entries);
    if (!keys.length) {
      body.innerHTML = '<tr><td colspan="3" class="empty">No data for this dimension yet.</td></tr>';
      return;
    }

    keys.sort(function (a, b) { return entries[b] - entries[a]; });
    var max = entries[keys[0]];

    body.innerHTML = keys.map(function (key) {
      var count = entries[key];
      var percent = max ? Math.round((count / max) * 100) : 0;
      var label;
      try {
        label = resolveLabel(config.label, key) || key;
      } catch (error) {
        label = key;
      }
      return '<tr>' +
        '<td>' + window.Az.escapeHtml(String(label)) + '</td>' +
        '<td><span class="ledger-bar"><span class="ledger-bar-fill" style="width:' + percent + '%"></span></span></td>' +
        '<td class="num">' + formatNumber(count) + '</td>' +
        '</tr>';
    }).join("");
  }

  function setupTabs(stats) {
    var tabs = document.querySelectorAll(".ledger-tab");
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        tabs.forEach(function (other) {
          other.classList.remove("is-active");
          other.setAttribute("aria-selected", "false");
        });
        tab.classList.add("is-active");
        tab.setAttribute("aria-selected", "true");
        activeDim = tab.getAttribute("data-dim");
        renderLedger(stats, activeDim);
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    window.Az.loadStats().then(function (stats) {
      renderSummary(stats);
      renderLedger(stats, activeDim);
      setupTabs(stats);
    }).catch(function () {
      var body = document.getElementById("ledger-body");
      if (body) body.innerHTML = '<tr><td colspan="3" class="empty">Could not load the statistics.</td></tr>';
    });
  });
})();