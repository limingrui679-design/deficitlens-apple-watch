import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = rel => readFileSync(new URL('../' + rel, import.meta.url), 'utf8');
const raw = read('showcase/field-data.js').trim();
const prefix = 'window.fieldData = ';
assert.ok(raw.startsWith(prefix) && raw.endsWith(';'));
const {report, splits} = JSON.parse(raw.slice(prefix.length, -1));

test('site payload matches both independently produced comparison files', () => {
  assert.deepEqual(report, JSON.parse(read('transfer/field_choice.json')));
  assert.deepEqual(splits, JSON.parse(read('transfer/field_choice_five.json')));
  assert.equal(splits.five_person_splits, 142506);
  for (const counts of Object.values(splits.versus_apple_on_same_25)) {
    assert.equal(counts.better + counts.worse + counts.tied, splits.five_person_splits);
  }
});
test('all chart states support the fixed axes and explanatory text', () => {
  let states = 0;
  for (const data of [report.all,report.complete]) {
    assert.deepEqual(data.mean.map(x => x.people_to_select), data.majority.map(x => x.people_to_select));
    for (const row of [...data.mean,...data.majority]) {
      states++;
      assert.ok(row.held_out > data.fixed.Apple && row.held_out < 30);
      if (row.people_to_select) {
        assert.ok(row.optimism_pp > 0 && row.apparent > 0 && row.apparent < row.held_out);
      } else assert.equal(row.apparent, null);
    }
  }
  assert.equal(states, 28);
  for (const name of ['index','transfer']) assert.match(read('showcase/' + name + '.html'), /href="field.html"/);
});
