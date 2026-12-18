"""A look at the house's language model setup after the Show is in Home Assistant (GENBU-295).

What slowed a local model down on a real house, and what had to be removed by hand, checked for any house
whose assistant is a language model (docs/voice-setup.md, "Keeping a local model fast"):

- every new entity handed to the model on its own (expose_new), and exposed entities that are gone
- for Ollama: thinking on, the model unloaded between questions, a context too small for the prompt
- a very long prompt, which the model reads again in full for most questions
- pipelines no device uses, and Home Assistant's Whisper add-on still running next to a Whisper server

Fixes are offered one by one and each changed thing is saved first. Nobody at the terminal, it only
reports. It never deletes a pipeline or an add-on: it names them, and the docs say how."""

from __future__ import annotations

from typing import Any, Callable

from .home_assistant import (GENBU_AGENT, Chooser, HomeAssistant, HomeAssistantError, _pipeline_selects)
from .voice_kit import assistant_agent

ASSISTANT = "conversation"   # how Home Assistant names Assist in its exposure settings
GONE = ("unavailable", "unknown")
# Ollama's options as they worked on a 6 GB card with a German prompt of about 8,000 tokens.
OLLAMA_WANTED = {"think": False, "keep_alive": -1}
OLLAMA_MIN_CONTEXT = 16384
LONG_PROMPT = 4000  # characters; the lean prompt in docs/voice-setup.md has about 3,100
WHISPER_ADDON = "core_whisper"
DOCS = "docs/voice-setup.md, \"Keeping a local model fast\""


def _agent_entity(ha: HomeAssistant, agent: str, registry: list[dict]) -> dict | None:
    """The registry entry of the model behind the pipeline. Behind Genbu Assistant it is the agent Genbu
    hands everything on to, which only its options form tells; the form is closed again unsaved."""
    if agent == GENBU_AGENT:
        entries = ha.request("GET", "/api/config/config_entries/entry?domain=genbu") or []
        entry_id = next((str(e.get("entry_id") or "") for e in entries if isinstance(e, dict)), "")
        if not entry_id:
            return None
        form = ha.request("POST", "/api/config/config_entries/options/flow", {"handler": entry_id}) or {}
        flow_id = form.get("flow_id") if isinstance(form, dict) else None
        if flow_id:
            ha.request("DELETE", f"/api/config/config_entries/options/flow/{flow_id}")
        agent = next((str((f.get("description") or {}).get("suggested_value") or "")
                      for f in form.get("data_schema") or [] if isinstance(f, dict)
                      and f.get("name") == "conversation_agent"), "")
    return next((e for e in registry if isinstance(e, dict) and e.get("entity_id") == agent), None)


def _ask(choose: Chooser | None, wanted: bool | None, label: str, yes: str, no: str) -> bool:
    """--ai-check answers for every fix; else the person is asked; nobody there means no change."""
    if wanted is not None:
        return wanted
    if choose is None:
        return False
    return choose(label, "", ["yes", "no"], {"yes": yes, "no": no}) == "yes"


def _exposure(ha: HomeAssistant, wanted: bool | None, choose: Chooser | None,
              keep: Callable[[str, Any], str] | None, progress: Callable[[str], None]) -> None:
    if (ha.ws({"type": "homeassistant/expose_new_entities/get", "assistant": ASSISTANT}) or {}).get("expose_new"):
        if _ask(choose, wanted, "ai expose new", "yes, I expose new ones myself", "no, keep handing them over"):
            ha.ws({"type": "homeassistant/expose_new_entities/set", "assistant": ASSISTANT, "expose_new": False})
            progress("new entities are no longer handed to the assistant on their own")
        else:
            progress(f"WARN: every new entity is handed to the assistant and makes its prompt longer ({DOCS})")
    listed = (ha.ws({"type": "homeassistant/expose_entity/list"}) or {}).get("exposed_entities") or {}
    exposed = sorted(e for e, to in listed.items() if isinstance(to, dict) and to.get(ASSISTANT))
    states = {str(s.get("entity_id")): str(s.get("state")) for s in ha.request("GET", "/api/states") or []
              if isinstance(s, dict)}
    gone = [e for e in exposed if states.get(e, "unavailable") in GONE]
    progress(f"{len(exposed)} {'entity is' if len(exposed) == 1 else 'entities are'} exposed to the assistant")
    if not gone:
        return
    shown = ", ".join(gone[:5]) + (f" and {len(gone) - 5} more" if len(gone) > 5 else "")
    progress(f"{len(gone)} of them are unavailable or unknown: {shown}")
    # Enter means no here: a Show that is only switched off looks the same.
    if wanted is None and choose is not None and keep is not None and choose(
            "ai gone entities", "", ["yes", "no"],
            {"yes": "yes, stop exposing them", "no": "no, they come back"}) == "yes":
        saved = keep("assist-exposed", {"assistant": ASSISTANT, "exposed": exposed})
        ha.ws({"type": "homeassistant/expose_entity", "assistants": [ASSISTANT], "entity_ids": gone,
               "should_expose": False})
        progress(f"stopped exposing {len(gone)} entities; the list before is in {saved}")


