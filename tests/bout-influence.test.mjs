import {readFileSync} from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import {participantSensitivity} from "../showcase/influence.mjs";

const all = JSON.parse(readFileSync(new URL("../showcase/bout-totals.json", import.meta.url)));
const close = (x, y) => assert.ok(Math.abs(x - y) < 1e-9, x + " vs " + y);
const mean = values => values.reduce((a, b) => a + b, 0) / values.length;

// Build the two model MAEs separately, from scratch, after each deletion.
function reference(rows, key) {
  return mean([...new Set(rows.map(b => b.person))].map(p =>
    mean(rows.filter(b => b.person === p).map(b => Math.abs(b[key] - b.y_true)))));
}

test("every exclusion matches full recomputation within its activity", () => {
  let checks = 0;
  for (const group of [null, ...new Set(all.map(b => b.activity))]) {
    const rows = all.filter(b => !group || b.activity === group);
    const value = participantSensitivity(rows);
    for (const {person, mean: estimate} of [{person: null, mean: value.mean}, ...value.omitted]) {
      const keep = rows.filter(b => b.person !== person);
      close(estimate, reference(keep, "apple_raw") - reference(keep, "ensemble"));
      checks++;
    }
  }
  assert.equal(checks, 114);
});

test("one participant with many bouts gets one vote", () => {
  const a = {person: "a", y_true: 10, apple_raw: 8, ensemble: 10};
  const b = {person: "b", y_true: 10, apple_raw: 10, ensemble: 14};
  const v = participantSensitivity([a, a, a, a, b]);
  assert.deepEqual([v.n, v.mean, v.low, v.high, v.positive], [2, -1, -4, 2, 1]);
  assert.throws(() => participantSensitivity([a, a]), /two participants/);
  assert.throws(() => participantSensitivity([a, {...b, y_true: null}]), /finite/);
});

test("aggregate direction holds but the high-intensity running result can reverse", () => {
  const pooled = participantSensitivity(all);
  assert.equal(pooled.positive, 17);
  close(pooled.low, 1.5889987222);
  close(pooled.high, 2.0956037002);
  const subset = participantSensitivity(all.filter(b => b.activity === "run_high"));
  assert.equal(subset.n, 11);
  assert.equal(subset.positive, 1);
  assert.ok(subset.mean < 0 && subset.high > 0);
});
