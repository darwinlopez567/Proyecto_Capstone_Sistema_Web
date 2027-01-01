// Solicitud de reapertura: muestra las categorías y los periodos cerrados de la planta elegida.
(function () {
  var form = document.querySelector("[data-reopening-form]");
  var source = document.getElementById("reopening-options");
  if (!form || !source) return;
  var data = JSON.parse(source.textContent);
  var plant = form.querySelector("[name='plant']");
  var category = form.querySelector("[name='category']");
  var period = form.querySelector("[name='period']");
  var reason = form.querySelector("[name='reason']");
  var submit = form.querySelector("[data-submit]");
  var categoryOptions = Array.from(category.options);

  function fill(select, options, selected) {
    select.replaceChildren.apply(select, options);
    select.value = selected;
    if (select.selectedIndex === -1) select.value = "";
  }

  function refresh() {
    var categories = data.available[plant.value] || {};
    fill(category, categoryOptions.filter(function (option) {
      return !option.value || categories[option.value];
    }), category.value);
    var periods = (categories[category.value] || []).map(function (item) {
      return new Option(item.label, item.start);
    });
    fill(period, [new Option("Seleccione el periodo", "")].concat(periods), period.value || data.period);
    category.disabled = !plant.value;
    period.disabled = !category.value;
    submit.disabled = !(plant.value && category.value && period.value && reason.value.trim());
  }

  form.addEventListener("change", refresh);
  reason.addEventListener("input", refresh);
  refresh();
})();
