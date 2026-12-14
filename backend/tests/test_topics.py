import unittest

from backend.app.brain.rag_engine import RAGEngine, RetrievedChunk


def engine_with(facts: list[dict]) -> RAGEngine:
    engine = RAGEngine.__new__(RAGEngine)  # no database needed
    engine.persona = {"core_facts": facts}
    engine.private_facts = []
    return engine


class TopicsTest(unittest.TestCase):
    def test_project_topic_then_category_without_repeats(self):
        engine = engine_with([
            {"id": "proj-a", "topic": "AI Varta", "category": "projects"},
            {"id": "proj-b", "topic": "AI Varta", "category": "projects"},
            {"id": "skills-db", "category": "skills"},
        ])
        chunks = [
            RetrievedChunk("proj-a", "", "projects", 0.3),
            RetrievedChunk("skills-db", "", "skills", 0.4),
            RetrievedChunk("proj-b", "", "projects", 0.5),
        ]
        self.assertEqual(engine.topics_for(chunks), ["AI Varta", "Skills"])

    def test_no_facts_means_no_topics(self):
        # Fixed replies (greetings, refused skills) retrieve nothing, so nothing is claimed.
        self.assertEqual(engine_with([]).topics_for([]), [])

    def test_a_reply_that_used_no_facts_names_none(self):
        from backend.app.brain.rag_engine import NO_CONTEXT_REPLY

        engine = engine_with([{"id": "w", "category": "work"}])
        chunks = [RetrievedChunk("w", "", "work", 0.4)]
        self.assertEqual(engine.topics_for(chunks, NO_CONTEXT_REPLY), [])
        self.assertEqual(engine.topics_for(chunks, "I'm looking for a job."), ["Work"])

    def test_every_project_fact_names_its_project(self):
        import json
        from backend.app.brain.rag_engine import PERSONA_PATH

        facts = json.loads(PERSONA_PATH.read_text())["core_facts"]
        untagged = [f["id"] for f in facts if f["category"] == "projects" and not f.get("topic")]
        self.assertEqual(untagged, [])


if __name__ == "__main__":
    unittest.main()
