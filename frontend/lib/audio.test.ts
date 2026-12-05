import assert from "node:assert/strict";
import { test } from "node:test";

import { Chunker, CHUNK_SAMPLES, decodePcm } from "./audio.ts";

test("one second at 48 kHz becomes ten 100 ms chunks, in any block size", () => {
  const chunker = new Chunker(48_000);
  const chunks = [];
  for (let i = 0; i < 375; i++) chunks.push(...chunker.push(new Float32Array(128).fill(0.5)));
  assert.equal(chunks.length, 10);
  assert.ok(chunks.every((c) => c.length === CHUNK_SAMPLES && c.every((v) => v === 16384)));
});

test("44.1 kHz keeps the right duration", () => {
  const chunker = new Chunker(44_100);
  const chunks = chunker.push(new Float32Array(44_100 * 2 + 10));
  assert.equal(chunks.length, 20);
});

test("loud samples are clipped", () => {
  const [chunk] = new Chunker(16_000).push(new Float32Array(CHUNK_SAMPLES).fill(2));
  assert.equal(chunk[0], 32767);
});

test("server audio is decoded as signed 16-bit", () => {
  const base64 = btoa(String.fromCharCode(0, 0, 0, 0x40, 0, 0x80));
  assert.deepEqual([...decodePcm(base64)], [0, 0.5, -1]);
});
