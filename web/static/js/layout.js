// Menú lateral en pantallas pequeñas y menú desplegable del usuario.
(function () {
  var app = document.querySelector("[data-app]");
  document.querySelectorAll("[data-sidebar-open]").forEach(function (button) {
    button.addEventListener("click", function () { app.classList.add("sidebar-open"); });
  });
  document.querySelectorAll("[data-sidebar-close]").forEach(function (element) {
    element.addEventListener("click", function () { app.classList.remove("sidebar-open"); });
  });

  document.querySelectorAll("[data-dropdown]").forEach(function (menu) {
    var toggle = menu.querySelector("[data-dropdown-toggle]");
    toggle.addEventListener("click", function (event) {
      event.stopPropagation();
      var open = menu.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open);
    });
    document.addEventListener("click", function (event) {
      if (!menu.contains(event.target)) {
        menu.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      app.classList.remove("sidebar-open");
      document.querySelectorAll("[data-dropdown].is-open").forEach(function (menu) { menu.classList.remove("is-open"); });
    }
  });
})();
