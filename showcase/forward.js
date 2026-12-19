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
  connect("minute", "minute.json", ["panel"], (data, panel) => {
    const experiment = data.minutes;
    if (panel === "halves") {
      const row = data.halves;
      bars("minute", row.mae, {apple: "Apple model", heart: "Fitbit HR only",
        apple_raw: "Apple reading", min_fitbit_raw: "Fitbit minimum", max_fitbit_raw: "Fitbit maximum"}, 3.2);
      byId("minute-size").textContent = row.rows + " half-minutes · " + row.people + " people";
      byId("minute-note").textContent = "Fitbit reading error can range from " +
        row.mae.min_fitbit_raw.toFixed(3) + " to " + row.mae.max_fitbit_raw.toFixed(3) +
        " kcal/min. Even its smallest possible mean error exceeds the Apple model on this sample.";
      byId("minute-detail").textContent = "Each minute total can be divided between two halves in many ways. " +
        "The two bounds cover all nonnegative divisions after subtracting estimated rest. " +
        "The model here was trained on complete 30-second pairs. Only the heart rate channel can be swapped at this resolution.";
      return;
    }
    const scenario = experiment.sensitivity[panel];
    const r = scenario || (panel === "flags" ? experiment.all : experiment[panel]);
    const notes = {
      all: "Fitbit energy excludes estimated rest. The energy-only swap keeps Apple coverage. Switching both signals also changes the availability flag. The last row refits on earlier Fitbit data.",
      above_floor: "Exclude all minutes at the early minimum of 0.98 kcal. This also removes one test participant. Low expenditure can be genuine.",
      with_heart: "Require at least one aligned Fitbit heart rate value. Six minutes have none. This check cannot establish continuous wear.",
      flags: "The primary swap treats a reported minute as fully available. Compare it with keeping the original Apple coverage fraction or changing only that fraction.",
      floor: "Subtract the early minimum of 0.98 kcal/min instead of the participant’s estimated resting rate. This tests a common offset.",
      none: "Treat the published calorie value as active energy. The difference shows how much the resting convention matters.",
      minute_end: "Interpret the timestamp as the end of its minute. The main estimate uses the beginning. The heart rate clock stays fixed."
    };
    const labels = panel === "flags" ? {apple: "Apple model", flag_only: "Flag only",
        heart: "HR only", heart_flag: "HR + flag", amount: "Energy only", energy: "Energy + flag",
        fixed_mask: "HR + energy", both: "All three"} :
      scenario ? {apple: "Apple model", activity: "Activity median", fitbit_raw: "Fitbit reading", both: "Both signals"} :
      {activity: "Activity median", apple: "Apple model", heart: "Fitbit HR only", amount: "Fitbit energy only",
       both: "Both signals", apple_raw: "Apple reading", fitbit_raw: "Fitbit reading", retrained: "Refit on Fitbit"};
    bars("minute", r.mae, labels, 2.6);
    const diff = r.vs_apple.both;
    byId("minute-size").textContent = r.rows + " minutes · " + r.people + " people · " +
      diff.better + " had lower error with both signals switched";
    byId("minute-note").textContent = "Full swap minus Apple model: " + signed(diff.delta) +
      " kcal/min. Leaving out each scoring date in turn gives " + diff.omit_date.map(signed).join(" to ") + ".";
    byId("minute-detail").textContent = notes[panel];
  });
  connect("north", "northwestern.json", ["formula", "phase", "rule"], (data, formula, phase, rule) => {
    const suite = data.device_scores[formula];
    const row = (rule === "primary" ? suite.primary : suite.checks[rule])[phase];
    bars("north", row.mae, {raw: "ActiGraph", original: "Source model",
      reduced: "Nine inputs", activity_median: "Activity median"}, 4.1);
    const effect = row.paired?.original_minus_raw;
    const delta = effect ? effect.mae_delta : row.mae.original - row.mae.raw;
    byId("north-size").textContent = row.people + " people · " + row.windows + " " +
      (phase === "rest" ? "recovery" : "running") + " windows";
    byId("north-note").textContent = "Source model minus ActiGraph: " + signed(delta) + " kcal/min. " +
      (effect ? "Paired 95% interval: " + effect.interval_95.map(signed).join(" to ") +
         ". Error fell for " + effect.people_lower + " of " + row.people + " people." :
       rule.startsWith("offset_") ? "All three time shifts use the same interior windows for this phase." :
       "This check uses its own eligible windows. Compare the two formulas before switching rules.");
  });
})();
