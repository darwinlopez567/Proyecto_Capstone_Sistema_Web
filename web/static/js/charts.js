// Dibuja en SVG los gráficos de indicadores. Recibe los datos ya calculados por el servidor.
var Charts = (function () {
  var COLORS = { main: "#8A3A6E", before: "#B9B5C0", muted: "#B9B5C0" };
  var STACK = ["#1F7A45", "#E0A100", "#D63B3B"];
  var GRID = "#E5E2EA";
  var INK = "#2B2530";
  var HEIGHT = 230;

  function escape(text) {
    return String(text).replace(/[&<>"]/g, function (char) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[char];
    });
  }

  function format(value) {
    return value.toLocaleString("es-EC", { maximumFractionDigits: 2, useGrouping: true });
  }

  function mark(tip, body) {
    return '<g data-tip="' + escape(tip) + '" tabindex="0">' + body + "</g>";
  }

  function text(x, y, content, anchor, name) {
    return '<text x="' + x + '" y="' + y + '" text-anchor="' + (anchor || "start") + '"' +
      (name ? ' class="' + name + '"' : "") + ">" + escape(content) + "</text>";
  }

  function rule(x1, y1, x2, y2, isGoal) {
    return '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + (isGoal ? INK : GRID) + '"' +
      (isGoal ? ' stroke-width="1.5" stroke-dasharray="6 4"' : "") + "/>";
  }

  function svg(width, height, title, body) {
    return '<svg viewBox="0 0 ' + width + " " + height + '" height="' + height + '" role="group" aria-label="' +
      escape(title) + '">' + body + "</svg>";
  }

  function legend(names, colors) {
    return '<div class="chart-legend">' + names.map(function (name, index) {
      return '<span><i style="background:' + colors[index] + '"></i>' + escape(name) + "</span>";
    }).join("") + "</div>";
  }

  // Un tope redondo y cuatro divisiones iguales.
  function scale(top, isWhole) {
    var steps = [0.1, 0.25, 0.5];
    for (var power = 1; power < 1e9; power *= 10) steps.push(power, power * 2, power * 2.5, power * 5);
    var step = steps.find(function (item) {
      return item * 4 >= top && (!isWhole || item % 1 === 0);
    });
    return { step: step, top: step * 4 };
  }

  // Parte el nombre en dos líneas si no cabe y lo acorta si aún es muy largo.
  function lines(name, room) {
    var limit = Math.floor(room / 7);
    if (name.length <= limit) return [name];
    var cut = name.lastIndexOf(" ", limit);
    if (cut < 1) return [name.slice(0, limit - 1) + "…"];
    var rest = name.slice(cut + 1);
    return [name.slice(0, cut), rest.length > limit ? rest.slice(0, limit - 1) + "…" : rest];
  }

  function bars(chart, width) {
    var left = Math.min(190, width * 0.42), right = 66, row = 34;
    var height = chart.points.length * row + (chart.goal ? 22 : 4);
    var values = chart.points.map(function (point) { return point.value; });
    var top = chart.unit === "%" ? 100 : Math.max.apply(null, values.concat(chart.goal ? chart.goal * 1.2 : 1));
    function x(value) { return left + (width - left - right) * value / top; }
    var body = chart.points.map(function (point, index) {
      var y = index * row + 7, end = x(point.value), length = Math.max(end - left, 0), radius = Math.min(4, length);
      var names = lines(point.label, left - 12);
      // El número no debe quedar encima de la línea de la meta.
      var label = chart.goal && point.value <= chart.goal ? Math.max(end, x(chart.goal)) : end;
      return mark(point.label + ": " + point.text,
        '<rect x="0" y="' + (y - 7) + '" width="' + width + '" height="' + row + '" fill="transparent"/>' +
        names.map(function (name, line) {
          return text(left - 10, y + (names.length > 1 ? 8 + line * 14 : 15), name, "end", "chart-name");
        }).join("") +
        (length ? '<path d="M' + left + "," + y + "h" + (length - radius) + "q" + radius + ",0 " + radius + "," + radius +
          "v" + (20 - 2 * radius) + "q0," + radius + " -" + radius + "," + radius + "h-" + (length - radius) + 'z" fill="' +
          COLORS[point.tone] + '"/>' : "") +
        text(label + 8, y + 15, point.text, "start", "chart-value"));
    }).join("");
    if (chart.goal) {
      body += rule(x(chart.goal), 0, x(chart.goal), height - 20, true) +
        text(x(chart.goal), height - 4, "Meta " + chart.goal + (chart.unit === "%" ? " %" : " días"), "middle");
    }
    return svg(width, height, chart.title, body);
  }

  // Con muchos meses se escriben solo algunos, siempre con espacio entre ellos.
  function axisLabels(points, x, y, room) {
    var every = Math.ceil(76 / room), last = points.length - 1;
    return points.map(function (point, index) {
      if ((last - index) % every) return "";
      return text(x(index), y, point.label, "middle");
    }).join("");
  }

  function gridLines(ticks, y, left, width, unit) {
    return ticks.map(function (tick) {
      return rule(left, y(tick), width, y(tick)) + text(left - 8, y(tick) + 4, format(tick) + unit, "end");
    }).join("");
  }

  function ticksOf(low, step) {
    return [0, 1, 2, 3, 4].map(function (index) { return low + step * index; });
  }

  function columns(chart, width) {
    var top = 18, bottom = 28, left = 50, count = chart.points.length, room = (width - left) / count;
    var values = chart.points.map(function (point) { return point.value || 0; });
    var isWhole = chart.unit !== "%" && values.every(function (value) { return value % 1 === 0; });
    var axis = chart.unit === "%" ? { step: 25, top: 100 } : scale(Math.max.apply(null, values.concat(chart.goal || 0)), isWhole);
    var unit = chart.unit === "%" ? " %" : "", thick = Math.min(24, room * 0.62);
    function x(index) { return left + room * (index + 0.5); }
    function y(value) { return top + (HEIGHT - top - bottom) * (1 - value / axis.top); }
    var body = gridLines(ticksOf(0, axis.step), y, left, width, unit);
    body += chart.points.map(function (point, index) {
      if (point.value === null) return "";
      var length = HEIGHT - bottom - y(point.value), radius = Math.min(4, length, thick / 2);
      return mark(point.label + ": " + point.text,
        '<rect x="' + (x(index) - room / 2) + '" y="' + top + '" width="' + room + '" height="' + (HEIGHT - top - bottom) + '" fill="transparent"/>' +
        (length ? '<path d="M' + (x(index) - thick / 2) + "," + (HEIGHT - bottom) + "v-" + (length - radius) + "q0,-" + radius + " " +
          radius + ",-" + radius + "h" + (thick - 2 * radius) + "q" + radius + ",0 " + radius + "," + radius + "v" + (length - radius) +
          'z" fill="' + COLORS[point.tone] + '"/>' : "") +
        (room >= 44 ? text(x(index), y(point.value) - 6, point.text, "middle", "chart-value") : ""));
    }).join("") + axisLabels(chart.points, x, HEIGHT - 6, room);
    if (chart.goal) {
      body += rule(left, y(chart.goal), width, y(chart.goal), true) +
        text(left + 4, y(chart.goal) - 5, "Meta " + chart.goal + (unit || " días"), "start", "chart-goal");
    }
    return (chart.series.length ? legend(chart.series, [COLORS.before, COLORS.main]) : "") + svg(width, HEIGHT, chart.title, body);
  }

  function line(chart, width) {
    var top = 18, bottom = 28, left = 56, right = 62, count = chart.points.length;
    var room = count > 1 ? (width - left - right) / (count - 1) : width;
    var known = chart.points.map(function (point, index) { return { point: point, index: index }; })
      .filter(function (item) { return item.point.value !== null; });
    var lowest = Math.min.apply(null, known.map(function (item) { return item.point.value; }));
    var low = [98, 96, 90, 80, 60, 0].find(function (limit) { return lowest >= limit; });
    function x(index) { return count > 1 ? left + room * index : (left + width - right) / 2; }
    function y(value) { return top + (HEIGHT - top - bottom) * (100 - value) / (100 - low); }
    var body = gridLines(ticksOf(low, (100 - low) / 4), y, left, width - right, " %") +
      rule(left, y(chart.goal), width - right, y(chart.goal), true) +
      text(left + 4, y(chart.goal) - 6, "Meta " + chart.goal + " %", "start", "chart-goal") +
      '<polyline fill="none" stroke="' + COLORS.main + '" stroke-width="2" stroke-linejoin="round" points="' +
      known.map(function (item) { return x(item.index) + "," + y(item.point.value); }).join(" ") + '"/>';
    body += known.map(function (item, position) {
      var isLast = position === known.length - 1, cx = x(item.index), cy = y(item.point.value), reach = Math.min(Math.max(room, 4), 32);
      return mark(item.point.label + ": " + item.point.text,
        '<rect x="' + (cx - reach / 2) + '" y="' + top + '" width="' + reach + '" height="' + (HEIGHT - top - bottom) + '" fill="transparent"/>' +
        (room >= 14 || isLast ? '<circle cx="' + cx + '" cy="' + cy + '" r="5" fill="' + COLORS.main + '" stroke="#fff" stroke-width="2"/>' : "") +
        (isLast ? text(cx + 10, cy + 4, item.point.text, "start", "chart-value") : ""));
    }).join("");
    return svg(width, HEIGHT, chart.title, body + axisLabels(chart.points, x, HEIGHT - 6, room));
  }

  function stack(chart, width) {
    var top = 8, bottom = 28, left = 40, room = (width - left) / chart.points.length, thick = Math.min(24, room * 0.62);
    var totals = chart.points.map(function (point) { return point.values.reduce(function (sum, value) { return sum + value; }, 0); });
    var axis = scale(Math.max.apply(null, totals), true);
    function x(index) { return left + room * (index + 0.5); }
    function y(value) { return top + (HEIGHT - top - bottom) * (1 - value / axis.top); }
    var body = gridLines(ticksOf(0, axis.step), y, left, width, "");
    chart.points.forEach(function (point, index) {
      var below = 0;
      point.values.forEach(function (value, position) {
        if (!value) return;
        var start = y(below), end = y(below + value);
        below += value;
        body += mark(point.label + ", " + chart.series[position].toLowerCase() + ": " + format(value) + " de " + format(totals[index]),
          '<rect x="' + (x(index) - thick / 2) + '" y="' + end + '" width="' + thick + '" height="' + Math.max(start - end - 2, 1) +
          '" fill="' + STACK[position] + '"/>');
      });
    });
    return legend(chart.series, STACK) + svg(width, HEIGHT, chart.title, body + axisLabels(chart.points, x, HEIGHT - 6, room));
  }

  var KINDS = { bars: bars, columns: columns, line: line, stack: stack };
  return {
    draw: function (element) {
      var chart = JSON.parse(element.dataset.chart);
      element.innerHTML = KINDS[chart.kind](chart, Math.max(element.clientWidth, 240));
    },
  };
})();
