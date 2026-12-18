"""GENBU-295: the installer's look at a language model house, what it offers and what it leaves alone."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from jarvis_crown import ai_check  # noqa: E402
from jarvis_crown import home_assistant as ha  # noqa: E402

AGENT = "conversation.jarvis"


class ModelHouse:
    """A house whose Assist pipeline talks to an Ollama agent, with a pipeline nobody uses."""

    def __init__(self, *, agent=AGENT, platform="ollama", expose_new=True, options=None, addon="started",
                 stt_source="user", supervisor=True, behind_genbu=False):
        self.agent, self.platform, self.expose_new = agent, platform, expose_new
        self.options = {"model": "qwen3.5:4b", "prompt": "Du bist ein Sprachassistent.", "think": True,
                        "keep_alive": 300, "num_ctx": 8192, "max_history": 6, "llm_hass_api": ["assist"]}
        self.options.update(options or {})
        self.addon, self.stt_source, self.supervisor, self.behind_genbu = addon, stt_source, supervisor, behind_genbu
        self.exposed = {"light.kitchen": True, "sensor.old_plug": True, "switch.gone": True}
        self.calls, self.sent = [], []

    def ws(self, msg):
        self.sent.append(msg)
        kind = msg["type"]
        if kind == "assist_pipeline/pipeline/list":
            engine = ha.GENBU_AGENT if self.behind_genbu else self.agent
            return {"preferred_pipeline": "P1", "pipelines": [
                {"id": "P1", "name": "Genbu Assistant", "conversation_engine": engine, "stt_engine": "stt.whisper"},
                {"id": "P2", "name": "Full local assistant", "conversation_engine": self.agent,
                 "stt_engine": "stt.whisper"}]}
        if kind == "config/entity_registry/list":
            return [{"entity_id": AGENT, "platform": self.platform, "config_entry_id": "O1",
                     "config_subentry_id": "S1"},
                    {"entity_id": "stt.whisper", "platform": "wyoming", "config_entry_id": "W1"},
                    {"entity_id": "select.kitchen_show_assistant", "unique_id": "aa-pipeline"}]
        if kind == "homeassistant/expose_new_entities/get":
            return {"expose_new": self.expose_new}
        if kind == "homeassistant/expose_new_entities/set":
            self.expose_new = msg["expose_new"]
            return None
        if kind == "homeassistant/expose_entity/list":
            return {"exposed_entities": {e: {"conversation": True} for e, on in self.exposed.items() if on}}
        if kind == "homeassistant/expose_entity":
            for e in msg["entity_ids"]:
                self.exposed[e] = msg["should_expose"]
            return None
        if kind == "supervisor/api":
            if not self.supervisor:
                raise ha.HomeAssistantError("supervisor/api: Unknown command")
            return {"addons": [{"slug": "core_whisper", "state": self.addon}]}
        raise AssertionError(f"unexpected ws {kind}")

    def request(self, method, path, body=None):
        self.calls.append((method, path, body))
        if path == "/api/states":
            return [{"entity_id": "light.kitchen", "state": "on"}, {"entity_id": "sensor.old_plug", "state": "unknown"},
                    {"entity_id": "select.kitchen_show_assistant", "state": "preferred"}]
        if path == "/api/states/select.kitchen_show_assistant":
            return {"state": "preferred"}
        if path == "/api/config/config_entries/entry":
            return [{"entry_id": "W1", "domain": "wyoming", "source": self.stt_source}]
        if path == "/api/config/config_entries/entry?domain=genbu":
            return [{"entry_id": "G1", "domain": "genbu"}]
        if method == "POST" and path == "/api/config/config_entries/options/flow":
            return {"flow_id": "GF", "data_schema": [
                {"name": "conversation_agent", "description": {"suggested_value": self.agent}}]}
        if method == "DELETE" and path in ("/api/config/config_entries/options/flow/GF",
                                           "/api/config/config_entries/subentries/flow/RF"):
            return None
        if method == "POST" and path == "/api/config/config_entries/subentries/flow":
            assert body == {"handler": ["O1", "conversation"], "source": "reconfigure", "subentry_id": "S1"}, body
            return {"flow_id": "RF", "step_id": "set_options", "data_schema": [
                {"name": k, "description": {"suggested_value": v}} for k, v in self.options.items()]}
        if method == "POST" and path == "/api/config/config_entries/subentries/flow/RF":
            self.options = dict(body)
            return {"type": "abort", "reason": "reconfigure_successful"}
        raise AssertionError(f"unexpected {method} {path}")


def look(house, wanted=None, answers=None, keep=True):
    lines, asked, kept, heads = [], [], [], []

    def choose(label, current, options, names):
        asked.append(label)
        return (answers or {}).get(label)

    def keeper(what, config):
        kept.append((what, config))
        return f"backups/{what}.json"
    ai_check.check(house, wanted, choose=choose if answers is not None else None,
                   keep=keeper if keep else None, progress=lines.append, heading=heads.append)
    return lines, asked, kept, heads


class AiCheckTest(unittest.TestCase):

    def test_every_fix_asked_and_applied_with_backups(self):
        house = ModelHouse()
        lines, asked, kept, heads = look(house, answers={"ai expose new": "yes", "ai gone entities": "yes",
                                                         "ai model options": "yes"})
        self.assertEqual(heads, ["Language model"])
        self.assertEqual(asked, ["ai expose new", "ai gone entities", "ai model options"])
        self.assertFalse(house.expose_new)
        self.assertEqual(house.exposed, {"light.kitchen": True, "sensor.old_plug": False, "switch.gone": False})
        self.assertEqual((house.options["think"], house.options["keep_alive"], house.options["num_ctx"]),
                         (False, -1, 16384))
        self.assertEqual(house.options["prompt"], "Du bist ein Sprachassistent.")  # the rest is sent back as is
        self.assertEqual([k for k, _ in kept], ["assist-exposed", f"ollama-{AGENT}"])
        self.assertEqual(kept[1][1]["options"]["think"], True)  # saved as it was, before the change
        self.assertIn("3 entities are exposed to the assistant", lines)

    def test_nobody_there_only_reports(self):
        house = ModelHouse()
        lines, _, kept, _ = look(house)
        self.assertTrue(house.expose_new)
        self.assertEqual(kept, [])
        self.assertEqual(house.options["think"], True)
        self.assertIn(("DELETE", "/api/config/config_entries/subentries/flow/RF", None), house.calls)
        text = "\n".join(lines)
        self.assertIn("WARN: every new entity", text)
        self.assertIn("thinking off, stays loaded, context 16384", text)
        self.assertIn("'Full local assistant'", text)
        self.assertIn("Whisper add-on runs", text)

    def test_enter_on_gone_entities_keeps_them(self):
        house = ModelHouse()
        look(house, answers={"ai expose new": "yes", "ai model options": "no"})
        self.assertTrue(house.exposed["sensor.old_plug"])
        self.assertEqual(house.options["think"], True)

    def test_switch_yes_fixes_without_asking_but_keeps_gone_entities(self):
        house = ModelHouse()
        _, asked, _, _ = look(house, wanted=True, answers={})
        self.assertEqual(asked, [])
        self.assertFalse(house.expose_new)
        self.assertEqual(house.options["num_ctx"], 16384)
        self.assertTrue(house.exposed["switch.gone"])

    def test_no_ai_check_and_own_agent_touch_nothing(self):
        house = ModelHouse()
        self.assertEqual(look(house, wanted=False, answers={})[3], [])
        self.assertEqual((house.sent, house.calls), ([], []))
        own = ModelHouse(agent="conversation.home_assistant")
        lines, asked, _, heads = look(own, answers={})
        self.assertEqual((lines, asked, heads), ([], [], []))

    def test_a_set_up_ollama_and_house_asks_nothing(self):
        house = ModelHouse(expose_new=False, options={"think": False, "keep_alive": -1, "num_ctx": 16384},
                           addon="stopped")
        house.exposed = {"light.kitchen": True}
        lines, asked, _, _ = look(house, answers={})
        self.assertEqual(asked, [])
        self.assertIn(("DELETE", "/api/config/config_entries/subentries/flow/RF", None), house.calls)
        self.assertEqual(lines[0], "1 entity is exposed to the assistant")

    def test_long_prompt_is_named(self):
        house = ModelHouse(options={"prompt": "x" * 9000})
        lines, _, _, _ = look(house)
        self.assertTrue(any("9000 characters" in line for line in lines))

    def test_other_models_get_no_ollama_form(self):
        house = ModelHouse(platform="openai_conversation")
        look(house, answers={"ai expose new": "yes"})
        self.assertFalse(any("subentries" in p for _, p, _ in house.calls))

    def test_the_model_behind_genbu_assistant_is_found(self):
        house = ModelHouse(behind_genbu=True)
        look(house, wanted=True, answers={})
        self.assertIn(("DELETE", "/api/config/config_entries/options/flow/GF", None), house.calls)
        self.assertEqual(house.options["think"], False)

    def test_whisper_addon_in_use_or_no_supervisor_says_nothing(self):
        for house in (ModelHouse(stt_source="hassio"), ModelHouse(supervisor=False)):
            lines, _, _, _ = look(house)
            self.assertFalse(any("Whisper add-on" in line for line in lines))

    def test_no_backup_place_means_no_change(self):
        house = ModelHouse()
        look(house, wanted=True, keep=False, answers={})
        self.assertEqual(house.options["think"], True)


if __name__ == "__main__":
    unittest.main()
