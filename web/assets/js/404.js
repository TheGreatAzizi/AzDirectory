/* AzDirectory - 404 page */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var input = document.getElementById("quick-search");
    if (!input) return;
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        event.preventDefault();
        var query = input.value.trim();
        window.location.href = window.Az.base + "browse.html" + (query ? "?q=" + encodeURIComponent(query) : "");
      }
    });
  });
})();
