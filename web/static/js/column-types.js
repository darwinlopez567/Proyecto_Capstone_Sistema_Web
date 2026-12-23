// Marca o desmarca todas las columnas del borrador para cambiarles el tipo a la vez.
(function () {
  var all = document.querySelector("[data-check-all]");
  if (!all) return;
  var boxes = Array.from(document.querySelectorAll("[name='column']"));

  function refresh() {
    var count = boxes.filter(function (box) { return box.checked; }).length;
    all.checked = count === boxes.length;
    all.indeterminate = count > 0 && count < boxes.length;
  }

  all.addEventListener("change", function () {
    boxes.forEach(function (box) { box.checked = all.checked; });
  });
  boxes.forEach(function (box) { box.addEventListener("change", refresh); });
  refresh();
})();
