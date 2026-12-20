"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const { report, splits } = window.fieldData;
  const percent = v => v.toFixed(2) + "%";
  const count = v => v.toLocaleString("en-US");
  const budget = $("budget");
  const base = {cohort: "all", rule: "mean", budget: "5"};

  const labels = {
    overground_walk: "Outdoor walk",
    realworld_walk: "Daily walk",
    overground_run: "Outdoor run",
    overground_bike: "Cycling"
  };
  for (const [key,label] of Object.entries(labels)) {
    const item = report.field[key];
    const row = $("tasks").insertRow();
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = label;
    row.append(th);
    for (const v of [item.pairs, ...item.mape.map(percent)]) row.insertCell().textContent = v;
  }

  function fillBudget(wanted) {
    const values = report[$("cohort").value].mean.map(d => String(d.people_to_select));
    budget.replaceChildren(...values.map(v => new Option(v === "0" ? "0 (lab only)" : v, v)));
    budget.value = values.includes(wanted) ? wanted : values[values.length - 1];
  }

  function bar(prefix, x) {
    $(prefix + "Value").textContent = percent(x);
    $(prefix + "Bar").style.width = (100 * x / 30) + "%";
  }

  function update() {
    const cohort = $("cohort").value;
    const rule = $("rule").value;
    const data = report[cohort];
    const n = Number(budget.value);
    const row = data[rule].find(x => x.people_to_select === n);
    const gap = row.held_out - data.fixed.Apple;
    $("newLabel").textContent = (data.people - n) + " unseen wearers";
    $("reuseRow").hidden = n === 0;
    bar("new", row.held_out);
    bar("ref", data.fixed.Apple);
    if (n > 0) {
      $("oldLabel").textContent = n === 1 ? "1 reused wearer" : n + " reused wearers";
      bar("old", row.apparent);
    }
    const diff = Math.abs(gap).toFixed(2) + " percentage points " + (gap >= 0 ? "above" : "below");
    $("finding").textContent = n
      ? "Reusing the selection group understates error by " + row.optimism_pp.toFixed(2) + " percentage points."
      : "The lab rule chooses Fitbit for running and Apple for cycling and walking.";
    const trials = n === 0 ? "Using the lab rule alone" : "Across " + count(row.subsets) + " possible groups";
    let note = trials + ", error on unseen wearers is " + diff + " the Apple-only baseline.";
    if (cohort === "all" && n === 5) {
      const freq = splits.versus_apple_on_same_25[rule];
      note += " On the same 25 test wearers, the local rule wins " + count(freq.better) +
        " times, ties " + count(freq.tied) + " times and loses " + count(freq.worse) + " times.";
    }
    $("protocol").textContent = note;
    const [lo,hi] = row.rounding_envelope;
    $("bounds").textContent = "Allowing for source rounding, test error ranges from " +
       (Math.floor(lo * 1000) / 1000).toFixed(3) + "% to " + (Math.ceil(hi * 1000) / 1000).toFixed(3) +
       "%. Each of the " + data.people + " wearers counts equally.";
    try {
      const params = new URLSearchParams({cohort,rule,budget:String(n)});
      history.replaceState({}, "", "#" + params.toString());
    } catch { /* Local previews may restrict history. The chart still works. */ }
  }

  function readState() {
    const params = new URLSearchParams(location.hash.slice(1));
    for (const id of ["cohort","rule"]) {
      const value = params.get(id);
      $(id).value = [...$(id).options].some(o => o.value === value) ? value : base[id];
    }
    const v = params.get("budget");
    fillBudget(report.all.mean.some(d => String(d.people_to_select) === v) ? v : base.budget);
    update();
  }
  $("cohort").addEventListener("change", () => { fillBudget(budget.value); update(); });
  $("rule").addEventListener("change", update);
  budget.addEventListener("change", update);
  $("reset").addEventListener("click", () => {
    $("cohort").value = base.cohort;
    $("rule").value = base.rule;
    fillBudget(base.budget);
    update();
  });
  window.addEventListener("hashchange",readState);
  readState();
})();
