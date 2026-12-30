// Reproceso: muestra las versiones de reglas de la categoría elegida y cuántos datos se revisarán.
(function () {
  var form = document.querySelector("[data-reprocess-form]");
  var source = document.getElementById("reprocess-options");
  if (!form || !source) return;
  var data = JSON.parse(source.textContent);
  var category = form.querySelector("[name='category']");
  var version = form.querySelector("[name='version']");
  var summary = form.querySelector("[data-summary]");
  var submit = form.querySelector("button[type='submit']");
  var help = summary.textContent;

  function count(total, one, many) {
    return total.toLocaleString("es-EC") + " " + (total === 1 ? one : many);
  }

  function versionOption(item) {
    var text = "Versión " + item.number + (item.current ? " (vigente)" : "") + ", " + item.published;
    return new Option(item.notes ? text + " · " + item.notes : text, item.id);
  }

  function refreshVersions() {
    var found = data[category.value];
    var versions = found ? found.versions : [];
    var current = versions.find(function (item) { return item.current; });
    var selected = version.value;
    version.replaceChildren.apply(
      version, [new Option("Seleccione una versión", "")].concat(versions.map(versionOption))
    );
    version.value = selected;
    if (version.selectedIndex < 1) version.value = current ? current.id : "";
    version.disabled = !found;
    summary.textContent = found
      ? "Se revisarán " + count(found.rows, "fila guardada", "filas guardadas") + " de " +
        count(found.plants, "planta", "plantas") + " (" + count(found.loads, "carga", "cargas") + ")."
      : help;
    refreshSubmit();
  }

  function refreshSubmit() {
    submit.disabled = !(category.value && version.value);
  }

  category.addEventListener("change", refreshVersions);
  version.addEventListener("change", refreshSubmit);
  refreshVersions();
})();
