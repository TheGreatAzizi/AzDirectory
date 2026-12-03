/* AzDirectory - fill the "approx." size placeholders on the API page.

   The numbers are measured from the real files, so the documentation can never
   drift from what the server actually sends. */
(function () {
  "use strict";

  var SIZES = {
    "cat-size": "data/catalog.json",
    "slim-size": "data/catalog.slim.json",
    "list-size": "data/list/os/linux.json"
  };

  function formatSize(bytes) {
    if (!bytes || bytes < 0) return "";
    var mb = bytes / 1048576;
    if (mb >= 1) return mb.toFixed(mb >= 10 ? 0 : 1) + " MB";
    return Math.round(bytes / 1024) + " KB";
  }

  function measure(id) {
    var path = SIZES[id];
    if (!path) return;
    fetch(path, { method: "HEAD", cache: "no-cache" }).then(function (response) {
      var length = Number(response.headers.get("content-length") || 0);
      if (!length) {
        return response.blob().then(function (blob) { return blob.size; });
      }
      return length;
    }).then(function (size) {
      var target = document.getElementById(id);
      if (target && size) target.textContent = formatSize(size);
    }).catch(function () { /* the placeholder simply stays a dash */ });
  }

  document.addEventListener("DOMContentLoaded", function () {
    Object.keys(SIZES).forEach(measure);
  });
})();