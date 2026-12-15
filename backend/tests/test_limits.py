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

    def test_the_servers_own_page_is_allowed(self):
        self.assertTrue(origin_allowed("https://abc-def.trycloudflare.com", host="abc-def.trycloudflare.com"))
        self.assertTrue(origin_allowed("http://localhost:8765", host="localhost:8765"))
        self.assertFalse(origin_allowed("https://evil.example", host="abc-def.trycloudflare.com"))
        self.assertFalse(origin_allowed("https://abc-def.trycloudflare.com.evil.example", host="abc-def.trycloudflare.com"))


class EndpointLimits(unittest.TestCase):
    """The endpoints with the limits already used up, so no model is needed."""

    def setUp(self):
        app.state.ready = True  # skip loading the models
        app.state.engine = app.state.stt = None
        app.state.limits = Limits(per_minute=0, connections_each=1)
        self.client = TestClient(app)  # not a context manager: the real startup doesn't run

    def test_question_over_the_limit_gets_the_reason(self):
        r = self.client.post("/chat", json={"question": "hi"})
        self.assertEqual((r.status_code, r.json()["detail"]), (429, LIMIT_REPLY))
        self.assertEqual(app.state.limits._open["chat"], {})  # released again

    def test_too_many_answers_at_once(self):
        app.state.limits.connect("chat", "testclient")
        r = self.client.post("/chat", json={"question": "hi"})
        self.assertEqual(r.status_code, 429)
        self.assertIn("at once", r.json()["detail"])

    def test_other_websites_are_refused(self):
        r = self.client.post("/chat", json={"question": "hi"}, headers={"origin": "https://example.com"})
        self.assertEqual(r.status_code, 403)
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect("/ws/talk", headers={"origin": "https://example.com"}) as ws:
                ws.receive_json()

    def test_bad_input_is_rejected(self):
        for body in [{}, {"question": ""}, {"question": "x" * 501}, {"question": "hi", "audience": "boss"},
                     {"question": "hi", "memory": "x" * 20_000}]:
            self.assertEqual(self.client.post("/chat", json=body).status_code, 422, body)

    def test_voice_off_says_so(self):
        with self.client.websocket_connect("/ws/talk") as ws:
            self.assertIn("Voice isn't available", ws.receive_json()["detail"])


if __name__ == "__main__":
    unittest.main()
