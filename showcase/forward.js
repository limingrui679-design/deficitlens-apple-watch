// Only aggregate results travel to the browser. The scenario bars reweight paired trial means.
(() => {
  const byId = id => document.getElementById(id);
  const signed = n => (n > 0 ? "+" : "") + n.toFixed(3);
  function bars(id, estimates, labels, limit) {
    const content = document.createDocumentFragment();
    for (const [key, name] of Object.entries(labels)) {
      const row = document.createElement("div");
      row.className = "line";
      const title = document.createElement("span");
      title.textContent = name;
      const track = document.createElement("span");
      track.setAttribute("aria-hidden", "true");
      track.className = "track";
      const fill = document.createElement("i");
      fill.style.width = (100 * estimates[key] / limit) + "%";
      track.append(fill);
      const score = document.createElement("b");
      score.textContent = estimates[key].toFixed(3);
      row.append(title, track, score);
      content.append(row);
    }
    byId(id + "-bars").replaceChildren(content);
  }

  async function connect(id, file, controls, render) {
    try {
      const response = await fetch(file);
      if (!response.ok) throw Error(file);
      const data = await response.json();
      const inputs = controls.map(byId);
      function update() {
        render(data, ...inputs.map(input => input.value));
      }
      for (const input of inputs) {
        const saved = new URL(location.href).searchParams.get(input.id);
        if (Array.from(input.options).some(option => option.value === saved)) input.value = saved;
        input.disabled = false;
        input.addEventListener("change", () => {
          const url = new URL(location.href);
          url.searchParams.set(input.id, input.value);
          history.replaceState(null, "", url);
          update();
        });
      }
      update();
    } catch {
      byId(id + "-note").textContent = "The chart could not load. See the downloadable results and method below.";
    }
  }

  connect("forward", "forward.json", ["schedule"], (data, schedule) => {
    const run = data[schedule];
    bars("forward", run.person_mae, {
      raw: "Raw watch", affine: "Linear correction", activity_only: "Activity median",
      activity_affine: "Linear by activity", retrospective: "Nearest, offline",
      close: "At window close", close_fill: "At close + E4",
      backward: "Per second", backward_fill: "Per second + E4"
    }, 2);
    const c = run.contrasts.close_minus_activity_only;
    const span = c.omit_one_scoring_date.map(signed);
    byId("forward-size").textContent = "At window close, the model beats the median for " +
      c.better + " of " + run.test_people + " people.";
    byId("forward-note").textContent = "Error difference, model minus median: " + signed(c.delta) +
      " kcal/min. Holding predictions fixed and omitting each test date in turn gives " +
      span.join(" to ") + ". Negative values favor the model.";
  });
  connect("calendar", "calendar_replay.json", ["minimum", "testset"], (data, min, view) => {
    const run = data.results.find(x => x.minimum_labels === Number(min));
    const errors = run[view];
    const strategy = {raw: "raw", median: "median", offset: "offset", source_scale: "scaled"};
    const common = view === "common_tail_mae";
    const n = common ? data.common_tail_people : run.test_people;
    const start = common ? data.common_tail_start : run.test_start;
    bars("calendar", errors, {
      raw: "Raw Pixel", frozen: "Fixed (" + strategy[run.choice] + ")", rolling: "Daily selection"
    }, 70);
    byId("calendar-size").textContent = run.calibrated + " calibration sessions through " +
      run.cutoff + " · " + n + " runners tested from " + start;
    byId("calendar-note").textContent = "Daily selection minus raw error: " +
      signed(errors.rolling - errors.raw) + " kcal per session. " +
      (common ? "All starting points now share the same test group." :
        "Results cover " + run.test_days + " test dates, weighted equally by " +
        (view === "mae" ? "person." : "date."));
  });
  connect("slade", "slade.json", ["effort", "duration"], (data, effort, duration) => {
    const groups = duration === "30s" ? data.groups : data.sensitivity[duration];
    const mix = data.case_mix[duration];
    const scenario = mix.mix_grid.find(row => String(row.cycling_percent) === effort);
    const row = scenario || groups[effort];
    const people = scenario ? mix.people : row.participants;
    function mean(key) {
      if (!scenario) return row[key];
      const share = scenario.cycling_percent / 100;
      return (1 - share) * groups.walking[key] + share * groups.cycling[key];
    }
    bars("slade", {base: mean("default_mae_w"), selected: mean("activity_specific_mae_w")},
      {base: "Default", selected: "Activity selected"}, 450);
    const delta = row.specific_minus_default_w;
    const interval = row.paired_95_w.map(v => v.toFixed(2)).join(" to ");
    byId("slade-size").textContent = row.specific_better_people + " of " + people +
      " people had less error with the activity selected.";
    byId("slade-note").textContent = "Average change in error: " + signed(delta) +
      " W (paired 95% interval: " + interval + " W). " + (scenario ?
        "In this two-activity scenario, the lower average error switches from default to activity selected at " +
          (100 * mix.cycling_share).toFixed(1) + "% cycling." :
        row.trials + " measured trials, split into " + row.windows + " windows.");
  });
})();
