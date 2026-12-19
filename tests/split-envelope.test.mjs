import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { envelopeView } from "../showcase/envelope.mjs";

const read = name => readFileSync(new URL("../" + name, import.meta.url), "utf8");
const source = read("transfer/split_envelope.json");
const report = JSON.parse(source);

test("homepage and explorer share the release, including the static fallback", () => {
  assert.equal(read("showcase/split-envelope.json"), source);
  for (const page of ["index", "transfer"]) {
    const html = read("showcase/" + page + ".html");
    assert.match(html, /src="envelope.mjs"/);
    const chart = html.match(/<figure id="bound-chart">([\s\S]+?)<\/figure>/)[1];
    for (const value of Object.values(report.panels.reported.mae)) {
      assert.ok(chart.includes(value.toFixed(3)));
    }
  }
});

for (const mask of ["reported", "original_mask"]) {
  for (const metric of ["error", "change"]) {
    test("Model display: " + mask + " " + metric, () => {
      const view = envelopeView(report, mask, metric);
      const item = report.panels[mask];
      assert.deepEqual(view.points.map(p => p.key), ["lower", "equal", "apple", "upper"]);
      assert.equal(view.points[0].location, 0);
      assert.ok(Math.abs(view.points[3].location - 100) < 1e-8);
      for (const p of view.points) {
        const expected = metric === "error" ? item.mae[p.key] :
          p.key === "apple" ? 0 : item.vs_apple[p.key].delta;
        assert.equal(p.value, expected);
        assert.equal(Number(p.text.replace("−","-")), Number(expected.toFixed(3)));
      }
      assert.ok(view.points[1].location < view.points[2].location);
      assert.ok(view.points[2].location < view.points[3].location);
      assert.ok(item.vs_apple.lower.omit_date[1] < 0 && item.vs_apple.upper.omit_date[0] > 0);
    });
  }
}
test("invalid control or changed ordering must not silently draw a misleading scale", () => {
  assert.throws(() => envelopeView(report, "bad", "error"));
  assert.throws(() => envelopeView(report, "reported", "bad"));
  const modified = JSON.parse(source);
  modified.panels.reported.mae.upper = 0.75;
  assert.throws(() => envelopeView(modified, "reported", "error"));
});
