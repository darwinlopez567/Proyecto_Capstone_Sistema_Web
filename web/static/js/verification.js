// Pide la verificación del archivo al abrir la carga pendiente y muestra el resultado.
(function () {
  var box = document.querySelector("[data-verification]");
  if (!box) return;
  var wait = box.querySelector("[data-verification-wait]");
  var execute = document.querySelector("[data-execute]");
  var result = box.querySelector("[data-verification-result]");

  // Si hay datos que se van a reemplazar, primero hay que aceptarlo.
  function refreshExecute() {
    if (!execute) return;
    var accept = result.querySelector("[data-accept-replace]");
    execute.disabled = !result.querySelector("[data-can-run]") || Boolean(accept && !accept.checked);
  }

  function verify() {
    wait.hidden = false;
    if (execute) execute.disabled = true;
    result.replaceChildren();
    fetch(box.dataset.verification, { headers: { "X-Requested-With": "XMLHttpRequest" } })
      .then(function (response) {
        // La sesión venció o la carga ya no está pendiente: la página muestra el motivo.
        if (response.redirected || response.status === 404) {
          window.location.reload();
          return "";
        }
        return response.text();
      })
      .then(function (html) {
        wait.hidden = Boolean(html);
        result.innerHTML = html;
        refreshExecute();
      })
      .catch(function () {
        wait.hidden = true;
        result.innerHTML =
          '<div class="alert alert-warning" role="alert"><p>No hay conexión con el sistema.</p>' +
          '<button type="button" class="btn btn-outline btn-sm" data-verification-retry>Reintentar</button></div>';
      });
  }

  result.addEventListener("click", function (event) {
    if (event.target.closest("[data-verification-retry]")) verify();
  });
  result.addEventListener("change", refreshExecute);
  verify();
})();
