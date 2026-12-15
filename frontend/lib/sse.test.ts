import assert from "node:assert/strict";
import { test } from "node:test";

import { readEvents } from "./sse.ts";

function streamOf(pieces: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const piece of pieces) controller.enqueue(encoder.encode(piece));
      controller.close();
    },
  });
}

async function all(pieces: string[]) {
  const events = [];
  for await (const event of readEvents(streamOf(pieces))) events.push(event);
  return events;
}

test("events split anywhere by the network arrive whole", async () => {
  const text = 'data: {"type":"token","text":"Hi"}\n\ndata: {"type":"done"}\n\n';
  const expected = [{ type: "token", text: "Hi" }, { type: "done" }];
  assert.deepEqual(await all([text]), expected);
  assert.deepEqual(await all([...text]), expected); // one character at a time
});

test("an unfinished last event is not used", async () => {
  assert.deepEqual(await all(['data: {"type":"done"}\n\ndata: {"type":"tok']), [{ type: "done" }]);
});
