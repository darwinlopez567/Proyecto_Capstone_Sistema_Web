// Muestra solo las columnas y los parámetros del tipo de regla elegido.
(function () {
  var form = document.querySelector("[data-rule-form]");
  var data = document.getElementById("rule-types");
  if (!form || !data) return;
  var types = JSON.parse(data.textContent);
  var select = form.querySelector("select[name='rule_type']");
  var help = form.querySelector("[data-type-help]");

  function show(elements, visible) {
    elements.forEach(function (element) {
      element.hidden = !visible;
      element.querySelectorAll("input, select, textarea").forEach(function (input) {
        input.disabled = !visible;
      });
    });
  }

  function refresh() {
    var code = select.value;
    var type = types[code];
    var mode = type ? type.columns : null;
    help.textContent = type ? type.help : "";
    form.querySelectorAll("[data-columns]").forEach(function (box) {
      show([box], !!mode && box.dataset.columns.split(" ").indexOf(mode) !== -1);
    });
    form.querySelectorAll("[data-columns-help]").forEach(function (text) {
      text.hidden = text.dataset.columnsHelp !== mode;
    });
    var hasParams = false;
    form.querySelectorAll("[data-params]").forEach(function (box) {
      var visible = box.dataset.params === code;
      hasParams = hasParams || visible;
      show([box], visible);
    });
    form.querySelector("[data-severity-step]").textContent = hasParams ? "4" : "3";
    form.querySelector("[data-message-step]").textContent = hasParams ? "5" : "4";
  }

  // El valor solo hace falta cuando la condición compara contra algo.
  function refreshValues() {
    [["si_condicion", "si_valor"], ["entonces_condicion", "entonces_valor"]].forEach(function (pair) {
      var condition = form.querySelector("[name='condicional__" + pair[0] + "']");
      var value = form.querySelector("[name='condicional__" + pair[1] + "']");
      if (!condition || !value) return;
      var needed = ["vacio", "no_vacio"].indexOf(condition.value) === -1;
      value.closest(".form-group").hidden = !needed;
    });
  }

  // En la lista permitida, las columnas con catálogo muestran sus valores.
  function refreshCatalogs() {
    var checked = Array.prototype.map.call(
      form.querySelectorAll("input[name='columns']:checked"),
      function (input) { return input.value; }
    );
    form.querySelectorAll("[data-catalog-column]").forEach(function (box) {
      box.hidden = checked.indexOf(box.dataset.catalogColumn) === -1;
    });
  }

  select.addEventListener("change", refresh);
  form.addEventListener("change", refreshValues);
  form.addEventListener("change", refreshCatalogs);
  refresh();
  refreshValues();
  refreshCatalogs();
})();
