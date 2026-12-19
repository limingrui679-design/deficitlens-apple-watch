// The same four estimates drive the small overview plot and the interactive detail.
const labels = { lower: "Lower limit", equal: "Even split", apple: "Apple", upper: "Upper limit" };

export function envelopeView(report, mask, measure) {
  if (!["reported", "original_mask"].includes(mask) || !["error", "change"].includes(measure)) {
    throw new Error("Unknown display convention");
  }
  const item = report.panels[mask];
  const scores = item.mae;
  const changes = item.vs_apple;
  const change = measure === "change";
  const points = Object.keys(labels).map(key => {
    // Paired differences are computed before rounding in the Python evaluation.
    const value = change ? (key === "apple" ? 0 : changes[key].delta) : scores[key];
    const label = key === "apple" && change ? "No change" : labels[key];
    const text = (change && value > 0 ? "+" : "") + value.toFixed(3).replace("-", "−");
    return {key, value, label, text};
  });
  const [left, , , right] = points;
  for (const [i, point] of points.entries()) {
    if (!Number.isFinite(point.value) || (i && point.value <= points[i - 1].value)) {
      throw new Error("Recheck order before plotting this release");
    }
    point.location = 100 * (point.value - left.value) / (right.value - left.value);
  }
  const caption = (change ? "Change in mean absolute error vs. Apple" : "Mean absolute error") +
    " · active kcal/min · lower is better";
  const scope = mask === "reported"
    ? "Count both halves as available when the minute is reported."
    : "Keep Apple’s original coverage fraction for each half.";
  const note = "An even split lowers model error for " + changes.equal.better + " of " +
    item.people + " people. Other splits can make the average error higher than Apple’s. " +
    "This ambiguity remains when any one of the " + item.dates + " test dates is left out.";
  return {points, caption, scope, note};
}

function plot(figure, view) {
  const frame = document.createElement("div");
  frame.className = "bound-scale";
  frame.setAttribute("aria-hidden", "true");
  const baseline = view.points.find(point => point.key === "apple").location;
  frame.style.setProperty("--baseline", baseline + "%");
  for (const {key, label, text, location} of view.points) {
    const mark = document.createElement("span");
    mark.style.left = location + "%";
    mark.className = "bound-point bound-" + key;
    const info = document.createElement("span");
    const value = document.createElement("b");
    value.textContent = text;
    info.append(label, value);
    mark.append(info);
    frame.append(mark);
  }
  const caption = document.createElement("figcaption");
  caption.textContent = view.caption;
  const description = document.createElement("span");
  description.className = "bound-reader";
  description.textContent = ". " + view.points.map(p => p.label + " " + p.text).join(". ");
  caption.append(description);
  figure.replaceChildren(caption, frame);
}

async function init(figure) {
  const mask = document.getElementById("energyMask");
  const measure = document.getElementById("energyMeasure");
  try {
    const response = await fetch("split-envelope.json");
    if (!response.ok) throw Error(response.status);
    const data = await response.json();
    if (!mask) {
      plot(figure, envelopeView(data, "reported", "error"));
      return;
    }
    const controls = [mask, measure];
    function update() {
      const view = envelopeView(data, mask.value, measure.value);
      plot(figure, view);
      document.getElementById("bound-scope").textContent = view.scope;
      document.getElementById("bound-note").textContent = view.note;
      document.getElementById("bound-range").textContent =
        (measure.value === "error" ? "Error limits" : "Change vs. Apple") + " · " +
        view.points[0].text + " to " + view.points[3].text + " kcal/min";
    }
    for (const control of controls) {
      const saved = new URL(location.href).searchParams.get(control.id);
      if ([...control.options].some(o => o.value === saved)) control.value = saved;
      control.addEventListener("change", () => {
        const url = new URL(location.href);
        url.searchParams.set(control.id, control.value);
        url.hash = "envelope";
        history.replaceState(null, "", url);
        update();
      });
    }
    update();
    for (const control of controls) control.disabled = false;
  } catch {
    // Leave the static numerical summary and method links readable offline.
    figure.setAttribute("data-offline", "true");
  }
}

if (typeof document !== "undefined") {
  const chart = document.getElementById("bound-chart");
  if (chart) init(chart);
}
