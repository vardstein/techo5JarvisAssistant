"""GENBU-296: alarms and reminders set from Genbu Assistant, on the Show that was asked. Before this the model
had no way to set one and said it had anyway, and a reminder in 10 seconds became one in 10 minutes."""

from datetime import timedelta

import pytest
from homeassistant.components.llm import async_get_tools
from homeassistant.core import Context, HomeAssistant, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import llm
from homeassistant.util import dt as dt_util

from test_genbu_ha import add_show
from test_genbu_recipe_tool import device_of, setup

TOOL = "genbu__alarm"


def alarm_actions(hass: HomeAssistant, node: str, fail: str | None = None) -> list[tuple[str, dict]]:
    """The alarm actions a Show's firmware brings; returns the calls they get. fail names one that refuses."""
    calls = []

    def handler(action: str, answer: dict | None):
        async def handle(call):
            calls.append((action, dict(call.data)))
            if action == fail:
                raise HomeAssistantError("time gone by")
            return answer
        return handle

    listed = {"ringing": False, "snoozed": None,
              "alarms": [{"id": 1, "time": "07:00", "days": "weekdays", "label": "Aufstehen", "on": True,
                          "next": "x", "reminder": False, "ring_on": ""}],
              "timers": [{"id": 2, "label": "Nudeln", "left_seconds": 300, "total_seconds": 600, "running": True,
                          "local": True}]}
    for action, answer, response in (("alarm_set", None, SupportsResponse.NONE),
                                     ("reminder_set", {"ok": True}, SupportsResponse.ONLY),
                                     ("timer_start", {"ok": True}, SupportsResponse.OPTIONAL),
                                     ("alarms_list", listed, SupportsResponse.ONLY)):
        hass.services.async_register("esphome", f"{node}_{action}", handler(action, answer),
                                     supports_response=response)
    return calls


async def tools(hass: HomeAssistant, device: str | None, language: str = "de") -> dict[str, llm.Tool]:
    context = context_for(device, language)
    return {t.name: t for t in (await async_get_tools(hass, context, llm.LLM_API_ASSIST)).tools}


def context_for(device: str | None, language: str = "de") -> llm.LLMContext:
    return llm.LLMContext(platform="test", context=Context(), language=language, assistant="conversation",
                          device_id=device)


async def call(hass: HomeAssistant, device: str, language: str = "de", **args) -> llm.ToolResult:
    tool = (await tools(hass, device, language))[TOOL]
    return await tool.async_call(hass, llm.ToolInput(tool_name=TOOL, tool_args=args), context_for(device, language))


async def test_only_a_show_with_alarms_gets_the_tool(hass: HomeAssistant):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    hall = device_of(hass, add_show(hass, "hall", "v1.3.0-stable.50"))
    alarm_actions(hass, "bedroom")
    await setup(hass)
    assert TOOL in await tools(hass, bedroom)
    assert TOOL not in await tools(hass, hall)  # its firmware has no alarm_set
    assert TOOL not in await tools(hass, None)  # the app, a phone: which Show would ring?
    assert TOOL not in await tools(hass, "some-voice-pe")


async def test_an_alarm_at_a_time(hass: HomeAssistant):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    calls = alarm_actions(hass, "bedroom")
    await setup(hass)
    result = await call(hass, bedroom, action="set", at="07:30", label="Aufstehen")
    assert calls == [("alarm_set", {"time": "07:30", "days": "once", "label": "Aufstehen"})]
    assert result.data == {"set": "alarm", "at": "07:30", "days": "once", "label": "Aufstehen"}
    calls.clear()
    await call(hass, bedroom, action="set", at="06:45", days="weekdays")
    assert calls == [("alarm_set", {"time": "06:45", "days": "weekdays", "label": ""})]


async def test_a_reminder_gets_a_label_to_say(hass: HomeAssistant):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    calls = alarm_actions(hass, "bedroom")
    await setup(hass)
    await call(hass, bedroom, action="set", kind="reminder", at="18:00", label="Müll rausbringen")
    await call(hass, bedroom, language="en", action="set", kind="reminder", at="18:00")
    assert calls == [("reminder_set", {"time": "18:00", "days": "once", "label": "Müll rausbringen"}),
                     ("reminder_set", {"time": "18:00", "days": "once", "label": "Reminder"})]


async def test_from_now_rings_at_the_next_whole_minute(hass: HomeAssistant):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    calls = alarm_actions(hass, "bedroom")
    await setup(hass)
    result = await call(hass, bedroom, action="set", in_minutes=20)
    (action, data), = calls
    assert action == "alarm_set" and data["days"] == "once"
    soonest = dt_util.now() + timedelta(minutes=20)
    assert data["time"] in {soonest.strftime("%H:%M"), (soonest + timedelta(minutes=1)).strftime("%H:%M")}
    assert result.data["rings_in_minutes"] == 20 and result.data["at"] == data["time"]
    calls.clear()
    result = await call(hass, bedroom, action="set", kind="reminder", in_seconds=90, label="Tee")
    assert calls == [("reminder_set", {"time": "90 seconds", "days": "once", "label": "Tee"})]
    assert result.data["rings_in_minutes"] == 2


async def test_seconds_stay_seconds(hass: HomeAssistant):
    """The ticket: "erinnere mich in 10 Sekunden" was set as 10 minutes."""
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    calls = alarm_actions(hass, "bedroom")
    await setup(hass)
    result = await call(hass, bedroom, action="set", kind="reminder", in_seconds=10, label="Herd")
    assert calls == [("timer_start", {"duration": "10 seconds", "label": "Herd"})]
    assert result.data["set"] == "timer" and result.data["rings_in_seconds"] == 10


async def test_list_says_what_is_set(hass: HomeAssistant):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    alarm_actions(hass, "bedroom")
    await setup(hass)
    result = await call(hass, bedroom, action="list")
    assert result.data == {
        "alarms": [{"time": "07:00", "days": "weekdays", "label": "Aufstehen", "on": True, "reminder": False}],
        "timers": [{"label": "Nudeln", "left_seconds": 300, "running": True}], "ringing": False}


@pytest.mark.parametrize("args", [
    {"at": "07:00", "in_minutes": 5},  # both
    {},  # neither
    {"in_minutes": 0},
    {"in_minutes": 60 * 24},  # a day or more: that is a time of day
    {"in_minutes": 5, "days": "daily"},
])
async def test_what_cant_be_set_says_so(hass: HomeAssistant, args: dict):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    calls = alarm_actions(hass, "bedroom")
    await setup(hass)
    result = await call(hass, bedroom, action="set", **args)
    assert result.error and result.data["set"] == "nothing"
    assert calls == []


async def test_a_show_that_refuses_sets_nothing(hass: HomeAssistant):
    bedroom = device_of(hass, add_show(hass, "bedroom", "v1.4.0-dev.1"))
    calls = alarm_actions(hass, "bedroom", fail="alarm_set")
    await setup(hass)
    result = await call(hass, bedroom, action="set", at="07:00")
    assert len(calls) == 1
    assert result.error and result.data == {"error": "time gone by", "set": "nothing"}
