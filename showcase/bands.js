"use strict";
const el = id => document.getElementById(id);
const text = (id, value) => { el(id).textContent = value; };
function strip(id, n, covered) {
  el(id).replaceChildren(...Array.from({length:n}, (_,i) => {
    const tile = document.createElement("span");
    if (i >= covered) tile.className = "miss";
    return tile;
  }));
}
function render(data) {
  const arm = el("arm").value;
  const rank = el("rank").value;
  const methods = data.results[el("scale").value];
  const summary = methods[arm][rank];
  const {windows, hits, people, width} = summary.last;
  const lost = windows - hits;
  const who = people === 1 ? "one wearer" : "both wearers";
  text("take", lost ? (lost === 1 ? "One window fell outside the interval." :
    lost + " windows fell outside the interval for " + who + ".") : "Both sessions stayed inside the interval.");
  text("windows", hits + " / " + windows + "  ·  " + (100 * hits / windows).toFixed(1) + "%");
  text("persons", people + " / 2");
  strip("strip",windows,hits);
  strip("pair",2,people);
  text("caption","Each small mark is one window. Stripes indicate misses. Marks are grouped by outcome, in no time order.");
  el("compare").replaceChildren(...Array.from(el("arm").options, opt => {
    const row = document.createElement("tr");
    const measured = methods[opt.value][rank].last;
    if (opt.value === arm) row.className = "active";
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = opt.label;
    row.append(label);
    row.insertCell().textContent = measured.width.toFixed(3);
    row.insertCell().textContent = measured.windows - measured.hits;
    return row;
  }));
  text("width","For this estimate the average width was " + summary.width.toFixed(3) +
      " across all pairs and " + width.toFixed(3) + " on the last day.");
  text("pairs","Both sessions fit in " + summary.both + " of 45 possible pairs. Each time, the other eight wearers set the cutoff.");
  const rates = data.support[rank].map(x=>(100*x).toFixed(1)+"%");
  text("ranks",arm === "switch" ? "E4 supplies missing heart rates only for the test pair. The calibration group used Apple alone, so its rank calculation may no longer apply." :
    "With distinct scores in random order, rank " + rank + " covers one future session with probability " +
    rates[0] + " and both together with probability " + rates[1] + ".");
}
fetch("bands.json").then(r => {
  if (!r.ok) throw Error();
  return r.json();
}).then(data => {
  render(data);
  document.querySelector("form").addEventListener("change",()=>render(data));
}).catch(()=>text("take","The results could not be loaded. Refresh or open the aggregate results below."));
