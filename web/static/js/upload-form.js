// Formulario de carga: habilita los pasos en orden y llena las fechas del periodo.
(function () {
  var form = document.querySelector("[data-upload-form]");
  var source = document.getElementById("upload-data");
  if (!form || !source) return;
  var data = JSON.parse(source.textContent);
  var closing = window.closedPeriods(data);
  var plants = Array.from(form.querySelectorAll("[name='plants']"));
  var allPlants = form.querySelector("[data-all-plants]");
  var category = form.querySelector("[name='category']");
  var addRange = form.querySelector("[data-range-add]");
  var historicOption = form.querySelector("[data-historic-option]");
  var historicLeft = form.querySelector("[data-historic-left]");
  var file = form.querySelector("[name='file']");
  var zone = form.querySelector("[data-drop-zone]");
  var fileName = form.querySelector("[data-file-name]");
  var fileError = form.querySelector("[data-file-error]");
  var frequency = form.querySelector("[data-frequency]");
  var submit = form.querySelector("[data-submit]");
  var emptyText = fileName.textContent;
  var categoryOptions = Array.from(category.options);
  var shownPeriods = "";

  var rows = Array.from(form.querySelectorAll("[data-range-row]")).map(function (box) {
    return {
      box: box,
      head: box.querySelector("[data-range-head]"),
      period: box.querySelector("[data-period-select]"),
      start: box.querySelector("[name$='-start']"),
      end: box.querySelector("[name$='-end']"),
      error: box.querySelector("[data-range-error]"),
    };
  });
  var visibleRanges = Math.max(2, rows.filter(function (row) { return row.start.value || row.end.value; }).length);

  function mode() {
    return form.querySelector("[name='mode']:checked").value;
  }

  function plantIds() {
    if (plants.length) {
      return plants.filter(function (input) { return input.checked; }).map(function (input) { return input.value; });
    }
    return Array.from(form.querySelectorAll("[data-plant]")).map(function (item) {
      return item.dataset.plant;
    });
  }

  function frequencyOf(id) {
    return data.frequencies[id][category.value];
  }

  function delivers(id) {
    return !!frequencyOf(id);
  }

  // Las plantas elegidas pueden entregar la misma categoría con distinta frecuencia.
  function chosenFrequencies() {
    return Array.from(new Set(plantIds().map(frequencyOf).filter(Boolean)));
  }

  function frequencyText() {
    var found = chosenFrequencies();
    if (found.length === 1) return "Entrega " + data.frequency_labels[found[0]] + ".";
    return "Entrega según la planta: " + found.map(function (name) {
      var names = plantIds().filter(function (id) { return frequencyOf(id) === name; });
      return data.frequency_labels[name] + " (" + names.map(function (id) { return data.plants[id]; }).join(", ") + ")";
    }).join("; ") + ".";
  }

  // Última fecha cerrada entre las plantas elegidas; vacío si no hay ninguna.
  function closedUntil() {
    return plantIds().filter(delivers).map(function (id) { return closing.until(id, category.value); }).sort().pop() || "";
  }

  function closedText() {
    var reopened = [];
    plantIds().filter(delivers).forEach(function (id) {
      closing.windows(id, category.value).forEach(function (item) {
        var text = data.plants[id] + " del " + shortDate(item.start) + " al " + shortDate(item.end);
        if (reopened.indexOf(text) === -1) reopened.push(text);
      });
    });
    return "Los datos hasta el " + shortDate(closedUntil()) + " ya están cerrados. " +
      (reopened.length ? "Solo está reabierto: " + reopened.join(", ") + ". " : "") +
      "Pida la reapertura en «Monitoreo y alertas», pestaña «Pedir reapertura».";
  }

  function shortDate(day) {
    return day.split("-").reverse().join("/");
  }

  function periodsKey() {
    var windows = plantIds().map(function (id) { return closing.windows(id, category.value); });
    return category.value + chosenFrequencies().join() + closedUntil() + JSON.stringify(windows.filter(function (items) { return items.length; }));
  }

  function refreshPlants() {
    if (!allPlants) return;
    var count = plantIds().length;
    allPlants.checked = count === plants.length;
    allPlants.indeterminate = count > 0 && count < plants.length;
    form.querySelector("[data-plants-count]").textContent = count + " de " + plants.length + " marcadas";
    var note = form.querySelector("[data-not-delivered]");
    var missing = category.value ? plantIds().filter(function (id) { return !delivers(id); }) : [];
    note.hidden = !missing.length;
    note.textContent = "No entregan esta categoría y no se incluyen: " + missing.map(function (id) {
      return data.plants[id];
    }).join(", ") + ".";
  }

  function refreshCategories() {
    var allowed = [];
    plantIds().forEach(function (id) {
      allowed = allowed.concat(Object.keys(data.frequencies[id]));
    });
    var selected = category.value;
    category.replaceChildren.apply(category, categoryOptions.filter(function (option) {
      return !option.value || allowed.indexOf(option.value) !== -1;
    }));
    category.value = selected;
    if (category.selectedIndex === -1) category.value = "";
  }

  function matchPeriod(row) {
    var match = Array.from(row.period.options).find(function (option) {
      return option.dataset.start === row.start.value && option.dataset.end === row.end.value;
    });
    row.period.value = match ? match.value : "";
  }

  function refreshPeriods(keepDates) {
    var ids = plantIds().filter(delivers);
    shownPeriods = periodsKey();
    var options = chosenFrequencies().reduce(function (all, name) { return all.concat(data.periods[name]); }, []);
    rows.forEach(function (row, position) {
      row.period.replaceChildren(new Option("Otras fechas", ""));
      options.forEach(function (item, index) {
        var shown = closing.label(item, ids, category.value);
        var option = new Option(shown.text, String(index));
        option.disabled = shown.closed;
        option.dataset.start = item.start;
        option.dataset.end = item.end;
        row.period.add(option);
      });
      row.box.querySelector("[data-period-group]").hidden = !options.length;
      if (!keepDates) {
        var first = position === 0 && options.length;
        row.start.value = first ? options[0].start : "";
        row.end.value = first ? options[0].end : "";
      }
      matchPeriod(row);
    });
  }

  function lastAllowedDay(start, months) {
    var parts = start.split("-").map(Number);
    var day = new Date(Date.UTC(parts[0], parts[1] - 1 + months, parts[2]));
    // Si el mes final es más corto, se toma su último día.
    var overflow = day.getUTCDate() !== parts[2];
    day.setUTCDate(overflow ? 0 : day.getUTCDate() - 1);
    return day.toISOString().slice(0, 10);
  }

  function rangeProblem(row, previous) {
    var months = Number(form.dataset.maxMonths);
    if (!row.start.value || !row.end.value) return "";
    if (row.start.value > row.end.value) return "La fecha final no puede ser anterior a la inicial.";
    var isClosed = plantIds().filter(delivers).some(function (id) {
      return closing.isClosed(id, category.value, row.start.value, row.end.value);
    });
    if (isClosed) return closedText();
    if (months && row.end.value > lastAllowedDay(row.start.value, months)) {
      return "El rango no puede pasar de " + months + " meses.";
    }
    var overlaps = previous.some(function (other) {
      return other.start.value && other.end.value &&
        row.start.value <= other.end.value && other.start.value <= row.end.value;
    });
    return overlaps ? "Este rango repite fechas de otro." : "";
  }

  function refreshRanges() {
    var several = mode() === "rangos";
    var count = several ? Math.min(visibleRanges, rows.length) : 1;
    var valid = true;
    form.querySelector("[data-ranges]").hidden = mode() === "historico";
    addRange.hidden = !several || count >= rows.length;
    rows.forEach(function (row, index) {
      var shown = index < count;
      row.box.hidden = !shown;
      row.head.hidden = !several;
      row.start.disabled = row.end.disabled = !shown;
      if (!shown) return;
      var problem = rangeProblem(row, rows.slice(0, index));
      row.error.textContent = problem;
      row.error.hidden = !problem;
      var empty = !row.start.value && !row.end.value;
      if (problem || (empty ? index === 0 : !row.start.value || !row.end.value)) valid = false;
    });
    return mode() === "historico" || valid;
  }

  function refreshHistoric() {
    var left = plantIds().filter(delivers).map(function (id) {
      return data.historic_left[id][category.value];
    });
    var limited = data.max_historic !== null && left.length > 0;
    var lowest = limited ? Math.min.apply(null, left) : null;
    var input = historicOption.querySelector("input");
    historicLeft.hidden = !limited;
    historicLeft.textContent = lowest === 0
      ? "Ya usó sus " + data.max_historic + " cargas históricas de esta categoría. Pida al administrador otra carga."
      : "Disponibles: " + lowest + " de " + data.max_historic + " en esta categoría.";
    input.disabled = lowest === 0;
    historicOption.classList.toggle("is-locked", lowest === 0);
    if (input.disabled && input.checked) form.querySelector("[name='mode'][value='rango']").checked = true;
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
    refreshPlants();
    refreshHistoric();
    var hasDates = refreshRanges();
    form.querySelector("[data-not-ready]").hidden = !info || info.ready;
    frequency.hidden = !info;
    frequency.textContent = info ? frequencyText() : "";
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

  function plantsChanged() {
    refreshCategories();
    if (periodsKey() !== shownPeriods) refreshPeriods();
    refresh();
  }
  plants.forEach(function (input) {
    input.addEventListener("change", plantsChanged);
  });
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
  rows.forEach(function (row) {
    row.period.addEventListener("change", function () {
      var option = row.period.selectedOptions[0];
      row.start.value = option.dataset.start || "";
      row.end.value = option.dataset.end || "";
      refresh();
    });
    [row.start, row.end].forEach(function (input) {
      input.addEventListener("input", function () {
        matchPeriod(row);
        refresh();
      });
    });
  });
  addRange.addEventListener("click", function () {
    visibleRanges += 1;
    refresh();
  });
  form.querySelectorAll("[data-range-remove]").forEach(function (button) {
    button.addEventListener("click", function () {
      var index = rows.findIndex(function (row) { return row.box.contains(button); });
      for (; index < rows.length - 1; index += 1) {
        rows[index].start.value = rows[index + 1].start.value;
        rows[index].end.value = rows[index + 1].end.value;
        matchPeriod(rows[index]);
      }
      rows[index].start.value = rows[index].end.value = "";
      matchPeriod(rows[index]);
      visibleRanges -= 1;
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
  refreshPeriods(rows.some(function (row) { return row.start.value || row.end.value; }));
  refresh();
})();
