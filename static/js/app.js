/* Research Case Management — client behaviours (CSP-safe: no eval, no inline handlers) */
(function () {
  "use strict";

  function ready(fn) {
    if (document.readyState !== "loading") { fn(); }
    else { document.addEventListener("DOMContentLoaded", fn); }
  }

  ready(function () {
    // ---- Bulk selection bar -------------------------------------------
    // Delegated + re-queried on every event: HTMX replaces the table (and the
    // bar itself) on every search/filter/pagination swap, so element references
    // captured at load time would go stale after the first swap.
    function refreshBulkBar() {
      var bar = document.querySelector("[data-bulk-bar]");
      if (!bar) { return; }
      var checks = Array.prototype.slice.call(document.querySelectorAll(".bulk-check"));
      var ids = checks.filter(function (c) { return c.checked; }).map(function (c) { return c.value; });
      var countEl = document.querySelector("[data-bulk-count]");
      var selectedInput = document.querySelector("[data-bulk-selected]");
      var selectAll = document.querySelector("[data-select-all]");
      if (countEl) { countEl.textContent = String(ids.length); }
      if (selectedInput) { selectedInput.value = ids.join(","); }
      bar.hidden = ids.length === 0;
      if (selectAll) { selectAll.checked = ids.length > 0 && ids.length === checks.length; }
    }

    document.addEventListener("change", function (evt) {
      var t = evt.target;
      if (!t) { return; }
      if (t.matches && t.matches(".bulk-check")) {
        refreshBulkBar();
      } else if (t.matches && t.matches("[data-select-all]")) {
        document.querySelectorAll(".bulk-check").forEach(function (c) { c.checked = t.checked; });
        refreshBulkBar();
      }
    });

    // ---- Workspace one-pane navigation (Phase 3 fix #4) ----------------
    // Below 768 px the CSS shows one pane at a time, driven by a `has-detail`
    // class on #workspace: list is home; opening a case shows the detail
    // full-screen; the drawer holds collections. Works with HTMX history
    // (hx-push-url) so the browser back button restores the list.
    var detailPushed = false;

    function syncWorkspaceState() {
      var ws = document.getElementById("workspace");
      var rp = document.getElementById("right-pane");
      if (!ws || !rp) { return; }
      var has = !!rp.querySelector(".detail-inner");
      ws.classList.toggle("has-detail", has);
      document.body.classList.toggle("mobile-detail", has);
    }

    // ---- Mobile filter sheet (Phase 4 #13) ------------------------------
    // With active filters the server renders #filters-panel already open; as a
    // fixed bottom sheet that would cover the list after every search/HTMX
    // swap, so below 768 we start closed — the Filters button opens the sheet.
    function collapseFiltersOnMobile() {
      if (window.innerWidth >= 768) { return; }
      var panel = document.getElementById("filters-panel");
      if (panel && panel.classList.contains("show")) {
        panel.classList.remove("show");
      }
    }
    collapseFiltersOnMobile();

    document.addEventListener("htmx:afterSwap", function (evt) {
      collapseFiltersOnMobile();
      var t = evt.target;
      if (t && t.id === "right-pane" && t.querySelector(".detail-inner")) {
        detailPushed = true;
        syncWorkspaceState();
        if (window.innerWidth < 768) { window.scrollTo(0, 0); }
      }
    });

    document.addEventListener("htmx:historyRestore", function () {
      detailPushed = false;
      syncWorkspaceState();
    });

    // ---- Mobile back button in the detail pane (fix #4) ----------------
    document.addEventListener("click", function (evt) {
      var btn = evt.target.closest ? evt.target.closest("[data-detail-back]") : null;
      if (!btn) { return; }
      if (detailPushed && window.history.length > 1) {
        window.history.back();   // htmx pushed /cases/<id>/detail/ — return to the cached list
      } else {
        window.location.href = btn.getAttribute("data-fallback") || "/";
      }
    });

    // ---- Collections drawer: close it after picking a filter/link ------
    document.addEventListener("click", function (evt) {
      var drawer = document.getElementById("collections-drawer");
      if (!drawer || !evt.target.closest || !evt.target.closest("#collections-drawer a")) { return; }
      if (window.bootstrap && window.bootstrap.Offcanvas) {
        window.bootstrap.Offcanvas.getOrCreateInstance(drawer).hide();
      }
    });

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