def _ollama(ha: HomeAssistant, entity: dict, wanted: bool | None, choose: Chooser | None,
            keep: Callable[[str, Any], str] | None, progress: Callable[[str], None]) -> None:
    entry_id, sub = entity.get("config_entry_id"), entity.get("config_subentry_id")
    if not entry_id or not sub:
        return
    form = ha.request("POST", "/api/config/config_entries/subentries/flow",
                      {"handler": [entry_id, ASSISTANT], "source": "reconfigure", "subentry_id": sub}) or {}
    flow_id = form.get("flow_id") if isinstance(form, dict) else None
    if not flow_id:
        return
    now: dict[str, Any] = {}
    for field in form.get("data_schema") or []:  # what is set today comes back as the suggested value
        if isinstance(field, dict) and field.get("name"):
            was = (field.get("description") or {}).get("suggested_value", field.get("default"))
            if was is not None:
                now[field["name"]] = was
    change = {k: v for k, v in OLLAMA_WANTED.items() if k in now and now[k] != v}
    if "num_ctx" in now and int(now["num_ctx"] or 0) < OLLAMA_MIN_CONTEXT:
        change["num_ctx"] = OLLAMA_MIN_CONTEXT
    prompt = str(now.get("prompt") or "")
    if len(prompt) > LONG_PROMPT:
        progress(f"the model's prompt has {len(prompt)} characters; it reads all of it again for most "
                 f"questions, so a shorter one answers faster ({DOCS})")
    said = {"think": "thinking off", "keep_alive": "stays loaded", "num_ctx": f"context {OLLAMA_MIN_CONTEXT}"}
    what = ", ".join(said[k] for k in change)
    if change and keep is not None and _ask(choose, wanted, "ai model options", f"yes: {what}", "no, leave them"):
        saved = keep(f"ollama-{entity['entity_id']}", {"options": now})
        done = ha.request("POST", f"/api/config/config_entries/subentries/flow/{flow_id}", {**now, **change}) or {}
        if done.get("type") == "abort" and done.get("reason") == "reconfigure_successful":
            progress(f"{entity['entity_id']}: {what}; the options before are in {saved}")
            return
        progress(f"WARN: Ollama did not take {what} ({done.get('errors') or done.get('reason')})")
        return
    ha.request("DELETE", f"/api/config/config_entries/subentries/flow/{flow_id}")
    if change:
        progress(f"WARN: {entity['entity_id']} would answer faster with {what} ({DOCS})")


def _leftovers(ha: HomeAssistant, listed: dict, progress: Callable[[str], None]) -> None:
    pipelines = [p for p in listed.get("pipelines") or [] if isinstance(p, dict)]
    picked = set(_pipeline_selects(ha).values())
    used = {p.get("name") for p in pipelines if p.get("name") in picked or p.get("id") == listed.get(
        "preferred_pipeline")}
    for p in pipelines:
        if p.get("name") not in used:
            progress(f"no device uses the pipeline {p.get('name')!r}; if nothing else does, delete it under "
                     "Settings, Voice assistants")
    try:
        addons = (ha.ws({"type": "supervisor/api", "endpoint": "/addons", "method": "get"}) or {}).get("addons")
    except HomeAssistantError:  # no Supervisor, so no add-ons
        return
    if not any(isinstance(a, dict) and a.get("slug") == WHISPER_ADDON and a.get("state") == "started"
               for a in addons or []):
        return
    entries = {str(e.get("entry_id")): e for e in ha.request("GET", "/api/config/config_entries/entry") or []
               if isinstance(e, dict)}
    registry = {str(e.get("entity_id")): e for e in ha.ws({"type": "config/entity_registry/list"}) or []
                if isinstance(e, dict)}
    from_addon = any(entries.get(str((registry.get(str(p.get("stt_engine"))) or {}).get("config_entry_id")),
                                 {}).get("source") == "hassio" for p in pipelines)
    if not from_addon:
        progress("Home Assistant's Whisper add-on runs, but no pipeline listens through it; stopped or "
                 "uninstalled it gives its memory back (Settings, Add-ons, Whisper)")


def check(ha: HomeAssistant, wanted: bool | None, *, choose: Chooser | None = None,
          keep: Callable[[str, Any], str] | None = None, progress: Callable[[str], None] = print,
          heading: Callable[[str], None] | None = None) -> None:
    """The look itself: wanted False skips it, True applies every fix without asking, None asks for each.
    A house on Home Assistant's own agent has nothing to look at, and gets no heading either."""
    if wanted is False:
        return
    listed = ha.ws({"type": "assist_pipeline/pipeline/list"}) or {}
    agent = assistant_agent(listed)
    if agent is None:
        return
    if heading:
        heading("Language model")
    registry = ha.ws({"type": "config/entity_registry/list"}) or []
    entity = _agent_entity(ha, agent, registry)
    _exposure(ha, wanted, choose, keep, progress)
    if entity is not None and entity.get("platform") == "ollama":
        _ollama(ha, entity, wanted, choose, keep, progress)
    _leftovers(ha, listed, progress)
