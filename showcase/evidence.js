import { participantSensitivity } from "./influence.mjs";

(async () => {
  "use strict";

  const panel = document.getElementById("new-evidence");
  const get = (id) => panel.querySelector("#" + id);
  const asText = (id, value) => {
    get(id).textContent = value;
  };
  function options(id, values) {
    get(id).replaceChildren(
      ...values.map((value) => {
        const item = document.createElement("option");
        const pair = Array.isArray(value) ? value : [value, value];
        [item.value, item.textContent] = pair;
        return item;
      }),
    );
  }
  function table(id, labels, rows) {
    const node = document.createElement("table");
    node.setAttribute("role", "table");
    const heading = node.createTHead().insertRow();
    heading.setAttribute("role", "row");
    for (const label of labels) {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.setAttribute("role", "columnheader");
      cell.textContent = label;
      heading.append(cell);
    }
    const body = node.createTBody();
    for (const row of rows) {
      const line = body.insertRow();
      line.setAttribute("role", "row");
      row.forEach((value, i) => {
        const cell = line.insertCell();
        cell.setAttribute("role", i ? "cell" : "rowheader");
        cell.dataset.label = labels[i];
        cell.textContent = value;
      });
    }
    get(id).replaceChildren(node);
  }
  function plot(title, entries) {
    const area = get("ev-plot");
    const heading = document.createElement("h3");
    heading.textContent = title;
    const max = Math.max(...entries.map((r) => Math.abs(r[1])), 1e-12);
    area.replaceChildren(heading);
    for (const [label, n] of entries) {
      const line = document.createElement("div");
      line.className = "ev-bar";
      const text = document.createElement("span");
      text.textContent = label;
      const track = document.createElement("span");
      track.className = "ev-track";
      const fill = document.createElement("i");
      fill.style.width = (Math.abs(n) / max) * 100 + "%";
      fill.style.background = n < 0 ? "#a14d32" : "var(--ev-ink)";
      const value = document.createElement("b");
      value.textContent = Number(n.toFixed(2)).toLocaleString("en-US");
      track.append(fill);
      line.append(text, track, value);
      area.append(line);
    }
  }
  const avg = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  const fixed = (value, digits = 2) => Number(value).toFixed(digits);

  const data = await (await fetch("bout-totals.json")).json();
  const activityLabel = {
    cycle_high: "Higher-intensity cycling",
    cycle_low: "Lower-intensity cycling",
    run_high: "Higher-intensity running",
    run_low: "Lower-intensity running",
    sit: "Sitting",
    stand: "Standing",
  };
  options("dactivity", [
    "All activities",
    ...[...new Set(data.map((r) => r.activity))].map((k) => [k, activityLabel[k] ?? k]),
  ]);
  const methods = [
    ["apple_raw", "Raw watch"],
    ["cohort_affine", "Affine correction"],
    ["protocol_met_baseline", "Protocol MET"],
    ["ensemble", "Ensemble"],
  ];
  function renderCase() {
    const row = data.find((r) => r.id === get("dcase").value);
    asText(
      "ev-note",
      row.id +
        " · " +
        (activityLabel[row.activity] ?? row.activity) +
        " · " +
        fixed(row.windows * 0.5, 1) +
        " supported minutes · reference " +
        fixed(row.y_true) +
        " kcal. Positive signed error means overestimation.",
    );
    table(
      "ev-record",
      ["Method", "Accumulated kcal", "Signed error (kcal)"],
      methods.map(([k, n]) => [n, fixed(row[k]), fixed(row[k] - row.y_true)]),
    );
  }
  function showInfluence(rows) {
    const paired = participantSensitivity(rows);
    options("omit-person", [
      ["", "Everyone in this group"],
      ...paired.omitted.map((x) => [x.person, "All except " + x.person]),
    ]);
    const signed = (x) => (x > 0 ? "+" : "") + fixed(x);
    const update = () => {
      const excluded = get("omit-person").value;
      const gap = paired.omitted.find((r) => r.person === excluded)?.mean ?? paired.mean;
      const winner = gap > 0 ? "Ensemble" : "Raw watch";
      const text = Math.abs(gap) < 0.005
        ? "Mean errors tie to two decimals."
        : winner + " has " + fixed(Math.abs(gap)) + " kcal less mean absolute error per bout.";
      asText("current-gap", text);
    };
    get("omit-person").onchange = update;
    update();
    asText("influence-range",
      "Across all " + paired.n + " exclusions, the watch error minus the ensemble error ranges from " +
      signed(paired.low) + " to " + signed(paired.high) + " kcal. The ensemble has the smaller error in " +
      paired.positive + " of " + paired.n + " comparisons.");
  }

  function renderActivity() {
    const value = get("dactivity").value;
    const rows = data.filter(
      (r) => value === "All activities" || r.activity === value,
    );
    const ids = [...new Set(rows.map((r) => r.person))];
    const reference = (k) =>
      ids.map((id) => {
        const owned = rows.filter((r) => r.person === id);
        return [
          avg(owned.map((r) => Math.abs(r[k] - r.y_true))),
          avg(owned.map((r) => r[k] - r.y_true)),
        ];
      });
    const apple = reference("apple_raw");
    const vals = methods.map(([k, n]) => {
      const err = reference(k);
      return [
        n,
        avg(err.map((v) => v[0])),
        avg(err.map((v) => v[1])),
        err.filter((v, i) => v[0] < apple[i][0]).length,
        err.filter((v, i) => v[0] > apple[i][0]).length,
      ];
    });
    const bestFirst = [...rows].sort(
      (a, b) =>
        Math.abs(b.ensemble - b.apple_raw) -
          Math.abs(a.ensemble - a.apple_raw) || a.id.localeCompare(b.id),
    );
    options(
      "dcase",
      bestFirst.map((r) => [r.id, r.id + " · " + (activityLabel[r.activity] ?? r.activity)]),
    );
    asText(
      "ev-result",
      ids.length +
        " participants contributed " +
        rows.length +
        " bouts. The ensemble reduced the average absolute bout error for " +
        vals[3][3] +
        " participants and increased it for " +
        vals[3][4] +
        ".",
    );
    plot(
      "Mean absolute bout error (kcal, people weighted equally)",
      vals.map((r) => [r[0], r[1]]),
    );
    table(
      "ev-comparison",
      [
        "Method",
        "Absolute error (kcal)",
        "Signed error (kcal)",
        "Improved vs watch",
        "Worsened",
      ],
      vals.map((r) => [r[0], fixed(r[1]), fixed(r[2]), r[3], r[4]]),
    );
    showInfluence(rows);
    renderCase();
  }
  get("dactivity").onchange = renderActivity;
  get("dcase").onchange = renderCase;
  renderActivity();
})().catch((error) => {
  document.getElementById("ev-result").textContent =
    "The evidence file could not be loaded. Use the linked records below.";
  console.error(error);
});
