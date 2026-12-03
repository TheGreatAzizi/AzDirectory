/* AzDirectory - English UI strings.
   The site is published in English only, so this is a plain lookup table. */
(function () {
  "use strict";

  var STRINGS = {
    browse: "Browse",
    releases_nav: "Releases",
    latest_releases: "Latest releases",
    latest_lead: "The newest version of every catalogued project, newest first.",
    all_releases: "All releases",
    stats: "Stats",
    about: "About",
    api: "API",
    contribute: "Contribute",
    policy: "Policy",
    explore: "Explore",
    project: "Project",
    data: "Data",
    menu: "Menu",
    search: "Search",
    search_placeholder: "Search applications, formats, platforms...",
    loading: "Loading the catalogue...",
    load_more: "Load more",
    no_results: "Nothing found. Try fewer words or remove a filter.",
    applications: "applications",
    releases: "releases",
    binary_files: "binary files",
    downloads: "Downloads",
    latest_assets: "Latest release assets",
    release_history: "Release history",
    downloads_heading: "Downloads",
    about_project: "About this application",
    browse_by_os: "By operating system",
    browse_by_format: "By file format",
    browse_by_category: "By category",
    popular: "Most popular",
    os_lead: "Every application is filed under the operating system its release files target.",
    format_lead: "EXE and MSI for Windows, AppImage, DEB and RPM for Linux, DMG and PKG for macOS, APK for Android.",
    category_lead: "Developer tools, games, productivity, security, servers and more.",
    filters: "Filters",
    random_app: "Random application",
    export_csv: "Export CSV",
    search_releases: "Search applications or version tags...",
    subscribe_atom: "Subscribe with Atom",
    feed_note: "one entry per release, no account required",
    all_releases_nav: "All releases",
    load_more_releases: "Load more releases",
    popular_lead: "The most starred projects in the catalogue.",
    all_platforms: "All platforms",
    all_formats: "All formats",
    all_categories: "All categories",
    filter_os: "Operating system",
    filter_format: "File format",
    filter_category: "Category",
    filter_arch: "Architecture",
    filter_language: "Language",
    filter_license: "Licence",
    sort_by: "Sort by",
    sort_relevance: "Best match",
    sort_stars: "Most stars",
    sort_updated: "Recently updated",
    sort_downloads: "Most downloads",
    sort_name: "Name (A-Z)",
    results: "results",
    result_one: "result",
    no_description: "No description provided.",
    archived: "archived",
    theme: "Toggle colour theme",
    reset_filters: "Reset filters",
    platform_windows: "Windows",
    platform_linux: "Linux",
    platform_macos: "macOS",
    platform_android: "Android",
    platform_ios: "iOS",
    platform_bsd: "BSD",
    platform_solaris: "Solaris",
    platform_java: "Java",
    platform_web: "Web / WASM",
    platform_source: "Source code",
    platform_any: "Any / portable",
    hero_kicker: "An index of GitHub Releases",
    hero_title: "Every application published on GitHub, filed by OS and format",
    hero_lead: "AzDirectory reads the release pages of thousands of GitHub projects and classifies every file by operating system, architecture and package format - EXE, MSI, AppImage, DEB, RPM, DMG, PKG, APK and more. Bootable installation media, such as an Ubuntu, Armbian or CoreELEC image, is catalogued too.",
    hero_cta: "Browse the index",
    hero_hint: "Press / to jump to the search field",
    stat_apps: "indexed applications",
    stat_systems: "operating systems indexed",
    stat_formats: "file formats",
    stat_downloads: "recorded downloads",
    panel_label: "Catalogue snapshot",
    panel_note: "Refreshed weekly from the GitHub Releases API."
  };

  function translate(key) {
    return Object.prototype.hasOwnProperty.call(STRINGS, key) ? STRINGS[key] : key;
  }

  function apply(root) {
    var scope = root || document;
    scope.querySelectorAll("[data-i18n]").forEach(function (node) {
      node.textContent = translate(node.getAttribute("data-i18n"));
    });
    scope.querySelectorAll("[data-i18n-attr]").forEach(function (node) {
      node.getAttribute("data-i18n-attr").split(",").forEach(function (pair) {
        var parts = pair.split(":");
        if (parts.length === 2) node.setAttribute(parts[0].trim(), translate(parts[1].trim()));
      });
    });
    scope.querySelectorAll("[data-i18n-placeholder]").forEach(function (node) {
      node.setAttribute("placeholder", translate(node.getAttribute("data-i18n-placeholder")));
    });
  }

  window.AzI18n = { t: translate, apply: apply, language: "en" };

  document.addEventListener("DOMContentLoaded", function () {
    apply(document);
  });
})();
