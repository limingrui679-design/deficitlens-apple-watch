import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {choices, signalView} from "../showcase/signal-value.mjs";

const load = path => JSON.parse(readFileSync(new URL(path, import.meta.url)));
const report = load("../showcase/signal-value.json");
test("the explorer publishes the exact matched-input artifact", () => {
  assert.deepEqual(report, load("../transfer/signal_value.json"));
  assert.equal(report.unit, "kcal/min");
  assert.equal(report.window_seconds, 30);
});
test("all views use paired person-level changes and all rows start at zero", () => {
  let views = 0;
  for (const [panel, sections] of Object.entries(report.panels)) {
    const {groups, refs} = choices(panel);
    assert.deepEqual(Object.keys(groups).sort(), Object.keys(sections).sort());
    for (const [group, block] of Object.entries(sections)) {
      assert.deepEqual(Object.keys(refs).sort(), Object.keys(block.full_minus).sort());
      for (const ref of Object.keys(refs)) {
        const view = signalView(report, panel, group, ref);
        const delta = block.full_minus[ref];
        assert.ok(view.scope.includes(block.people + " people"));
        assert.ok(view.result.includes("Lower for " + delta.wins));
        assert.equal(view.result.includes("higher error"), delta.difference > 0);
        assert.equal(view.sensitivity.includes("Omitting one date"), Boolean(delta.omit_day));
        assert.equal(view.rows.find(r => r.role === "selected").key, ref);
        assert.equal(view.rows.find(r => r.role === "full").key, "full");
        const maximum = Math.max(...Object.values(block.mae));
        for (const row of view.rows) {
          assert.equal(row.text, block.mae[row.key].toFixed(["freedson", "vm3"].includes(panel) && group === "rest" ? 4 : 3));
          assert.equal(row.width, block.mae[row.key] / maximum * 100);
        }
        views++;
      }
    }
  }
  assert.equal(views, 80);
});
test("lab protocols remain separate and their differing baselines are visible", () => {
  assert.match(signalView(report,"heldout","all","median").result, /higher error/);
  assert.match(signalView(report,"later","all","median").result, /lower error/);
  assert.match(signalView(report,"heldout","running","profile").result, /higher error/);
  for (const rule of ["freedson", "vm3"]) {
    const model = signalView(report,rule,"running","raw");
    assert.match(model.context, /same waist recordings/);
    assert.equal(model.result.includes("higher error"), rule === "vm3");
    assert.match(model.scope, /130 windows/);
    assert.throws(() => signalView(report,rule,"all","profile"));
    assert.throws(() => signalView(report,rule,"running","stage_shuffle"));
  }
  assert.throws(() => choices("__proto__"));
});
test("inconsistent evidence cannot be plotted", () => {
  const invalid = structuredClone(report);
  invalid.panels.later.all.full_minus.median.difference = 3;
  assert.throws(() => signalView(invalid,"later","all","median"));
});
