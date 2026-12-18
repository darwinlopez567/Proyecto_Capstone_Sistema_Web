// Muestra solo las categorías que entrega alguna de las plantas marcadas.
(function () {
  var plants = document.querySelector("[data-plants]");
  var box = document.querySelector("[data-categories]");
  var data = document.getElementById("plant-categories");
  if (!plants || !box || !data) return;
  var mapping = JSON.parse(data.textContent);
  var empty = box.querySelector("[data-categories-empty]");

  function refresh() {
    var allowed = [];
    plants.querySelectorAll("input:checked").forEach(function (input) {
      allowed = allowed.concat(mapping[input.value] || []);
    });
    box.querySelectorAll("[data-category]").forEach(function (item) {
      var visible = allowed.indexOf(Number(item.dataset.category)) !== -1;
      item.hidden = !visible;
      if (!visible) item.querySelector("input").checked = false;
    });
    if (empty) empty.hidden = allowed.length > 0;
  }

  plants.addEventListener("change", refresh);
  refresh();
})();
