// Muestra solo los campos del periodo elegido.
(function () {
  var form = document.querySelector("[data-report-form]");
  if (!form) return;

  function refresh() {
    var checked = form.querySelector("input[name=period]:checked");
    var period = checked ? checked.value : "";
    form.querySelectorAll("[data-period]").forEach(function (box) {
      box.hidden = box.dataset.period !== period;
    });
  }

  form.addEventListener("change", refresh);
  refresh();
})();
