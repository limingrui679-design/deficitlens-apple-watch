// Reweight observed comparisons. The controls never refit participant scores.
(() => {
  const el = id => document.getElementById(id);
  const task = el("pair-task"), watch = el("pair-watch"), mix = el("pair-mix");
  const controls = el("pair-controls");
  const fmt = x => x.toFixed(2).replace("-", "−");
  const keys = ["mass", "watch", "reference"];
  const names = ["Weight alone", "Watch reading", "Four-input model"];
  function init(data) {
    function show() {
      const cycling = task.value === "Cycling";
      const item = data.activities[task.value][watch.value];
      const {within, between, all} = item.groups;
      const obs = mix.value === "observed";
      const fraction = obs ? between.pairs / all.pairs : Number(mix.value) / 100;
      const group = obs ? all : fraction === 0 ? within : fraction === 1 ? between : null;
      const rates = keys.map(key => 50 * (
        (1-fraction) * within.twice_correct[key] / within.pairs +
        fraction * between.twice_correct[key] / between.pairs
      ));
      el("pair-context").textContent = cycling
        ? "Two assigned settings, 75 W and 100 W. The 210 pairs at equal power and 225 at different powers use the same rider scores."
        : "All 30 people jogged at 8.4 km/h. Keep the original cycling groups to see how the comparison changes at one treadmill speed.";
      el("pair-share").textContent = fmt(fraction * 100) + "% across groups";
      el("pair-bars").replaceChildren();
      rates.forEach((rate,i) => {
        const row = document.createElement("div");
        row.className = "line";
        const title = document.createElement("span");
        title.textContent = names[i];
        const track = document.createElement("span");
        track.className = "track";
        track.setAttribute("aria-hidden", "true");
        const fill = document.createElement("i");
        fill.style.width = rate+"%";
        track.append(fill);
        const value = document.createElement("b");
        value.textContent = fmt(rate)+"%";
        row.append(title,track,value);
        el("pair-bars").append(row);
      });
      const difference = rates[2] - rates[0];
      const delta = (difference>0 ? "+" : "") + fmt(difference);
      el("pair-delta").textContent = watch.value+" model minus weight alone: "+delta+" percentage points.";
      el("pair-range").textContent = group
        ? group.pairs + " observed pairs · 95% interval from resampling people: " +
          group.participant_95_pp.map(fmt).join(" to ")+" points."
        : "Reweighted comparison. Choose the observed mix, within groups or across groups to see a participant interval.";
      el("pair-threshold").textContent = item.tie_share==="3/59"
        ? "The two estimates meet when comparisons across groups carry 5.08% of the weight. A half-pair advantage within groups drives this threshold."
        : "Weight alone leads the fitted model at both ends of this comparison.";
    }
    function restore() {
      const params = new URL(location.href).searchParams;
      for (const select of [task,watch,mix]) {
        const stored = params.get(select.id);
        select.value = [...select.options].some(opt=>opt.value===stored) ? stored : select.options[0].value;
      }
      show();
    }
    controls.addEventListener("change", () => {
      const url = new URL(location.href);
      for (const select of [task,watch,mix]) url.searchParams.set(select.id,select.value);
      url.hash = "protocol";
      history.pushState(null,"",url);
      show();
    });
    window.addEventListener("popstate",restore);
    restore();
    controls.disabled = false;
  }
  fetch("protocol.json").then(r=>{if(!r.ok) throw Error("missing"); return r.json();})
    .then(init).catch(()=>{el("pair-delta").textContent = "Could not load comparisons. The methods link below includes all observed results.";});
})();
