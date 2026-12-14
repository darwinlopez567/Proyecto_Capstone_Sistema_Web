// Aviso y cierre de sesión por inactividad. La actividad del usuario renueva
// la sesión en el servidor como máximo una vez por minuto.
(function () {
  var body = document.body;
  var timeout = parseInt(body.dataset.sessionTimeout, 10);
  var warning = parseInt(body.dataset.sessionWarning, 10);
  if (!timeout) { return; }

  var modal = document.getElementById("session-modal");
  var countdown = modal.querySelector("[data-session-countdown]");
  var logoutForm = document.getElementById("session-logout-form");
  var csrf = logoutForm.querySelector("input[name=csrfmiddlewaretoken]").value;
  var lastServerContact = Date.now();
  var lastActivity = Date.now();
  var timer = null;

  function format(seconds) {
    var minutes = Math.floor(seconds / 60);
    var rest = seconds % 60;
    return minutes + ":" + (rest < 10 ? "0" : "") + rest;
  }

  function keepAlive() {
    lastServerContact = Date.now();
    return fetch(body.dataset.keepaliveUrl, {
      method: "POST",
      headers: { "X-CSRFToken": csrf },
      credentials: "same-origin"
    });
  }

  function logout(reason) {
    logoutForm.querySelector("input[name=motivo]").value = reason;
    logoutForm.submit();
  }

  function tick() {
    var idle = Math.floor((Date.now() - lastServerContact) / 1000);
    var left = timeout - idle;
    if (left <= 0) {
      clearInterval(timer);
      logout("inactividad");
    } else if (left <= warning) {
      countdown.textContent = format(left);
      modal.hidden = false;
    } else if (!modal.hidden) {
      modal.hidden = true;
    }
  }

  ["click", "keydown", "scroll", "mousemove", "touchstart"].forEach(function (name) {
    document.addEventListener(name, function () {
      lastActivity = Date.now();
      if (modal.hidden && lastActivity - lastServerContact > 60000) { keepAlive(); }
    }, { passive: true });
  });

  modal.querySelector("[data-session-continue]").addEventListener("click", function () {
    keepAlive().then(function () { modal.hidden = true; });
  });
  modal.querySelector("[data-session-logout]").addEventListener("click", function () { logout(""); });

  timer = setInterval(tick, 1000);
})();
