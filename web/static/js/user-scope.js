// Muestra solo las categorías que entrega la planta seleccionada.
(function () {
  var box = document.querySelector("[data-categories]");
  var data = document.getElementById("plant-categories");
  if (!box || !data) return;
  var mapping = JSON.parse(data.textContent);
  var select = document.getElementById(box.dataset.plantSelect);

  function refresh() {
    var allowed = mapping[select.value] || [];
    box.querySelectorAll("[data-category]").forEach(function (item) {
      var visible = allowed.indexOf(Number(item.dataset.category)) !== -1;
      item.hidden = !visible;
      if (!visible) item.querySelector("input").checked = false;
    });
  }

  select.addEventListener("change", refresh);
  refresh();
})();
