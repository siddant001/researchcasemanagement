/* Dashboard charts — reads server-computed aggregates from #dashboard-data. */
(function () {
  "use strict";

  var PALETTE = ["#14b8a6", "#6366f1", "#f59e0b", "#ef4444", "#10b981",
                 "#8b5cf6", "#0ea5e9", "#f97316", "#ec4899", "#84cc16",
                 "#06b6d4", "#a855f7", "#fb7185", "#22c55e", "#eab308"];

  function ready(fn) {
    if (document.readyState !== "loading") { fn(); }
    else { document.addEventListener("DOMContentLoaded", fn); }
  }

  function labelsAndValues(rows) {
    var labels = rows.map(function (r) { return r[0]; });
    var values = rows.map(function (r) { return r[1]; });
    return { labels: labels, values: values };
  }

  function baseOptions(yGrid) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false } },
        y: {
          beginAtZero: true,
          ticks: { precision: 0 },
          grid: { display: !!yGrid }
        }
      }
    };
  }

  ready(function () {
    var holder = document.getElementById("dashboard-data");
    if (!holder || typeof window.Chart === "undefined") { return; }
    var data = JSON.parse(holder.textContent);

    function makeChart(canvasId, rows, type, options) {
      var canvas = document.getElementById(canvasId);
      if (!canvas) { return; }
      var d = labelsAndValues(rows);
      // eslint-disable-next-line no-new
      new window.Chart(canvas, {
        type: type,
        data: {
          labels: d.labels,
          datasets: [{
            label: "Records",
            data: d.values,
            backgroundColor: type === "line" ? "rgba(20,184,166,0.15)" : PALETTE.slice(0, d.values.length),
            borderColor: type === "line" ? "#14b8a6" : undefined,
            fill: type === "line",
            tension: 0.35,
            borderWidth: type === "line" ? 2 : undefined
          }]
        },
        options: options || baseOptions(true)
      });
    }

    makeChart("chart-themes", data.themes || [], "bar", baseOptions(true));
    makeChart("chart-constructs", data.constructs || [], "bar", {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true, ticks: { precision: 0 } }, y: { grid: { display: false } } }
    });
    makeChart("chart-status", data.status || [], "doughnut", {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "right", labels: { boxWidth: 12, font: { size: 11 } } }
      }
    });
    makeChart("chart-months", data.months || [], "line", baseOptions(true));
  });
})();
