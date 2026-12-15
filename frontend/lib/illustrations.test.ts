import assert from "node:assert/strict";
import { test } from "node:test";

import { illustrationFor } from "./illustrations.ts";

test("topics pick their picture", () => {
  assert.equal(illustrationFor(["Education"]), "cap");
  assert.equal(illustrationFor(["Skills", "Digital Me"]), "laptop");
  assert.equal(illustrationFor(["AI Varta"]), "rocket");
  assert.equal(illustrationFor(["Digital Me"]), "robot");
  assert.equal(illustrationFor(["Goals", "About"]), "bulb");
  assert.equal(illustrationFor(["Work", "Contact"]), "rocket");
  assert.equal(illustrationFor(["Contact"]), "mail");
});

test("unknown or no topics get the robot", () => {
  assert.equal(illustrationFor([]), "robot");
  assert.equal(illustrationFor(["Something new"]), "robot");
  assert.equal(illustrationFor(["Something new", "Interests"]), "heart");
});
