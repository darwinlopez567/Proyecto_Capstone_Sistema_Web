// Declaración de un periodo sin datos: muestra las categorías y los periodos según las plantas elegidas.
(function () {
  var form = document.querySelector("[data-no-data-form]");
  var source = document.getElementById("no-data-options");
  if (!form || !source) return;
  var data = JSON.parse(source.textContent);
  var plants = Array.from(form.querySelectorAll("[name='plants']"));
  var allPlants = form.querySelector("[data-all-plants]");
  var category = form.querySelector("[name='category']");
  var period = form.querySelector("[name='period']");
  var reason = form.querySelector("[name='reason']");
  var note = form.querySelector("[data-not-included]");
  var submit = form.querySelector("[data-submit]");
  var categoryOptions = Array.from(category.options);

  function plantIds() {
    if (plants.length) {
      return plants.filter(function (input) { return input.checked; }).map(function (input) { return input.value; });
    }
    return Array.from(form.querySelectorAll("[data-plant]")).map(function (item) { return item.dataset.plant; });
  }

  function frequencyOf(id) {
    return (data.frequencies[id] || {})[category.value];
  }

  function refreshCategories() {
    var selected = category.value;
    var ids = plantIds();
    category.replaceChildren.apply(category, categoryOptions.filter(function (option) {
      return !option.value || ids.some(function (id) { return (data.frequencies[id] || {})[option.value]; });
    }));
    category.value = selected;
    if (category.selectedIndex === -1) category.value = "";
  }

  function closedUntil() {
    return plantIds().map(function (id) { return (data.closed[id] || {})[category.value] || ""; }).sort().pop() || "";
  }

  function refreshPeriods() {
    var selected = period.value || data.period;
    var frequency = plantIds().map(frequencyOf).find(Boolean);
    var closed = closedUntil();
    var options = (data.periods[frequency] || []).map(function (item) {
      var isClosed = item.start <= closed;
      var option = new Option(item.label + (isClosed ? " (cerrado)" : ""), item.start);
      option.disabled = isClosed;
      return option;
    });
    period.replaceChildren.apply(period, [new Option("Seleccione el periodo", "")].concat(options));
    period.value = selected;
    if (period.selectedIndex === -1) period.value = "";
  }

  function setStep(name, enabled) {
    var step = form.querySelector("[data-step='" + name + "']");
    step.disabled = !enabled;
    step.classList.toggle("is-locked", !enabled);
  }

  function refresh() {
    var ids = plantIds();
    if (allPlants) {
      allPlants.checked = ids.length === plants.length;
      allPlants.indeterminate = ids.length > 0 && ids.length < plants.length;
    }
    var excluded = category.value ? ids.filter(function (id) { return !frequencyOf(id); }) : [];
    note.hidden = !excluded.length;
    note.textContent = "No tienen que entregar esta categoría y no se incluyen: " + excluded.map(function (id) {
      return data.plants[id];
    }).join(", ") + ".";
    period.disabled = !category.value;
    setStep("category", ids.length > 0);
    setStep("reason", ids.length > 0 && !!category.value && !!period.value);
    submit.disabled = !(ids.length && category.value && period.value && reason.value.trim());
  }

  function plantsChanged() {
    refreshCategories();
    refreshPeriods();
    refresh();
  }

  plants.forEach(function (input) { input.addEventListener("change", plantsChanged); });
  if (allPlants) {
    allPlants.addEventListener("change", function () {
      plants.forEach(function (input) { input.checked = allPlants.checked; });
      plantsChanged();
    });
  }
  category.addEventListener("change", function () {
    refreshPeriods();
    refresh();
  });
  period.addEventListener("change", refresh);
  reason.addEventListener("input", refresh);
  plantsChanged();
})();
