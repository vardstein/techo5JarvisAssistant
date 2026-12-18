"""GENBU-298: Genbu's agent puts a misheard word right, tries the house's own sentences with it, and only then
hands it to the model."""

from homeassistant.components import conversation
from homeassistant.components.conversation.chat_log import DATA_CHAT_LOGS, AssistantContent
from homeassistant.components.conversation.const import DATA_COMPONENT
from homeassistant.const import MATCH_ALL
from homeassistant.core import Context, HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "genbu"
AGENT = "conversation.genbu_assistant"
MODEL = "conversation.model"
SHOW = "show-device"


class Model(conversation.ConversationEntity):
    """Answers every sentence with "Gehört: <what it got>"."""

    _attr_name = "Model"
    _attr_unique_id = "model"
    _attr_supported_features = conversation.ConversationEntityFeature.CONTROL
    supported_languages = MATCH_ALL

    def __init__(self) -> None:
        self.got: list[str] = []

    async def _async_handle_message(self, user_input, chat_log):
        self.got.append(user_input.text)
        chat_log.async_add_assistant_content_without_tools(
            AssistantContent(agent_id=MODEL, content=f"Gehört: {user_input.text}"))
        return conversation.async_get_result_from_chat_log(user_input, chat_log)


async def setup(hass: HomeAssistant) -> Model:
    model = Model()
    await async_setup_component(hass, "homeassistant", {})
    await async_setup_component(hass, "conversation", {})
    assert await async_setup_component(hass, "automation", {"automation": {
        "triggers": {"trigger": "conversation", "command": ["Licht aus"]},
        "actions": {"set_conversation_response": "Licht ist aus."}}})
    await hass.data[DATA_COMPONENT].async_add_entities([model])
    entry = MockConfigEntry(domain=DOMAIN, data={}, unique_id=DOMAIN, options={"conversation_agent": MODEL})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return model


async def say(hass: HomeAssistant, text: str, device: str | None = SHOW,
              conversation_id: str | None = None) -> conversation.ConversationResult:
    return await conversation.async_converse(hass, text, conversation_id, Context(), language="de",
                                             agent_id=AGENT, device_id=device)


def speech(result: conversation.ConversationResult) -> str:
    return result.response.speech["plain"]["speech"]


def turn(hass: HomeAssistant, result: conversation.ConversationResult) -> list[tuple[str, str | None]]:
    return [(c.role, c.content) for c in hass.data[DATA_CHAT_LOGS][result.conversation_id].content
            if c.role in ("user", "assistant") and c.content]


async def test_a_misheard_timer_goes_to_home_assistant_put_right(hass: HomeAssistant):
    model = await setup(hass)
    result = await say(hass, "Keine 10 Sekunden.")
    # Home Assistant's own timer sentence takes it (this test device can't run timers, so it says that).
    assert model.got == []
    assert turn(hass, result)[:2] == [("user", "Keine 10 Sekunden."), ("user", "Timer 10 Sekunden.")]


async def test_what_no_house_sentence_takes_reaches_the_model_put_right(hass: HomeAssistant):
    model = await setup(hass)
    result = await say(hass, "Dem das Licht auf 20 Prozent.")
    assert model.got == ["Dimme das Licht auf 20 Prozent."]
    assert speech(result) == "Gehört: Dimme das Licht auf 20 Prozent."
    assert turn(hass, result) == [("user", "Dem das Licht auf 20 Prozent."),
                                  ("user", "Dimme das Licht auf 20 Prozent."),
                                  ("assistant", "Gehört: Dimme das Licht auf 20 Prozent.")]


async def test_the_house_sentences_come_first(hass: HomeAssistant):
    model = await setup(hass)
    result = await say(hass, "Liegt aus.")
    assert speech(result) == "Licht ist aus."
    assert model.got == []
    assert turn(hass, result)[-2:] == [("user", "Licht aus."), ("assistant", "Licht ist aus.")]


async def test_typed_words_and_answers_stay_as_they_are(hass: HomeAssistant):
    model = await setup(hass)
    await say(hass, "Keine 10 Sekunden.", device=None)
    assert model.got == ["Keine 10 Sekunden."]
    first = await say(hass, "Wie lange?")
    hass.data[DATA_CHAT_LOGS][first.conversation_id].async_add_assistant_content_without_tools(
        AssistantContent(agent_id=MODEL, content="Wie lange soll der Timer laufen?"))
    await say(hass, "Keine 10 Sekunden.", conversation_id=first.conversation_id)
    assert model.got[-1] == "Keine 10 Sekunden."
    await say(hass, "Keine Ahnung.")
    assert model.got[-1] == "Keine Ahnung."
