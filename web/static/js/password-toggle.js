// Botón para mostrar u ocultar la contraseña escrita.
document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
  var input = document.getElementById(button.dataset.togglePassword);
  button.addEventListener("click", function () {
    var show = input.type === "password";
    input.type = show ? "text" : "password";
    button.classList.toggle("is-visible", show);
    button.setAttribute("aria-label", show ? "Ocultar contraseña" : "Mostrar contraseña");
    input.focus();
  });
});
