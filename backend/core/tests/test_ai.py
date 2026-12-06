from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from core.ai import AIError, models_for, parse_json, run_json, run_text


def reply(text, tokens_in=100, tokens_out=20):
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(input_tokens=tokens_in, output_tokens=tokens_out),
    )


class FakeClient:
    def __init__(self, *texts):
        self.texts = list(texts)
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return reply(self.texts.pop(0))


@override_settings(AI_MODEL_FAST="claude-haiku-5-5", AI_MODEL_STRONG="claude-sonnet-5-5", ANTHROPIC_API_KEY="x")
class AIRouterTests(SimpleTestCase):
    def test_haiku_is_used_first(self):
        client = FakeClient('{"rings": []}')
        result = run_json("read_pedigree", "sys", "hola", client=client)
        self.assertEqual(result.model, "claude-haiku-5-5")
        self.assertEqual(client.calls[0]["model"], "claude-haiku-5-5")
        self.assertEqual(client.calls[0]["max_tokens"], 1500)
        self.assertEqual(len(client.calls), 1)

    def test_falls_back_to_sonnet_once_when_json_is_bad(self):
        client = FakeClient("no es json", '```json\n{"rings": ["BE-25-6100101"]}\n```')
        result = run_json("read_pedigree", "sys", "hola", client=client)
        self.assertEqual(result.model, "claude-sonnet-5-5")
        self.assertEqual([c["model"] for c in client.calls], ["claude-haiku-5-5", "claude-sonnet-5-5"])
        self.assertEqual(result.data["rings"], ["BE-25-6100101"])

    def test_validation_failure_triggers_fallback_then_error(self):
        def need_rings(data):
            if "rings" not in data:
                raise ValueError("faltan anillas")

        client = FakeClient("{}", "{}")
        with self.assertRaises(AIError):
            run_json("read_pedigree", "sys", "hola", validate=need_rings, client=client)
        self.assertEqual(len(client.calls), 2)

    def test_summaries_never_use_the_expensive_model(self):
        self.assertEqual(models_for("summarize_case"), ["claude-haiku-5-5"])
        client = FakeClient("Resumen corto.")
        result = run_text("summarize_case", "sys", "caso", client=client)
        self.assertEqual(result.data, "Resumen corto.")
        self.assertEqual(client.calls[0]["max_tokens"], 400)

    def test_parse_json_with_surrounding_text(self):
        self.assertEqual(parse_json('Aquí tienes: {"a": 1} gracias'), {"a": 1})
        with self.assertRaises(ValueError):
            parse_json("nada")

    @override_settings(ANTHROPIC_API_KEY="")
    def test_missing_key_is_a_clear_error(self):
        with self.assertRaises(AIError):
            run_json("read_pedigree", "sys", "hola")
