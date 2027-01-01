// Al cambiar un filtro se actualiza la página sin perder el lugar donde estaba el usuario.
(function () {
  var page = document.querySelector("[data-indicators]");
  if (!page) return;
  var tip = document.createElement("div");
  var request = 0;
  tip.className = "chart-tip";
  tip.hidden = true;
  document.body.appendChild(tip);

  function draw() {
    page.querySelectorAll("[data-chart]").forEach(Charts.draw);
  }

  function showTip(event) {
    var target = event.target.closest && event.target.closest("[data-tip]");
    tip.hidden = !target;
    if (!target) return;
    var box = target.getBoundingClientRect();
    tip.textContent = target.dataset.tip;
    var x = event.clientX || box.left + box.width / 2, y = event.clientY || box.top;
    tip.style.left = Math.max(8, Math.min(x + 12, window.innerWidth - tip.offsetWidth - 8)) + "px";
    tip.style.top = Math.max(8, y - tip.offsetHeight - 8) + "px";
  }

  function load(url, focus) {
    var current = ++request;
    page.setAttribute("aria-busy", "true");
    return fetch(url, { credentials: "same-origin" }).then(function (response) {
      if (!response.ok || response.redirected) throw new Error("Sin respuesta");
      return response.text();
    }).then(function (html) {
      if (current !== request) return;
      var fresh = new DOMParser().parseFromString(html, "text/html").querySelector("[data-indicators]");
      page.innerHTML = fresh.innerHTML;
      page.removeAttribute("aria-busy");
      draw();
      var field = focus && document.getElementById(focus);
      if (field) field.focus({ preventScroll: true });
    }).catch(function () {
      // La sesión pudo cerrarse: la recarga completa lleva al inicio de sesión.
      window.location.href = url;
    });
  }

  page.addEventListener("change", function (event) {
    var form = event.target.closest("[data-indicator-filters]");
    if (!form) return;
    var query = new URLSearchParams();
    new FormData(form).forEach(function (value, name) {
      if (value && !(event.target.name === "category" && name === "analysis")) query.append(name, value);
    });
    var url = window.location.pathname + (query.toString() ? "?" + query : "");
    window.history.pushState(null, "", url);
    load(url, event.target.id);
  });

  var pending;
  window.addEventListener("resize", function () {
    clearTimeout(pending);
    pending = setTimeout(draw, 120);
  });
  window.addEventListener("popstate", function () { load(window.location.href); });
  document.addEventListener("pointermove", showTip);
  document.addEventListener("focusin", showTip);
  document.addEventListener("scroll", function () { tip.hidden = true; }, true);
  draw();
})();
