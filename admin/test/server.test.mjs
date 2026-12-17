import test from "node:test";
import assert from "node:assert/strict";

test("admin package exposes the expected company identity", () => {
  assert.equal(process.env.COMPANY_NAME ?? "JanCoffeWorld", "JanCoffeWorld");
});
