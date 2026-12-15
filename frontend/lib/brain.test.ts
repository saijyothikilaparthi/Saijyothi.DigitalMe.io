import assert from "node:assert/strict";
import { test } from "node:test";

import { serverUrl } from "./brain.ts";

const tunnel = { protocol: "https:", host: "abc.trycloudflare.com" };

test("a configured address wins, in either scheme", () => {
  assert.equal(serverUrl("http", "ws://localhost:8765/", tunnel), "http://localhost:8765");
  assert.equal(serverUrl("ws", "ws://localhost:8765", tunnel), "ws://localhost:8765");
  assert.equal(serverUrl("http", "https://server.example.com", tunnel), "https://server.example.com");
  assert.equal(serverUrl("ws", "https://server.example.com", tunnel), "wss://server.example.com");
});

test("otherwise the page's own server, secure when the page is", () => {
  assert.equal(serverUrl("http", "", tunnel), "https://abc.trycloudflare.com");
  assert.equal(serverUrl("ws", undefined, tunnel), "wss://abc.trycloudflare.com");
  assert.equal(serverUrl("ws", undefined, { protocol: "http:", host: "localhost:8765" }), "ws://localhost:8765");
});

test("nothing to go on while the page is built", () => {
  assert.equal(serverUrl("http", undefined, undefined), "");
});
