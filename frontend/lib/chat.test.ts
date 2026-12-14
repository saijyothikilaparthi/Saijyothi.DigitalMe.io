import assert from "node:assert/strict";
import { test } from "node:test";

import { applyEvent, FAILED_REPLY, failOpenTurn, newTurn } from "./chat.ts";

const start = () => [newTurn("Where did you study?")];

test("tokens build up the answer until done", () => {
  let turns = applyEvent(start(), { type: "token", text: "I studied" });
  turns = applyEvent(turns, { type: "token", text: " there." });
  turns = applyEvent(turns, { type: "done" });
  assert.equal(turns[0].answer, "I studied there.");
  assert.equal(turns[0].status, "done");
});

test("only web links are kept", () => {
  const links = [
    { label: "ok", url: "https://example.com" },
    { label: "bad", url: "javascript:alert(1)" },
  ];
  const turns = applyEvent(start(), { type: "sources", links });
  assert.deepEqual(turns[0].links.map((l) => l.label), ["ok"]);
});

test("an error closes the question with a plain message", () => {
  const turns = applyEvent(start(), { type: "error", detail: "internal detail" });
  assert.equal(turns[0].answer, FAILED_REPLY);
  assert.equal(turns[0].status, "failed");
});

test("a dropped connection keeps the text received", () => {
  const turns = failOpenTurn(applyEvent(start(), { type: "token", text: "Half an answer." }));
  assert.equal(turns[0].answer, "Half an answer.");
  assert.equal(turns[0].status, "failed");
});

test("events after an answer is finished change nothing", () => {
  const finished = applyEvent(start(), { type: "done" });
  assert.equal(applyEvent(finished, { type: "token", text: "late" }), finished);
  assert.equal(failOpenTurn(finished), finished);
});

test("topics sent after the reply are kept with the answer", () => {
  let turns = applyEvent(start(), { type: "sources", links: [] });
  turns = applyEvent(turns, { type: "token", text: "I know SQLite." });
  turns = applyEvent(turns, { type: "topics", topics: ["Skills", "AI Varta"] });
  assert.deepEqual(turns[0].topics, ["Skills", "AI Varta"]);
});

test("an answer without a topics event names no topics", () => {
  const turns = applyEvent(start(), { type: "done" });
  assert.deepEqual(turns[0].topics, []);
});
