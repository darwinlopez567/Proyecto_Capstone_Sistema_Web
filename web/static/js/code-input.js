// Casillas del código de verificación: avanza solo, acepta pegar el código
// completo y controla la espera para reenviarlo.
(function () {
  var form = document.querySelector("[data-code-form]");
  if (form) {
    var digits = Array.prototype.slice.call(form.querySelectorAll("[data-code-digit]"));
    var hidden = form.querySelector("[data-code-value]");
    var sync = function () { hidden.value = digits.map(function (d) { return d.value; }).join(""); };

    digits.forEach(function (input, index) {
      input.addEventListener("input", function () {
        input.value = input.value.replace(/\D/g, "").slice(-1);
        if (input.value && digits[index + 1]) { digits[index + 1].focus(); }
        sync();
      });
      input.addEventListener("keydown", function (event) {
        if (event.key === "Backspace" && !input.value && digits[index - 1]) { digits[index - 1].focus(); }
      });
      input.addEventListener("paste", function (event) {
        var text = (event.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, digits.length);
        if (!text) { return; }
        event.preventDefault();
        text.split("").forEach(function (char, i) { digits[i].value = char; });
        digits[Math.min(text.length, digits.length) - 1].focus();
        sync();
      });
    });
    form.addEventListener("submit", sync);
  }

  var resend = document.querySelector("[data-resend]");
  if (resend) {
    var wait = parseInt(resend.dataset.wait, 10) || 0;
    var label = resend.textContent;
    var update = function () {
      if (wait > 0) {
        resend.disabled = true;
        resend.textContent = label + " (" + wait + " s)";
        wait -= 1;
        setTimeout(update, 1000);
      } else {
        resend.disabled = false;
        resend.textContent = label;
      }
    };
    update();
  }
})();
