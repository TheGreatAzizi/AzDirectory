/* AzDirectory - the cross-catalogue release feed */
(function () {
  "use strict";

  var PAGE_SIZE = 40;
  var MONTHS = ["January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"];
  var PLATFORM_ORDER = ["windows", "linux", "macos", "android", "ios", "bsd", "solaris", "java", "web", "any", "source"];

  var state = {
    items: [],
    filtered: [],
    query: "",
    platform: "",
    kind: "",
    shown: PAGE_SIZE
  };

  var els = {};

  function formatNumber(value) {
    return window.Az.formatNumber(value);
  }

  function matches(item) {
    if (state.platform && (item.platforms || []).indexOf(state.platform) === -1) return false;
    if (state.kind === "stable" && item.prerelease) return false;
    if (state.kind === "prerelease" && !item.prerelease) return false;
    if (state.query) {
      var needle = state.query.toLowerCase();
      var haystack = [
        item.name, item.id, item.tag, item.category,
        (item.platforms || []).join(" "), (item.formats || []).join(" ")
      ].join(" ").toLowerCase();
      if (haystack.indexOf(needle) === -1) return false;
    }
    return true;
  }

  function monthLabel(key) {
    var parts = String(key || "").split("-");
    if (parts.length !== 2) return "Undated";
    var month = Number(parts[1]);
    if (!month || month < 1 || month > 12) return "Undated";
    return MONTHS[month - 1] + " " + parts[0];
  }

  function render() {
    if (!els.feed) return;
    var list = state.filtered.slice(0, state.shown);
    var counts = {};
    state.filtered.forEach(function (item) {
      var key = String(item.published_at || "").slice(0, 7);
      counts[key] = (counts[key] || 0) + 1;
    });

    var html = [];
    var currentMonth = null;
    list.forEach(function (item) {
      var key = String(item.published_at || "").slice(0, 7);
      if (key !== currentMonth) {
        currentMonth = key;
        var count = counts[key] || 0;
        html.push(
          '<li class="release-month-head"><span>' + window.Az.escapeHtml(monthLabel(key)) + "</span>" +
          '<span class="release-month-count">' + formatNumber(count) + " release" + (count === 1 ? "" : "s") + "</span></li>"
        );
      }
      html.push(window.Az.releaseRow(item));
    });

    els.feed.innerHTML = html.length
      ? html.join("")
      : '<li class="empty">No releases match those filters.</li>';
    els.count.textContent = formatNumber(state.filtered.length) + " release" + (state.filtered.length === 1 ? "" : "s");
    els.more.hidden = state.shown >= state.filtered.length;
    syncUrl();
  }

  function apply() {
    state.filtered = state.items.filter(matches).slice().sort(function (a, b) {
      return String(b.published_at || "").localeCompare(String(a.published_at || ""));
    });
    state.shown = PAGE_SIZE;
    render();
  }

  function fillPlatforms() {
    var seen = {};
    state.items.forEach(function (item) {
      (item.platforms || []).forEach(function (platform) { seen[platform] = true; });
    });
    var values = Object.keys(seen).sort(function (a, b) {
      var ia = PLATFORM_ORDER.indexOf(a), ib = PLATFORM_ORDER.indexOf(b);
      if (ia === -1) ia = 99;
      if (ib === -1) ib = 99;
      return ia - ib;
    });
    els.platform.innerHTML = '<option value="">All platforms</option>' + values.map(function (platform) {
      return '<option value="' + window.Az.escapeHtml(platform) + '">' +
        window.Az.escapeHtml(window.Az.platformLabel(platform)) + "</option>";
    }).join("");
    els.platform.value = state.platform;
  }

  function syncUrl() {
    if (!window.history || !window.history.replaceState) return;
    var params = new URLSearchParams();
    if (state.query) params.set("q", state.query);
    if (state.platform) params.set("os", state.platform);
    if (state.kind) params.set("kind", state.kind);
    var query = params.toString();
    window.history.replaceState(null, "", window.location.pathname + (query ? "?" + query : ""));
  }

  function readUrl() {
    var params = new URLSearchParams(window.location.search);
    state.query = params.get("q") || "";
    state.platform = params.get("os") || "";
    state.kind = params.get("kind") || "";
  }

  document.addEventListener("DOMContentLoaded", function () {
    els.feed = document.getElementById("release-feed");
    if (!els.feed) return;
    els.count = document.getElementById("release-count");
    els.more = document.getElementById("release-more");
    els.search = document.getElementById("release-search");
    els.platform = document.getElementById("release-platform");
    els.kind = document.getElementById("release-kind");

    readUrl();

    if (els.search) {
      els.search.value = state.query;
      els.search.addEventListener("input", window.Az.debounce(function () {
        state.query = els.search.value.trim();
        apply();
      }, 180));
    }
    if (els.platform) {
      els.platform.addEventListener("change", function () {
        state.platform = els.platform.value;
        apply();
      });
    }
    if (els.kind) {
      els.kind.value = state.kind;
      els.kind.addEventListener("change", function () {
        state.kind = els.kind.value;
        apply();
      });
    }
    if (els.more) {
      els.more.addEventListener("click", function () {
        state.shown += PAGE_SIZE;
        render();
      });
    }

    window.Az.loadReleases().then(function (items) {
      state.items = items || [];
      fillPlatforms();
      apply();
    }).catch(function (error) {
      els.feed.innerHTML = '<li class="empty">Could not load the release feed: ' +
        window.Az.escapeHtml(error.message) + "</li>";
    });
  });
})();
