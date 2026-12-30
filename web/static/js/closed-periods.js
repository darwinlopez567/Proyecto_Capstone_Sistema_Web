// Periodos cerrados y reabiertos de cada planta y categoría, con las mismas reglas que el servidor.
window.closedPeriods = function (data) {
  function until(plant, category) {
    return (data.closed[plant] || {})[category] || "";
  }

  function windows(plant, category) {
    return (data.reopened[plant] || {})[category] || [];
  }

  function nextDay(day) {
    var date = new Date(day + "T00:00:00Z");
    date.setUTCDate(date.getUTCDate() + 1);
    return date.toISOString().slice(0, 10);
  }

  // El rango está cerrado si algún día cerrado queda fuera de los periodos reabiertos.
  function isClosed(plant, category, start, end) {
    var limit = until(plant, category);
    if (!limit || start > limit) return false;
    var last = end < limit ? end : limit;
    var day = start;
    windows(plant, category).forEach(function (item) {
      if (item.start <= day && day <= item.end) day = nextDay(item.end);
    });
    return day <= last;
  }

  function label(item, plants, category) {
    var closed = plants.some(function (id) { return isClosed(id, category, item.start, item.end); });
    var past = plants.some(function (id) { return item.start <= until(id, category); });
    return { closed: closed, text: item.label + (closed ? " (cerrado)" : past ? " (reabierto)" : "") };
  }

  return { until: until, windows: windows, isClosed: isClosed, label: label };
};
