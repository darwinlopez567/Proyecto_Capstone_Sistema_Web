// Evita el doble envío: deshabilita el botón y muestra el indicador de carga.
document.querySelectorAll("form[data-loading-form]").forEach(function (form) {
  form.addEventListener("submit", function () {
    var button = form.querySelector("button[type=submit]");
    if (button) {
      button.disabled = true;
      button.classList.add("is-loading");
    }
  });
});
