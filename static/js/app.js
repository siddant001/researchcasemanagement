/* Research Case Management — client behaviours (CSP-safe: no eval, no inline handlers) */
(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") { fn(); }
    else { document.addEventListener("DOMContentLoaded", fn); }
  }

  ready(function () {
    // ---- Bulk selection bar -------------------------------------------
    var selectAll = document.querySelector("[data-select-all]");
    var bar = document.querySelector("[data-bulk-bar]");
    var countEl = document.querySelector("[data-bulk-count]");
    var selectedInput = document.querySelector("[data-bulk-selected]");
    var checks = Array.prototype.slice.call(document.querySelectorAll(".bulk-check"));

    function selectedIds() {
      return checks.filter(function (c) { return c.checked; }).map(function (c) { return c.value; });
    }
    function refreshBulkBar() {
      var ids = selectedIds();
      if (countEl) { countEl.textContent = String(ids.length); }
      if (selectedInput) { selectedInput.value = ids.join(","); }
      if (bar) { bar.hidden = ids.length === 0; }
      if (selectAll) { selectAll.checked = ids.length > 0 && ids.length === checks.length; }
    }
    if (selectAll) {
      selectAll.addEventListener("change", function () {
        checks.forEach(function (c) { c.checked = selectAll.checked; });
        refreshBulkBar();
      });
    }
    checks.forEach(function (c) { c.addEventListener("change", refreshBulkBar); });

    // ---- Print button on the report page ------------------------------
    var printButton = document.getElementById("print-button");
    if (printButton) {
      printButton.addEventListener("click", function () { window.print(); });
    }

    // ---- Auto-dismiss alert stack after 6s -----------------------------
    Array.prototype.slice.call(document.querySelectorAll(".alert-dismissible")).forEach(function (el) {
      setTimeout(function () {
        if (window.bootstrap && bootstrap.Alert) {
          var instance = bootstrap.Alert.getOrCreateInstance(el);
          instance.close();
        }
      }, 6000);
    });
  });

  // ---- Alpine (CSP build) components -----------------------------------
  // Registered before Alpine boots (app.js loads before the CSP build).
  document.addEventListener("alpine:init", function () {
    if (!window.Alpine) { return; }
    window.Alpine.data("filterPanel", function () {
      return {
        open: false,
        toggle: function () { this.open = !this.open; },
        close: function () { this.open = false; }
      };
    });
  });
})();
