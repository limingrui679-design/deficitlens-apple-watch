// Confirm that the interactive chart ships with the reviewed data and working inputs.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const read=f=>fs.readFileSync(path.join(__dirname,f),"utf8");
const site="showcase/";
const page=read(site+"trial.html");
const study=JSON.parse(read("transfer/trial.json"));
const payload=JSON.parse(page.split('<script type="application/json" id="source">')[1].split('</script>')[0]);
assert.deepEqual(payload,study);
assert.ok(read(site+"field.html").includes('href="trial.html"'));
assert.ok(page.includes('href="trial.css"') && read(site+"trial.css").includes("focus-visible"));
assert.ok(page.includes('src="trial.js"'));
assert.equal([...page.matchAll(/<select[^>]*>([\s\S]*?)<\/select>/g)].reduce((n,m)=>n*(m[1].match(/<option /g)||[]).length,1),96);
assert.ok(read("transfer/TRIAL.md").includes("trial.html"));
const view=read(site+"trial.js");
new (require("node:vm").Script)(view);
assert.ok(view.includes("createObjectURL") && view.includes("URLSearchParams"));
console.log("96 trial settings and embedded results match");
