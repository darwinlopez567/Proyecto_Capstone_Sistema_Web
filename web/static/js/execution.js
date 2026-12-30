// Mientras la carga se ejecuta, actualiza su avance cada dos segundos.
(function () {
  var box = document.querySelector("[data-execution]");
  if (!box) return;
  var WAIT = 2000;

  function schedule() {
    if (box.querySelector("[data-running]")) setTimeout(refresh, WAIT);
  }

  function refresh() {
    fetch(box.dataset.execution, { headers: { "X-Requested-With": "XMLHttpRequest" } })
      .then(function (response) {
        // La sesión venció: la página lleva al inicio de sesión.
        if (response.redirected) {
          window.location.reload();
          return;
        }
        if (!response.ok) return;
        return response.text().then(function (html) {
          box.innerHTML = html;
          // La pantalla con el resultado completo se pide al servidor.
          if ("reload" in box.dataset && !box.querySelector("[data-running]")) window.location.reload();
        });
      })
      .catch(function () {})
      .then(schedule);
  }

  schedule();
})();
