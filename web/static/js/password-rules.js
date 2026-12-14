// Marca en vivo las reglas de contraseña que ya se cumplen.
document.querySelectorAll("[data-password-rules]").forEach(function (list) {
  var input = document.getElementById(list.dataset.passwordRules);
  var rules = list.querySelectorAll("[data-rule]");
  input.addEventListener("input", function () {
    rules.forEach(function (rule) {
      rule.classList.toggle("ok", new RegExp(rule.dataset.rule).test(input.value));
    });
  });
});
