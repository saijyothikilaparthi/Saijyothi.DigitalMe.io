import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import httpx

from backend.app.brain.llm import HostedLLM, LLMError, load_key
from backend.app.brain.memory import Conversation
from backend.app.brain.rag_engine import BUSY_REPLY, OFFLINE_PREFIX, UNAVAILABLE_REPLY, RAGEngine, RetrievedChunk


def events(*pieces: str) -> bytes:
    lines = [f"data: {json.dumps({'choices': [{'delta': {'content': p}}]})}" for p in pieces]
    reasoning = f"data: {json.dumps({'choices': [{'delta': {'reasoning': 'hidden'}}]})}"
    return "\n\n".join([reasoning, *lines, "data: [DONE]"]).encode()


def hosted(handler) -> HostedLLM:
    return HostedLLM("k", "openai/gpt-oss-20b", httpx.MockTransport(handler), httpx.MockTransport(handler))


class HostedLLMTest(unittest.IsolatedAsyncioTestCase):
    async def test_streams_reply_text_without_reasoning(self):
        llm = hosted(lambda r: httpx.Response(200, content=events("AI‑native ", "developer.")))
        self.assertEqual("".join(llm.stream([], 0.1)), "AI-native developer.")
        self.assertEqual([t async for t in llm.astream([], 0.1)], ["AI-native ", "developer."])

    async def test_rate_limit_is_marked_busy(self):
        llm = hosted(lambda r: httpx.Response(429, text="slow down"))
        with self.assertRaises(LLMError) as caught:
            [t async for t in llm.astream([], 0.1)]
        self.assertTrue(caught.exception.busy)

    async def test_network_failure_is_an_llm_error(self):
        def refuse(request):
            raise httpx.ConnectError("no network")

        with self.assertRaises(LLMError):
            list(hosted(refuse).stream([], 0.1))

    def test_key_is_read_from_env_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", clear=True):
            env = Path(tmp) / ".env"
            env.write_text("OTHER=1\nGROQ_API_KEY='abc'\n")
            self.assertEqual(load_key(env), "abc")
            env.write_text("GROQ_API_KEY=\n")
            self.assertIsNone(load_key(env))


class EngineWithHostedModelTest(unittest.IsolatedAsyncioTestCase):
    def engine(self, handler) -> RAGEngine:
        engine = RAGEngine.__new__(RAGEngine)  # no database needed to generate
        engine.persona = {"identity": {"name": "A", "title": "dev"}}
        engine.private_facts = [{"text": "My phone number is 123."}]
        engine.hosted, engine.canary, engine.system_prompt = hosted(handler), "CNRY-x", "rules"
        return engine

    async def reply(self, engine, chunks, history=None):
        return "".join([t async for t in engine.astream("Where did you study?", chunks, history)])

    async def test_failure_gives_the_closest_fact_and_is_not_remembered(self):
        chunk = RetrievedChunk("e", "I studied at X.", "education", 0.2)
        for status in (500, 429):
            history = Conversation()
            engine = self.engine(lambda r, s=status: httpx.Response(s, text="no"))
            with self.assertLogs("backend.app.brain.rag_engine", "WARNING"):
                self.assertEqual(await self.reply(engine, [chunk], history), f"{OFFLINE_PREFIX} I studied at X.")
            self.assertEqual(history.questions(), [])

    def test_failure_never_shows_a_private_fact_or_replaces_shown_text(self):
        from backend.app.brain.llm import LLMError

        private = [RetrievedChunk("p", "Secret.", "x", 0.1, private=True)]
        public = [RetrievedChunk("e", "I studied at X.", "x", 0.1)]
        with self.assertLogs("backend.app.brain.rag_engine", "WARNING"):
            self.assertEqual(RAGEngine._failure_reply(LLMError("down", False), False, private), UNAVAILABLE_REPLY)
            self.assertEqual(RAGEngine._failure_reply(LLMError("slow", True), True, public), f" {BUSY_REPLY}")

    async def test_private_fact_is_never_sent(self):
        sent = []
        engine = self.engine(lambda r: sent.append(r) or httpx.Response(200, content=events("ok.")))
        for chunk in [
            RetrievedChunk("p", "Anything.", "x", 0.1, private=True),
            RetrievedChunk("q", "My phone number is 123.", "x", 0.1),
        ]:
            with self.assertRaises(ValueError):
                await self.reply(engine, [chunk])
        self.assertEqual(sent, [])


class MissingKeyTest(unittest.IsolatedAsyncioTestCase):
    async def test_startup_names_the_missing_key(self):
        engine = mock.Mock(hosted=None)
        with self.assertRaisesRegex(RuntimeError, "GROQ_API_KEY"):
            await RAGEngine.awarmup(engine)


if __name__ == "__main__":
    unittest.main()
