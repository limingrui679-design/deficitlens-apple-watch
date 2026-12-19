// The profile, two coverage features and device values enter consecutive fits.
const families = {
  all: "All activities", running: "Running", cycling: "Cycling", rest: "Rest"
};
const panels = {
  heldout: "WEEE · Apple Watch · One participant held out per fit",
  later: "WEEE · Apple Watch · Four later dates",
  freedson: "Northwestern · ActiGraph waist sensor · Freedson",
  vm3: "Northwestern · ActiGraph waist sensor · VM3"
};
const labels = {
  profile: "Profile + activity",
  coverage: "Plus coverage",
  energy: "Plus energy rate",
  full: "Full model",
  median: "Activity median",
  raw: "Raw device",
  shuffle: "Shuffled within activity",
  stage_shuffle: "Shuffled within stage"
};
const waist = panel => ["freedson", "vm3"].includes(panel);
const format = n => n.toFixed(Math.abs(n) < 0.001 && n !== 0 ? 4 : 3).replace("-", "−");
const signed = n => (n > 0 ? "+" : "") + format(n);
const range = r => r.map(signed).join(" to ");

export function choices(panel) {
  if (!Object.hasOwn(panels, panel)) throw Error("Unknown panel");
  const groups = waist(panel) ? {running: "Running", rest: "Recovery"} : families;
  const names = {...labels};
  if (waist(panel)) {
    delete names.stage_shuffle;
    names.full = "Full model · Heart rate imputed";
    names.raw = panel === "vm3" ? "Raw VM3" : "Raw Freedson";
  }
  const refs = {...names};
  delete refs.full;
  return {names, refs, groups};
}

export function signalView(report, panel, group, ref) {
  const {groups, names, refs} = choices(panel);
  if (!Object.hasOwn(groups, group) || !Object.hasOwn(refs, ref)) throw Error("Unknown comparison");
  const section = report.panels[panel][group];
  const comparison = section.full_minus[ref];
  const n = section.people;
  const {difference, wins, ties, omit_person, omit_day} = comparison;
  const values = Object.keys(names).map(k => section.mae[k]);
  const max = Math.max(...values);
  if (!values.every(x => Number.isFinite(x) && x >= 0) || max <= 0 ||
      !Number.isFinite(difference) || wins + ties > n ||
      Math.abs(section.mae.full - section.mae[ref] - difference) > 0.00000151) {
    throw Error("Check paired estimates");
  }
  const rows = Object.entries(names).map(([key, label]) => ({
    key, label, text: section.mae[key].toFixed(waist(panel) && group === "rest" ? 4 : 3),
    width: section.mae[key] / max * 100,
    role: key === ref ? "selected" : key === "full" ? "full" : "other"
  }));
  const direction = difference < 0 ? "lower" : "higher";
  const tieText = ties ? " · " + ties + (ties === 1 ? " tie" : " ties") : "";
  const result = "Full model vs. " + names[ref] + " · " + format(Math.abs(difference)) +
    " kcal/min " + direction + " error on average. Lower for " + wins + " of " + n + " people" + tieText + ".";
  const scope = panels[panel] + " · " + groups[group] + " · " + n + " people · " +
    section.windows.toLocaleString("en-US") + " windows";
  let sensitivity = "Change in error after omitting one person, " + range(omit_person) + " kcal/min.";
  if (omit_day) sensitivity += " Omitting one date, " + range(omit_day) + ".";
  if (omit_person[0] < 0 && omit_person[1] > 0) sensitivity += " One omission can reverse the result.";
  let context = waist(panel)
    ? "Freedson and VM3 use the same waist recordings. Apple training data supply medians for missing heart rate and body fat. Both coverage inputs are constant here. A gain from adding coverage can reflect how the model was trained."
    : panel === "heldout"
      ? "The activity median uses only training records. Heart rate in the full model can include measurements up to 15 seconds beyond the window."
      : "Seven people supplied the training data. On later dates the model used heart rate through each window’s end. Ten people overlap the full WEEE evaluation.";
  if (ref.includes("shuffle")) {
    context += ref === "stage_shuffle"
      ? " Here only device data from the same person at the same intensity or posture can trade places."
      : " Here device data can trade places within each person’s broad activity.";
  }
  return {rows, result, scope, sensitivity, context};
}

function draw(view) {
  const elements = view.rows.map(row => {
    const line = document.createElement("div");
    line.className = "line signal-" + row.role;
    line.dataset.key = row.key;
    const name = document.createElement("span");
    name.textContent = row.label;
    const bar = document.createElement("span");
    bar.className = "track";
    bar.setAttribute("aria-hidden", "true");
    const ink = document.createElement("i");
    ink.style.width = row.width + "%";
    bar.append(ink);
    const amount = document.createElement("b");
    amount.textContent = row.text;
    line.append(name, bar, amount);
    return line;
  });
  document.getElementById("signal-bars").replaceChildren(...elements);
  for (const [id, text] of Object.entries({
    scope: view.scope, result: view.result, range: view.sensitivity, context: view.context
  })) document.getElementById("signal-" + id).textContent = text;
}

function options(control, items, saved) {
  control.replaceChildren(...Object.entries(items).map(([key, label]) => new Option(label, key)));
  if (Object.hasOwn(items, saved)) control.value = saved;
}

async function loadSignal() {
  const controls = ["signalPanel", "signalGroup", "signalRef"].map(key => document.getElementById(key));
  const [panel, group, ref] = controls;
  try {
    const response = await fetch("signal-value.json");
    if (!response.ok) throw Error(response.status);
    const data = await response.json();
    const params = new URL(location.href).searchParams;
    if (Object.hasOwn(panels, params.get(panel.id))) panel.value = params.get(panel.id);
    function reset(savedGroup, savedRef) {
      const {groups, refs} = choices(panel.value);
      options(group, groups, savedGroup);
      options(ref, refs, savedRef);
    }
    reset(params.get(group.id), params.get(ref.id));
    const update = () => draw(signalView(data, panel.value, group.value, ref.value));
    update();
    for (const control of controls) {
      control.disabled = false;
      control.addEventListener("change", () => {
        if (control === panel) reset(group.value, ref.value);
        update();
        const url = new URL(location.href);
        for (const c of controls) url.searchParams.set(c.id, c.value);
        url.hash = "signals";
        history.replaceState(null, "", url);
      });
    }
  } catch {
    document.getElementById("signal-bars").dataset.offline = "true";
    document.getElementById("signal-context").textContent =
      "Showing the WEEE summary. Interactive comparisons could not load. See Methods and results for the full table.";
  }
}

if (typeof document !== "undefined" && document.getElementById("signalPanel")) loadSignal();
