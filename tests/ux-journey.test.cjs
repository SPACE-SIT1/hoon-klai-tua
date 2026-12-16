const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

// Load the browser's pure display and quiz rules without starting the router.
const source = fs.readFileSync("poc/web/app.js", "utf8").split("const STEPS")[0];
const rules = vm.runInNewContext(source + "\n({ pageLabel, missingQuiz })");

test("a citation identifies printed and PDF pages when they differ", () => {
  assert.equal(rules.pageLabel({ page: 138, printedPage: 136 }), "หน้าพิมพ์ 136 (PDF หน้า 138)");
  assert.equal(rules.pageLabel({ page: 138 }), "PDF หน้า 138");
  assert.equal(rules.pageLabel({ page: 16, printedPage: 16 }), "หน้า 16");
  assert.equal(rules.pageLabel({}), "ดูที่มา");
});

test("missing quiz answers use displayed order and accept the first option", () => {
  assert.deepEqual(Array.from(rules.missingQuiz([{id:"b"}, {id:"c"}, {id:"a"}], {b:0})), [2, 3]);
});

test("the account guide shows the official application before the preparation notes", async () => {
  const app = fs.readFileSync("poc/web/app.js", "utf8");
  const startSource = app.slice(app.indexOf("// ---------- แนะนำการเปิดบัญชี"), app.indexOf("async function servicesPage"));
  const services = JSON.parse(fs.readFileSync("poc/data/services.json", "utf8"));
  const { startPage } = vm.runInNewContext(startSource + "\n({ startPage })", {
    getJSON: async () => ({ body: services }),
    el: (tag, attrs, ...children) => ({ tag, attrs, children }),
    page: (...content) => { rendered = content; },
    readStore: () => [],
    svgIcon: () => null,
  });
  let rendered;
  await startPage();

  function* elements(value) {
    if (Array.isArray(value)) {
      for (const item of value) yield* elements(item);
    } else if (value?.tag) {
      yield value;
      yield* elements(value.children);
    }
  }

  const nodes = [...elements(rendered)];
  const application = nodes.find(n => n.attrs?.href === services.find(s => s.eopening).url);
  const preparation = nodes.find(n => n.attrs?.id === "start-preparation");
  assert.equal(application?.attrs.target, "_blank");
  assert.ok(preparation && nodes.indexOf(application) < nodes.indexOf(preparation));
  assert.ok(nodes.some(n => n.attrs?.href === services.find(s => s.id === "contact").url));
  assert.ok(!nodes.some(n => n.tag === "input"));
});
