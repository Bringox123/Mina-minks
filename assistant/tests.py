"""Assistant tests. llm.call is mocked: valid JSON, invalid JSON, unknown slug, timeout -> fallback (ARCH §15)."""
from __future__ import annotations

import json
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from data import use_store
from data.memory import MemoryStore
from data.seed import load_seed

from . import llm, rules
from .validate import parse_model_output, plain_text, validate_response


def user(*texts: str) -> list[dict[str, str]]:
    return [{"role": "user", "content": t} for t in texts]


class RulesTests(SimpleTestCase):
    def setUp(self) -> None:
        self.menu = list(load_seed().services)

    def rec(self, *texts: str) -> dict:
        return rules.recommend(user(*texts), self.menu)

    def test_greeting_when_empty(self) -> None:
        res = self.rec()
        self.assertIn("first time", res["reply"])
        self.assertEqual(res["quick_replies"], [rules.CHIP_FIRST, rules.CHIP_BEFORE, rules.CHIP_REFILL])

    def test_first_natural_everyday_recommends_classic(self) -> None:
        res = self.rec("First set", "Natural", "Everyday", "Low upkeep")
        self.assertEqual(res["recommendation"]["slug"], "mm-classic")
        self.assertEqual(res["recommendation"]["alternative"], "doll-classic")
        self.assertIn("Book MM Classic", res["quick_replies"])

    def test_flow_asks_one_question_at_a_time(self) -> None:
        self.assertEqual(self.rec("First set")["progress"]["step"], 2)
        self.assertEqual(self.rec("First set", "Dramatic")["quick_replies"], rules.OCCASION_CHIPS)
        self.assertEqual(self.rec("First set", "Dramatic", "An event")["quick_replies"], rules.UPKEEP_CHIPS)

    def test_dramatic_event_is_mega(self) -> None:
        self.assertEqual(self.rec("Had lashes before", "Dramatic", "An event", "Skip")["recommendation"]["slug"], "mega-volume")

    def test_textured_and_fuller(self) -> None:
        self.assertEqual(self.rec("First set", "Textured", "A holiday", "Medium")["recommendation"]["slug"], "wet-set")
        self.assertEqual(self.rec("First set", "Fuller but wearable", "Everyday", "Medium")["recommendation"]["slug"], "hybrid")

    def test_refill_branch(self) -> None:
        self.assertIn("Which set", self.rec("Here for a refill")["reply"])
        self.assertEqual(self.rec("Here for a refill", "MM Classic")["recommendation"]["slug"], "mm-classic-refill")
        other = self.rec("Here for a refill", "Another set")
        self.assertEqual(other["recommendation"]["slug"], "classic-refill")
        self.assertIn("Mina will confirm", other["reply"])

    def test_combined_free_text(self) -> None:
        res = self.rec("It's my first time and I want something natural for work", "low")
        self.assertEqual(res["recommendation"]["slug"], "mm-classic")

    def test_medical_declines(self) -> None:
        res = self.rec("First set", "I have an allergy to glue")
        self.assertIsNone(res["recommendation"])
        self.assertIn("can't give advice", res["reply"])
        self.assertIn(rules.CHIP_WHATSAPP, res["quick_replies"])

    def test_availability_question(self) -> None:
        res = self.rec("Is Wednesday free?")
        self.assertIn("can't see the diary", res["reply"])

    def test_price_question_uses_menu(self) -> None:
        res = self.rec("How much is the Hybrid?")
        self.assertIn("GH₵ 350", res["reply"])

    def test_off_topic(self) -> None:
        self.assertIn("best at lashes", self.rec("What's the football score?")["reply"])

    def test_unsure_suggests_consultation(self) -> None:
        res = self.rec("First set", "Not sure, show me")
        self.assertEqual(res["recommendation"]["slug"], "consultation")
        self.assertIn(rules.CHIP_LOOKS, res["quick_replies"])

    def test_restart(self) -> None:
        res = self.rec("First set", "Natural", "Everyday", "Low", "Start again")
        self.assertIn("first time", res["reply"])


