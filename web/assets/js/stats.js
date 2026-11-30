/* AzDirectory - statistics page */
(function () {
  "use strict";

  function renderBars(target, entries, labelFn) {
    if (!target) return;
    var values = Object.keys(entries || {});
    if (!values.length) { target.innerHTML = '<li class="muted">No data yet.</li>'; return; }
    var max = Math.max.apply(null, values.map(function (key) { return entries[key]; }));
    target.innerHTML = values.map(function (key) {
      var label = labelFn ? labelFn(key) : key;
      var width = max ? Math.round((entries[key] / max) * 100) : 0;
      return '<li><span>' + window.Az.escapeHtml(label) + "</span>" +
        '<span class="bar-track"><span class="bar-fill" style="width:' + width + '%"></span></span>' +
        '<span class="num">' + window.Az.formatNumber(entries[key]) + "</span></li>";
    }).join("");
  }

  function renderHeadline(stats) {
    var target = document.getElementById("stats-headline");
    if (!target || !stats) return;
    var platforms = Object.keys(stats.by_platform || {}).length;
    var formats = Object.keys(stats.by_format || {}).length;
    target.innerHTML =
      '<div class="stat-box"><strong>' + window.Az.formatNumber(stats.apps || 0) + "</strong><span>applications</span></div>" +
      '<div class="stat-box"><strong>' + window.Az.formatNumber(stats.releases || 0) + "</strong><span>releases</span></div>" +
      '<div class="stat-box"><strong>' + window.Az.formatNumber(stats.assets || 0) + "</strong><span>binary files</span></div>" +
      '<div class="stat-box"><strong>' + window.Az.formatNumber(stats.total_downloads || 0) + "</strong><span>recorded downloads</span></div>" +
      '<div class="stat-box"><strong>' + platforms + "</strong><span>operating systems</span></div>" +
      '<div class="stat-box"><strong>' + formats + "</strong><span>file formats</span></div>";
  }

  function renderAll(stats) {
    if (!stats) return;
    renderHeadline(stats);
    renderBars(document.getElementById("stats-platform"), stats.by_platform, window.Az.platformLabel);
    renderBars(document.getElementById("stats-format"), stats.by_format, window.Az.formatLabel);
    renderBars(document.getElementById("stats-category"), stats.by_category, function (value) { return value.replace(/-/g, " "); });
    renderBars(document.getElementById("stats-arch"), stats.by_arch);
    renderBars(document.getElementById("stats-language"), stats.by_language);
  }

  document.addEventListener("DOMContentLoaded", function () {
    window.Az.loadStats().then(renderAll).catch(function (error) {
      var target = document.getElementById("stats-headline");
      if (target) target.innerHTML = '<p class="empty">Could not load the statistics.</p>';
    });
  });
})();
