// Pide confirmación antes de enviar los formularios marcados con data-confirm.
(function () {
  var modal = document.getElementById("confirm-modal");
  if (!modal) return;
  var text = modal.querySelector("[data-confirm-text]");
  var pending = null;

  function close() {
    modal.hidden = true;
    pending = null;
  }

  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (form.dataset.confirmed) return;
      event.preventDefault();
      pending = form;
      text.textContent = form.dataset.confirm;
      modal.hidden = false;
      modal.querySelector("[data-confirm-accept]").focus();
    });
  });

  modal.querySelector("[data-confirm-cancel]").addEventListener("click", close);
  modal.querySelector("[data-confirm-accept]").addEventListener("click", function () {
    if (!pending) return;
    pending.dataset.confirmed = "1";
    pending.submit();
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !modal.hidden) close();
  });
})();
