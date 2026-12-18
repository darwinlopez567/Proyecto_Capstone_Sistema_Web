// Muestra mínimo y máximo o el valor esperado según el tipo de límite.
(function () {
  var form = document.querySelector("[data-limit-form]");
  if (!form) return;

  function refresh() {
    var checked = form.querySelector("input[name='kind']:checked");
    var kind = checked ? checked.value : "numero";
    form.querySelectorAll("[data-kind]").forEach(function (box) {
      box.hidden = box.dataset.kind !== kind;
    });
  }

  form.querySelectorAll("input[name='kind']").forEach(function (input) {
    input.addEventListener("change", refresh);
  });
  refresh();
})();