class ValidateTests(SimpleTestCase):
    def setUp(self) -> None:
        self.by_slug = {s.slug: s for s in load_seed().services}

    def test_plain_text_strips_html_and_markdown(self) -> None:
        self.assertEqual(plain_text("<b>Hi</b> **there** <script>x</script>", 100), "Hi there x")
        self.assertEqual(len(plain_text("a" * 700, 600)), 600)

    def test_parse_tolerates_fences(self) -> None:
        self.assertEqual(parse_model_output('```json\n{"reply": "hi"}\n```'), {"reply": "hi"})
        self.assertEqual(parse_model_output('Sure! {"reply": "hi"} hope that helps'), {"reply": "hi"})
        self.assertIsNone(parse_model_output("no json here"))
        self.assertIsNone(parse_model_output("[1, 2]"))

    def test_unknown_slug_dropped(self) -> None:
        out = validate_response({"reply": "Try this", "recommendation": {"slug": "free-mega-set"}}, self.by_slug)
        self.assertIsNone(out["recommendation"])

    def test_missing_reply_means_fallback(self) -> None:
        self.assertIsNone(validate_response({"recommendation": {"slug": "hybrid"}}, self.by_slug))


@override_settings(LLM_API_KEY="test-key", LLM_MODEL="test-model", ASSISTANT_RATE_LIMIT_PER_MIN=1000)
class AssistantApiTests(SimpleTestCase):
    def setUp(self) -> None:
        use_store(MemoryStore(load_seed()))
        cache.clear()

    def tearDown(self) -> None:
        use_store(None)

    def post(self, messages: list[dict[str, str]]):
        return self.client.post("/api/assistant", json.dumps({"messages": messages}), content_type="application/json")

    def test_valid_ai_json_is_enriched_from_store(self) -> None:
        model = json.dumps(
            {
                "reply": "The MM Classic suits you.",
                "recommendation": {"slug": "mm-classic", "alternative": "hybrid", "reason": "Natural"},
                "quick_replies": ["Book MM Classic"],
                "price": "GH₵ 1",  # ignored: prices come from the store
            }
        )
        with mock.patch.object(llm, "call", return_value=model):
            body = self.post(user("first set, natural")).json()
        self.assertEqual(body["mode"], "ai")
        self.assertEqual(body["recommendation"]["service"]["price_ghs"], "280.00")
        self.assertEqual(body["recommendation"]["alternative_service"]["slug"], "hybrid")

    def test_invalid_json_falls_back(self) -> None:
        with mock.patch.object(llm, "call", return_value="definitely not json"):
            body = self.post(user("First set")).json()
        self.assertEqual(body["mode"], "quick-match")
        self.assertTrue(body["reply"])

    def test_unknown_slug_from_model_is_dropped(self) -> None:
        with mock.patch.object(llm, "call", return_value='{"reply": "Try our Diamond set", "recommendation": {"slug": "diamond"}}'):
            body = self.post(user("First set")).json()
        self.assertEqual(body["mode"], "ai")
        self.assertIsNone(body["recommendation"])

    def test_timeout_falls_back(self) -> None:
        with mock.patch.object(llm, "call", side_effect=llm.LLMError("ReadTimeout")):
            body = self.post(user("First set", "Natural", "Everyday", "Low")).json()
        self.assertEqual(body["mode"], "quick-match")
        self.assertEqual(body["recommendation"]["slug"], "mm-classic")
        self.assertEqual(body["recommendation"]["service"]["duration_min"], 90)

    def test_medical_never_goes_to_model(self) -> None:
        with mock.patch.object(llm, "call") as called:
            body = self.post(user("my eyes get irritated, which set?")).json()
        called.assert_not_called()
        self.assertIn("can't give advice", body["reply"])

    @override_settings(LLM_API_KEY="")
    def test_no_key_is_quick_match(self) -> None:
        body = self.post(user("First set")).json()
        self.assertEqual(body["mode"], "quick-match")

    def test_bad_body(self) -> None:
        res = self.client.post("/api/assistant", json.dumps({"messages": "hi"}), content_type="application/json")
        self.assertEqual(res.status_code, 400)

    @override_settings(ASSISTANT_RATE_LIMIT_PER_MIN=2, LLM_API_KEY="")
    def test_rate_limit(self) -> None:
        self.post(user("hi"))
        self.post(user("hi"))
        res = self.post(user("hi"))
        self.assertEqual(res.status_code, 429)
        self.assertEqual(res.json()["error"]["code"], "RATE_LIMITED")
