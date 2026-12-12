(async function () {
  const el = id => document.getElementById(id);
  const labels = {apple_raw:"Raw watch", cohort_affine:"Cohort correction", ensemble:"Ensemble"};
  const name = activity => activity.includes("_") ? activity.split("_").reverse().join(" ") : activity;
  try {
    const response = await fetch("activity.json");
    if (!response.ok) throw Error("Missing measurements");
    const data = await response.json();
    for (const key of Object.keys(data).slice(1)) el("activity").add(new Option(name(key), key));
    function render() {
      const activity = el("activity").value;
      const group = data[activity];
      const row = group[el("weight").value];
      el("scope").textContent = group.windows + " paired windows · " + group.participants + " people";
      el("bars").replaceChildren();
      for (const [key, label] of Object.entries(labels)) {
        const bar = document.createElement("div");
        bar.className = "bar " + key;
        const title = document.createElement("span");
        title.textContent = label;
        const value = document.createElement("b");
        value.textContent = row[key].toFixed(2);
        title.append(value);
        const fill = document.createElement("i");
        fill.style.width = 100 * row[key] / 3.5 + "%";
        bar.append(title, fill);
        el("bars").append(bar);
      }
      const difference = row.apple_raw - row.ensemble;
      el("finding").textContent = "The ensemble’s average error is " + Math.abs(difference).toFixed(2)
        + " kcal/min " + (difference >= 0 ? "lower" : "higher") + " than the watch for this selection.";
      el("coverage").replaceChildren();
      for (const [key,label] of [["interval","Full"],["compact_interval","Compact"]]) {
        const line = document.createElement("p");
        const strong = document.createElement("b");
        strong.textContent = (100 * row[key + "_coverage"]).toFixed(1) + "%";
        line.append(label + " interval ",strong," coverage · " + row[key + "_width"].toFixed(2) + " kcal/min wide");
        el("coverage").append(line);
      }
    }
    el("activity").onchange = el("weight").onchange = render;
    render();
  } catch {
    el("finding").textContent = "The paired measurements could not be loaded. Open the aggregate download below.";
  }
})();
