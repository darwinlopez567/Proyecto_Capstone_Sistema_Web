// Ventana con el resultado de la conexión de las columnas con la tabla SQL.
(function () {
  var modal = document.getElementById("sql-modal");
  if (!modal) return;
  function close() {
    modal.hidden = true;
  }
  modal.querySelectorAll("[data-sql-close]").forEach(function (button) {
    button.addEventListener("click", close);
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") close();
  });
  modal.querySelector("[data-sql-close]").focus();
})();
