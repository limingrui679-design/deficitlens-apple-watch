// Local controls change the subset only. The full replay is computed offline.
(() => {
  const el = id => document.getElementById(id);
  const select = el("coverage");
  const labels = {raw:"Raw Apple energy",Apple:"Apple heart rate",E4:"All E4 readings",E4_masked:"E4 · same seconds",E4_fill:"E4 · fill gaps"};
  select.disabled = true;
  function display(data) {
    const name = select.value;
    const cell = name === "all" ? data.all : data.apple_hr_coverage[name] || data.activities[name];
    const bars = el("sensor-bars");
    bars.replaceChildren();
    for (const [source,label] of Object.entries(labels)) {
      const error = cell.person_mae[source];
      const row = document.createElement("div");
      row.className = "line";
      const title = document.createElement("span");
      title.textContent = label;
      const track = document.createElement("span");
      track.className = "track";
      track.setAttribute("aria-hidden","true");
      const fill = document.createElement("i");
      fill.style.width = 100 * error / 3 + "%";
      track.append(fill);
      const value = document.createElement("b");
      value.textContent = error.toFixed(3);
      row.append(title,track,value);
      bars.append(row);
    }
    el("wrist-size").textContent = cell.people + " people · " + cell.windows + " windows";
    const delta = cell.person_mae.E4 - cell.person_mae.Apple;
    const result = "Full E4 substitution " + (delta>0?"increased":"reduced") +
        " error by "+ Math.abs(delta).toFixed(3) + " kcal/min.";
    el("wrist-diff").textContent = result + (name === "all"
       ? " Restricting E4 to Apple-aligned seconds left a difference of −0.030 (95% interval −0.100 to +0.026)." : "");
  }
  fetch("e4.json").then(r=>{if(!r.ok) throw Error("missing");return r.json();}).then(data=>{
    const restore = () => {
      const key=new URL(location.href).searchParams.get("coverage");
      select.value=[...select.options].some(o=>o.value===key)?key:"all";
      display(data);
    };
    select.addEventListener("change",()=>{
      const url=new URL(location.href);
      url.searchParams.set("coverage",select.value);
      url.hash="wrist";
      history.pushState(null,"",url);
      display(data);
    });
    window.addEventListener("popstate",restore);
    restore();
    select.disabled=false;
  }).catch(()=>{el("wrist-size").textContent="The display is unavailable. Open the sensor results below.";});
})();
