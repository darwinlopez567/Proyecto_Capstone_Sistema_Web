// Calendario de entregas: muestra el plazo según la frecuencia elegida en la regla general y en cada planta.
(function () {
  var form = document.querySelector("[data-schedule-form]");
  if (!form) return;
  var general = form.querySelector("section[data-rule]");
  var plants = Array.from(form.querySelectorAll("[data-plant-rule]"));
  var bulk = form.querySelector("[data-bulk-rule]");

  function field(box, name) {
    return box.querySelector("[name$='-" + name + "']");
  }

  function chosenText(select) {
    return select.selectedOptions[0].textContent;
  }

  function showDeadline(box) {
    var frequency = field(box, "frequency").value;
    box.querySelectorAll("[data-deadline]").forEach(function (part) {
      part.hidden = part.dataset.deadline !== frequency;
    });
    return frequency;
  }

  function generalText() {
    var frequency = field(general, "frequency").value;
    if (frequency === "SEMANAL") {
      return "Semanal, hasta el " + chosenText(field(general, "weekday")).toLowerCase() + " " + chosenText(field(general, "week"));
    }
    if (frequency === "MENSUAL") return "Mensual, hasta el día " + field(general, "month_day").value + " del mes siguiente";
    return "Cuando haya datos, sin plazo";
  }

  function refresh() {
    var eventual = showDeadline(general) === "EVENTUAL";
    form.querySelector("[data-general-deadline]").hidden = eventual;
    form.querySelector("[data-eventual-help]").hidden = !eventual;
    plants.forEach(function (row) {
      var frequency = showDeadline(row);
      var texts = { GENERAL: generalText(), EVENTUAL: "Sin plazo", NO_APLICA: "No tiene que entregar" };
      row.querySelector("[data-rule-text]").textContent = texts[frequency] || "";
      row.classList.toggle("is-muted", frequency === "NO_APLICA");
    });
  }

  bulk.addEventListener("change", function () {
    if (!bulk.value) return;
    plants.forEach(function (row) { field(row, "frequency").value = bulk.value; });
    bulk.value = "";
    refresh();
  });
  form.addEventListener("input", refresh);
  form.addEventListener("change", refresh);
  refresh();
})();
