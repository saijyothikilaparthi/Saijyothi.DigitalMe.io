import assert from "node:assert/strict";
import { test } from "node:test";

import { applyEvent, failOpenTurn, type Turn } from "./chat.ts";
import { applyVoiceEvent, failVoiceTurns, type VoiceEvent } from "./voice.ts";

const run = (events: VoiceEvent[], turns: Turn[] = []) =>
  events.reduce((t, e) => applyVoiceEvent(t, 1, e), turns);
const heard = (turn: number, text: string): VoiceEvent => ({ type: "transcript", turn, text });

test("events go to their own turn when two are open", () => {
  const turns = run([
    heard(1, "one"),
    heard(2, "two"),
    { type: "token", turn: 1, text: "first" },
    { type: "done", turn: 1 },
  ]);
  assert.deepEqual(turns.map((t) => [t.question, t.answer, t.status]), [
    ["one", "first", "done"],
    ["two", "", "waiting"],
  ]);
});

test("a rejoined question replaces what was shown", () => {
  const turns = run([heard(1, "tell me about"), heard(1, "tell me about your projects")]);
  assert.deepEqual(turns.map((t) => t.question), ["tell me about your projects"]);
});

test("the same number in a new mic session is a new question", () => {
  const turns = applyVoiceEvent(run([heard(1, "one")]), 2, heard(1, "again"));
  assert.equal(turns.length, 2);
});

test("typed-chat events never touch a spoken question", () => {
  const turns = run([heard(1, "one")]);
  assert.equal(applyEvent(turns, { type: "token", text: "x" }), turns);
  assert.equal(failOpenTurn(turns), turns);
});

test("a lost connection closes only unanswered questions", () => {
  const turns = failVoiceTurns(run([heard(1, "one"), { type: "done", turn: 1 }, heard(2, "two")]), 1);
  assert.deepEqual(turns.map((t) => t.status), ["done", "failed"]);
});
