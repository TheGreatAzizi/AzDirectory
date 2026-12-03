/* AzDirectory - statistics page: summary band and a tabbed distribution ledger */
(function () {
  "use strict";

  var DIMENSIONS = {
    platform: { source: "by_platform", label: "platformLabel", param: "os" },
    format: { source: "by_format", label: "formatLabel", param: "format" },
    category: { source: "by_category", label: "categoryLabel", param: "category" },
    arch: { source: "by_arch", label: "plainLabel", param: "arch" },
    language: { source: "by_language", label: "plainLabel", param: "lang" },
    license: { source: "by_license", label: "plainLabel", param: "lic" }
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
    var categories = stats.by_category || {};
    // "Operating systems" counts the distributions and appliance images that
    // are catalogued.  The platform ledger below is where the operating-system
    // pages (Windows, Linux, macOS, ...) are counted.
    var systems = categories["operating-systems"] || 0;
    var formats = Object.keys(stats.by_format || {}).length;
    var items = [
      ["releases", stats.releases || 0, ""],
      ["binary files", stats.assets || 0, ""],
      ["operating systems indexed", systems, "category/operating-systems/"],
      ["file formats", formats, ""],
      ["recorded downloads", stats.total_downloads || 0, ""]
    ];
    side.innerHTML = items.map(function (item) {
      var label = window.Az.escapeHtml(String(item[0]));
      if (item[2]) {
        label = '<a href="' + window.Az.escapeHtml(window.Az.base + item[2]) + '">' + label + "</a>";
      }
      return '<div class="summary-item"><dt>' + label +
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
      var href = window.Az.base + "browse.html?" + config.param + "=" + encodeURIComponent(key);
      return '<tr>' +
        '<td><a href="' + window.Az.escapeHtml(href) + '">' + window.Az.escapeHtml(String(label)) + '</a></td>' +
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

  function renderActivity(data) {
    var target = document.getElementById("activity-chart");
    if (!target) return;
    var months = (data && data.months) || [];
    if (!months.length) {
      target.innerHTML = '<p class="empty">No release activity recorded yet.</p>';
      return;
    }
    var maximum = 0;
    months.forEach(function (month) { maximum = Math.max(maximum, month.releases || 0); });
    var bars = months.map(function (month) {
      var count = month.releases || 0;
      var percent = maximum ? Math.round(count / maximum * 100) : 0;
      var title = month.label + ": " + count + " release" + (count === 1 ? "" : "s") +
        " from " + (month.apps || 0) + " application" + (month.apps === 1 ? "" : "s");
      return '<div class="activity-col" title="' + window.Az.escapeHtml(title) + '">' +
        '<span class="activity-value">' + (count ? formatNumber(count) : "") + "</span>" +
        '<span class="activity-track"><span class="activity-bar" style="height:' + percent + '%"></span></span>' +
        '<span class="activity-month">' + window.Az.escapeHtml(month.short || month.label) + "</span></div>";
    }).join("");
    target.innerHTML =
      '<div class="activity-bars" role="img" aria-label="Indexed releases per month over the last twelve months">' + bars + "</div>" +
      '<p class="activity-note">' + formatNumber(data.total || 0) + " indexed releases in the last twelve months.</p>";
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
    window.Az.loadJSON("data/activity.json").then(renderActivity).catch(function () {
      var chart = document.getElementById("activity-chart");
      if (chart) chart.innerHTML = '<p class="empty">Could not load the release activity.</p>';
    });
  });
})();