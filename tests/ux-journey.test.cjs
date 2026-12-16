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
