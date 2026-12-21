// Formulario de carga: habilita los pasos en orden y llena las fechas del periodo.
(function () {
  var form = document.querySelector("[data-upload-form]");
  var source = document.getElementById("upload-data");
  if (!form || !source) return;
  var data = JSON.parse(source.textContent);
  var plant = form.querySelector("[name='plant']");
  var category = form.querySelector("[name='category']");
  var period = form.querySelector("[data-period-select]");
  var start = form.querySelector("[name='start']");
  var end = form.querySelector("[name='end']");
  var file = form.querySelector("[name='file']");
  var zone = form.querySelector("[data-drop-zone]");
  var fileName = form.querySelector("[data-file-name]");
  var fileError = form.querySelector("[data-file-error]");
  var frequency = form.querySelector("[data-frequency]");
  var submit = form.querySelector("[data-submit]");
  var emptyText = fileName.textContent;
  var categoryOptions = Array.from(category.options);

  function isHistoric() {
    var mode = form.querySelector("[name='mode']:checked");
    return !!mode && mode.value === "historico";
  }

  function plantIds() {
    if (plant) return plant.value ? [plant.value] : [];
    return Array.from(form.querySelectorAll("[data-plant]")).map(function (item) {
      return item.dataset.plant;
    });
  }

  function refreshCategories() {
    var allowed = [];
    plantIds().forEach(function (id) {
      allowed = allowed.concat(data.categories_by_plant[id] || []);
    });
    var selected = category.value;
    category.replaceChildren.apply(category, categoryOptions.filter(function (option) {
      return !option.value || allowed.indexOf(Number(option.value)) !== -1;
    }));
    category.value = selected;
    if (category.selectedIndex === -1) category.value = "";
  }

  function matchPeriod() {
    var options = Array.from(period.options);
    var match = options.find(function (option) {
      return option.dataset.start === start.value && option.dataset.end === end.value;
    });
    period.value = match ? match.value : "";
  }

  function refreshPeriods(keepDates) {
    var info = data.categories[category.value];
    var options = info ? data.periods[info.frequency] : [];
    period.replaceChildren(new Option("Otras fechas", ""));
    options.forEach(function (item, index) {
      var option = new Option(item.label, String(index));
      option.dataset.start = item.start;
      option.dataset.end = item.end;
      period.add(option);
    });
    form.querySelector("[data-period-group]").hidden = !options.length;
    if (!keepDates) {
      start.value = options.length ? options[0].start : "";
      end.value = options.length ? options[0].end : "";
    }
    matchPeriod();
  }

  function setStep(name, enabled) {
    var step = form.querySelector("[data-step='" + name + "']");
    step.disabled = !enabled;
    step.classList.toggle("is-locked", !enabled);
  }

  function refresh() {
    var info = data.categories[category.value];
    var hasPlant = plantIds().length > 0;
    var hasCategory = hasPlant && !!info && info.ready;
    var hasDates = isHistoric() || (start.value && end.value && start.value <= end.value);
    form.querySelector("[data-not-ready]").hidden = !info || info.ready;
    frequency.hidden = !info;
    frequency.textContent = info ? "Entrega " + info.frequency_label + "." : "";
    form.querySelector("[data-range]").hidden = isHistoric();
    setStep("category", hasPlant);
    setStep("period", hasCategory);
    setStep("file", hasCategory && hasDates);
    submit.disabled = !(hasCategory && hasDates && file.files.length && fileError.hidden);
  }

  function checkFile() {
    var chosen = file.files[0];
    var maxMb = Number(form.dataset.maxMb);
    var problem = "";
    if (chosen && !/\.(xlsx|xlsm)$/i.test(chosen.name)) {
      problem = "Suba un Excel .xlsx o .xlsm (los .xls antiguos no se pueden leer).";
    } else if (chosen && chosen.size > maxMb * 1024 * 1024) {
      problem = "El archivo supera los " + maxMb + " MB.";
    }
    fileName.textContent = chosen ? chosen.name : emptyText;
    fileError.textContent = problem;
    fileError.hidden = !problem;
    zone.classList.toggle("has-file", !!chosen && !problem);
    refresh();
  }

  if (plant) {
    plant.addEventListener("change", function () {
      var before = category.value;
      refreshCategories();
      if (category.value !== before) refreshPeriods();
      refresh();
    });
  }
  category.addEventListener("change", function () {
    refreshPeriods();
    refresh();
  });
  period.addEventListener("change", function () {
    var option = period.selectedOptions[0];
    start.value = option.dataset.start || "";
    end.value = option.dataset.end || "";
    refresh();
  });
  [start, end].forEach(function (input) {
    input.addEventListener("input", function () {
      matchPeriod();
      refresh();
    });
  });
  form.querySelectorAll("[name='mode']").forEach(function (input) {
    input.addEventListener("change", refresh);
  });
  file.addEventListener("change", checkFile);

  ["dragover", "dragleave", "drop"].forEach(function (name) {
    zone.addEventListener(name, function (event) {
      event.preventDefault();
      zone.classList.toggle("is-over", name === "dragover" && !file.matches(":disabled"));
      if (name === "drop" && !file.matches(":disabled") && event.dataTransfer.files.length) {
        file.files = event.dataTransfer.files;
        checkFile();
      }
    });
  });

  refreshCategories();
  refreshPeriods(!!(start.value || end.value));
  refresh();
})();
