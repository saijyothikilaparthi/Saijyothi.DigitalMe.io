import unittest

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app.guardrails.limits import LIMIT_REPLY, TOTAL_LIMIT_REPLY, AudioBudget, Limits, origin_allowed
from backend.app.main import app


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class LimitsTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()

    def test_per_minute_then_free_again(self):
        limits = Limits(per_minute=2, clock=self.clock)
        self.assertEqual([limits.question("a") for _ in range(3)], [None, None, LIMIT_REPLY])
        self.assertIsNone(limits.question("b"))
        self.clock.now = 60
        self.assertIsNone(limits.question("a"))

    def test_per_hour(self):
        limits = Limits(per_minute=10, per_hour=2, clock=self.clock)
        for t in (0, 100):
            self.clock.now = t
            self.assertIsNone(limits.question("a"))
        self.clock.now = 3000
        self.assertEqual(limits.question("a"), LIMIT_REPLY)
        self.clock.now = 3600
        self.assertIsNone(limits.question("a"))

    def test_total_for_everyone(self):
        limits = Limits(total_per_day=2, clock=self.clock)
        self.assertEqual([limits.question(v) for v in "abc"], [None, None, TOTAL_LIMIT_REPLY])
        self.clock.now = 86_400
        self.assertIsNone(limits.question("c"))

    def test_connection_caps(self):
        limits = Limits(connections_each=1, connections_total=2)
        self.assertEqual([limits.connect("chat", v) for v in "aabc"], [True, False, True, False])
        limits.disconnect("chat", "a")
        self.assertTrue(limits.connect("chat", "c"))

    def test_audio_faster_than_a_microphone_is_refused(self):
        budget = AudioBudget(clock=self.clock)
        for second in range(30):                       # real time: fine
            self.clock.now = second
            self.assertTrue(budget.take(32_000), second)
        self.assertFalse(budget.take(32_000 * 20))     # a flood
        old = AudioBudget(clock=self.clock)
        self.clock.now += 601
        self.assertFalse(old.take(10))

    def test_origins(self):
        self.assertTrue(origin_allowed("http://localhost:3000"))
        self.assertTrue(origin_allowed(None))
        self.assertFalse(origin_allowed("https://example.com"))


class EndpointLimits(unittest.TestCase):
    """The endpoints with the limits already used up, so no model is needed."""

    def setUp(self):
        app.state.engine = None
        app.state.limits = Limits(per_minute=0, connections_each=1)
        self.client = TestClient(app)  # not a context manager: the real startup doesn't run

    def test_http_question_over_the_limit(self):
        self.assertEqual(self.client.post("/chat", json={"question": "hi"}).status_code, 429)

    def test_socket_question_over_the_limit_gets_the_reason(self):
        with self.client.websocket_connect("/ws/chat") as ws:
            ws.send_json({"question": "hi"})
            self.assertEqual(ws.receive_json(), {"type": "token", "text": LIMIT_REPLY})
            self.assertEqual(ws.receive_json()["type"], "done")

    def test_other_origin_and_extra_connection_are_closed(self):
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect("/ws/chat", headers={"origin": "https://example.com"}):
                pass
        with self.client.websocket_connect("/ws/chat"):
            with self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect("/ws/chat"):
                    pass
        with self.client.websocket_connect("/ws/chat"):
            pass  # the first one was released

    def test_bad_input_gets_an_error_and_the_socket_stays_open(self):
        with self.client.websocket_connect("/ws/chat") as ws:
            for send, value in [(ws.send_bytes, b"\x00"), (ws.send_text, "[" * 100_000), (ws.send_text, "[" * 3000),
                                (ws.send_text, "hello"), (ws.send_text, '{"question": ""}')]:
                send(value)
                self.assertEqual(ws.receive_json()["type"], "error")


if __name__ == "__main__":
    unittest.main()
