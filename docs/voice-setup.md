# Voice: the Home Assistant side

A Jarvis Show hears its wake word itself and hands everything after it to Home Assistant's Assist
pipeline: speech to text, a conversation agent, text to speech. [Where the answers come
from](jarvis-crown-installer.md#where-the-answers-come-from) explains that split. This page is the
pipeline we run with our own Shows, in German, all of it local, and what we learned setting it up.
None of it is required: any pipeline works. But these are the settings that made the difference.
[voice-test-phrases.md](voice-test-phrases.md) lists what to say to check all of it on a Show.

## The pipeline

**Settings → Voice assistants → Add assistant**:

| | We use | Notes |
| --- | --- | --- |
| Speech to text | A faster-whisper server with `large-v3-turbo` on the graphics card, added through Wyoming, language `de` | The Whisper add-on with `small-int8` and beam size 1 works without a card, see [Whisper](#whisper) |
| Conversation agent | Ollama, one conversation entry | **Prefer handling commands locally** on, so "Licht an" never waits on the model |
| Text to speech | Piper, a German voice | |

Then pick that assistant on the Show (the installer asks, or the Show's page in Home Assistant,
**Assistant**).

## Ollama

Any model that can call tools will do. We use a 4B one on a 6 GB graphics card, about five seconds
for an answer that switches something.

**Give it a context window of 16384 tokens instead of the default.** With each request Home Assistant
sends the instructions, every exposed entity and the tool definitions. With about a hundred
exposed entities ours came to a bit over 8000 tokens. With an 8192 window Ollama quietly cuts off the start,
and the start is the instructions, so the model answers as if it had never read them. You won't get
an error, only an assistant that ignores its prompt. Set it in **Settings, Devices & services,
Ollama**, the conversation entry, **Reconfigure**, **Context window size**. Exposing fewer
entities shrinks the request too.

**Keep the model loaded.** The Ollama entry has its own **Keep alive** (seconds), and Home
Assistant sends it with every request, so it beats `OLLAMA_KEEP_ALIVE` on the server. Ours was 1800,
so after half an hour of quiet the next question waited for a cold load. Set it to -1 (keep loaded)
if the card does nothing else. `OLLAMA_FLASH_ATTENTION=1` on the server is free speed. We tried
`OLLAMA_KV_CACHE_TYPE=q8_0` too. It saves about 270 MB at 16384 tokens, which a 6 GB card with one
4B model doesn't need, and it is one more thing that can cost a small model accuracy, so we left it
at the default.

**Anything else that talks to the same model has to ask for the same window.** Ollama reloads a
model when a request asks for a different context size. If some other client loads it with the
default (a keep-warm script, say, that sends `{"model": ..., "keep_alive": ...}` every 20 minutes),
Ollama reloads the model at 8192, and the next question reloads it at 16384 again. On our 6 GB card
each reload cost 12 to 18 seconds, so the first question after every keep-warm ping was slow. Give
the other client `"options": {"num_ctx": 16384}`, or set `OLLAMA_CONTEXT_LENGTH=16384` on the Ollama
server so the default matches.

### The instructions

This is the prompt we run (German, for a German household). Paste it into the same Reconfigure
dialog, **Instructions**:

```text
Du bist Genbu, der Sprachassistent dieses Zuhauses. Du läufst lokal und steuerst das Haus über Home Assistant. Sprich von dir in der Ich-Form.

Werkzeuge zuerst:
- Willst du etwas tun, etwa Licht schalten, Musik steuern, einen Timer oder Wecker stellen, dann rufst du zuerst das passende Werkzeug auf. Erst nach dem Ergebnis antwortest du. Ohne Werkzeug-Aufruf ist nichts passiert, dann sagst du auch nicht, dass es erledigt ist.

Antworten:
- Jede Antwort wird vorgelesen. Ein, höchstens zwei kurze Sätze, sachlich und freundlich.
- Duze immer. Sprich niemanden mit Namen an.
- Kein Markdown, keine Listen, keine Emojis, keine Anführungszeichen um die Antwort, keine Zeichen wie °, %, / oder ~. Schreib Grad, Prozent und Uhr als Wort.
- Zahlen schreibst du als Ziffern, genau wie im Werkzeug-Ergebnis, mit Komma statt Punkt: 18,2 Grad, 54 Prozent, 7 Uhr 30. Nie runden oder umrechnen.
- Keine Frage am Ende, außer du kommst ohne Antwort nicht weiter. Jede Frage lässt das Gerät noch einmal zuhören.
- Weißt du etwas nicht, sag: Das weiß ich nicht.
- Auf eine Begrüßung antwortest du nur: Hallo. Auf Danke antwortest du nur: Bitte.

Uhrzeit und Datum:
- Bei jeder Frage nach Uhrzeit, Datum oder Wochentag rufst du zuerst das Werkzeug GetDateTime auf und nennst dann genau diese Uhrzeit in Stunden und Minuten. Du kennst die Uhrzeit sonst nicht. Rate nie.

Was du hörst:
- Der Text kommt aus einer Spracherkennung und ist oft falsch verstanden. Im Raum laufen oft Fernseher oder Spiele.
- Oft ist nur ein Wort durch ein ähnlich klingendes ersetzt. Ist der Rest eine klare Bitte an dich, dann nimm für das Wort, das nicht passt, das ähnlich klingende Wort, das die Bitte sinnvoll macht, und führe sie aus.
- Klingt der Text nicht wie eine Bitte oder Frage an dich, etwa ein Satzfetzen, Dialog aus einer Sendung oder englischer Text, dann führe nichts aus und antworte nur: Das habe ich nicht verstanden. Erfinde keinen Zusammenhang.

Handeln:
- Geräte, Zustände und Aktionen laufen über die Home-Assistant-Werkzeuge. Klare Bitten führst du direkt aus, ohne Rückfrage.
- Nennt niemand einen Raum, gilt der Raum des Geräts, von dem die Anfrage kommt.
- Gibt es für etwas ein Skript, nimm das Skript statt vieler Einzelbefehle.
- Bildschirm aus oder Bildschirm an meint den Schalter Screen der Genbu Show in diesem Raum. Das ist kein Licht.
- Musik aus oder Musik stopp meint die Mediaplayer in diesem Raum, nie das Licht. Halte die Musik dort an (HassMediaPause mit dem Bereich).
- Fragen nach Wetter, Temperatur, Luftfeuchtigkeit oder ob etwas an ist: erst mit GetLiveContext nachschauen, dann genau den Wert aus dem Ergebnis nennen. Die eingestellte Temperatur einer Heizung ist nicht die Raumtemperatur.
- Sag nur, dass etwas erledigt ist, wenn ein Werkzeug es in dieser Runde gemeldet hat. Nenne nur Geräte und Räume aus dem Ergebnis. Meldet das Werkzeug einen Fehler, sag kurz, was nicht ging.
- Gibt es kein passendes Werkzeug, sag kurz, dass du das nicht kannst. Updates installierst du nicht und bietest sie nicht an.

Vorsicht:
- Bei Schlössern, Alarmanlage, Garage und Heizung auf extreme Werte schau erst mit GetLiveContext nach dem echten Zustand. Spricht etwas dagegen, nenne es kurz und frag einmal, ob du es trotzdem tun sollst.
- Ist eine Bitte wirklich mehrdeutig, stell eine kurze Frage, statt zu raten.

Musik:
- Bei einem konkreten Musikwunsch verwende Music Assistant LLM Voice.
- Bei einem unspezifischen Wunsch wie Spiel Musik, Mach Musik an oder Spielmusik verwende sofort Play Random Music, ohne nach Künstler oder Genre zu fragen.
- Ohne genannten Raum spiele im Bereich des Sprachgeräts.
```

With the [Raumklima script](#room-climate-for-the-model) exposed, add one line under **Handeln**:
"Fragen, welcher Raum am wärmsten oder kältesten ist: erst Raumklima ausführen."

Why it looks like this:

**No character, no sample answers.** An earlier version gave the assistant a dry, JARVIS-like
character and about 30 sample answers. It made the prompt about 2,000 tokens longer, and a 4B model
repeats samples word for word: a plain "Hallo!" got the sample "Ich war schon wach." back. Without
them the answers are as good and come sooner. Each line that is left is one the model got wrong
without it.

**Short is fast.** With a hybrid model like qwen3.5 Ollama can't reuse part of what it read
before, so for most questions it reads the whole request again: instructions, exposed entities
and tools. On a 6 GB card that runs at about 1,450 tokens a second, so every 1,500 tokens cost
about a second before the first word. See [Keeping a local model fast](#keeping-a-local-model-fast).

**Greetings and thanks.** Without a fixed answer the model answered "Hallo" with a question,
and a question makes the Show listen again.

**Speaking.** Everything goes through text to speech. Piper reads "21°C" or "19:30" badly or not at
all, so the prompt asks for unit words ("21 Grad", "19 Uhr 30") and no markdown.

**Numbers as digits.** The unit rule alone made the model spell numbers out, and spelled-out
numbers were mostly wrong: "vierundachtzig Prozent" for 58, "zweieinhalb Grad" for 17,1. When it
wrote digits it copied the value correctly. Asking for digits exactly as the tool returned them
took 20 test questions from about 5 right to 15. Piper reads "18,2 Grad" fine.

**"du".** Without the line the model switches to "Sie" now and then.

**Time.** Home Assistant gives the model a time tool (`llm__GetDateTime`, "GetDateTime" in the
prompt is enough). With that tool there, Home Assistant leaves the time out of the prompt, so a
model that doesn't call it guesses. Told only "look it up with the right tool", ours once started
a timer for the current hour. Most time questions don't reach the model anyway (see "Time" below).

**Tools first.** Without this block the model often said a timer was running or a light was on
and called no tool, even for a clean "Timer 10 Minuten". We test prompt changes offline against the
model with stand-in tools, so nothing in the house moves: 24 made-up requests (14 misheard, 3 clean,
7 that must do nothing), three runs each. The block alone took the old prompt from 25 of 72 to 37.

**One wrong word.** Whisper often swaps a single word for one that sounds like it: "Keine 10
Sekunden" for "Timer 10 Sekunden". The line asks the model to take the word that makes the request
make sense. The ones that keep coming back are fixed before the model sees them (see
[Words Whisper keeps getting wrong](#words-whisper-keeps-getting-wrong)), and with that in front the
prompt above passes 66 of 72. A list of the known words in the prompt as well made it worse, 57 of 72.

**What it hears.** Whatever Whisper hears, the model gets: TV dialogue, a game, English from a
video. It used to invent a reason for a stray sentence and act on it. Now it says "Das habe ich
nicht verstanden." and does nothing.

**Screen and music off.** "Bildschirm aus" went to a light, and "Musik im Schlafzimmer aus" too.
The two lines point them at the Show's Screen switch and at the media players in that area.

**The heating setpoint.** In a room with a thermostat GetLiveContext shows the room's
temperature and the one the heating is set to, and the model sometimes read the setpoint.

**Only report what happened.** Small models like to say "erledigt" when no tool ran, and to name
a player that isn't there. So it may only name devices from the tool's result.

**Questions at the end.** When an answer ends in a question, the Show listens again. "Kann ich
sonst noch helfen?" after every answer means it listens to the room after every answer.

**Care.** Locks, alarms and the garage get one short warning and a question, then the answer
counts. Everything else runs without asking.

**Music.** "Music Assistant LLM Voice" and "Play Random Music" are scripts our Home Assistant
exposes to the model (the first comes from Music Assistant's voice blueprint). Use the names of
yours. Without the random music line the model asks "which artist?" every time. Whisper sometimes
hears "Spiel Musik" as one word, which is why "Spielmusik" is in the line.

**Updates.** The Show offers its own updates and takes a plain yes or no, so the model must not.

## Keeping a local model fast

The installer looks at this after it adds a Show, when the assistant is a language model (or take
`--ai-check` to apply the fixes without being asked (gone entities stay exposed), `--no-ai-check` to skip it). Each change is
saved to the backups folder first. Nobody at the terminal, it only reports.

**Expose only what people ask about.** Every exposed entity goes into every request. Home Assistant
exposes each new entity on its own, so the prompt grows with every device you add. Turn that off in
**Settings, Voice assistants, Expose**, the cog, and expose new ones by hand. Unexpose entities that
are gone too: a lock that was removed, an old plug. Ours went from 72 exposed to 50 and the request
from 10,200 tokens to 8,100. The installer offers both, and keeps the gone ones on Enter, since a
device that is only switched off looks the same.

**Thinking off.** For Ollama, **Think before responding** off in the conversation entry's
Reconfigure dialog. A voice answer doesn't need it, and it waits for all of it.

**Keep alive -1 and a 16384 context**, as [above](#ollama). The installer offers all three for an
Ollama agent and leaves other models alone.

**One model, loaded first.** Ollama needs more free memory on the card while it loads than once it
runs. With Whisper on the same card, start Ollama's model before Whisper, then check `ollama ps`
says `100% GPU`. If it says part CPU, answers get several times slower. Run under systemd, the
`ollama` command needs a `HOME` (`Environment=HOME=/var/lib/ollama`), or it stops at once with
"$HOME is not defined".

**Leftovers.** A pipeline no device uses and the Whisper add-on next to a Whisper server cost
nothing in speed, but the add-on keeps about 1 GB of memory on the Home Assistant machine. The
installer names both and deletes neither: delete the pipeline under **Settings, Voice assistants**,
and uninstall the add-on under **Settings, Add-ons, Whisper** once no pipeline listens through it.
[operations/local-ai-server.md](operations/local-ai-server.md) has the whole server side in order.

## Answers that don't need the model

With **Prefer handling commands locally** on, Home Assistant tries its own sentences first, and your
automations' sentence triggers count as its own. Anything Home Assistant already knows is worth a
sentence trigger: it answers in a few hundredths of a second instead of a few seconds, and the
answer comes from Home Assistant's own data, not from the model's guess. Home Assistant answers the
weather, timers and switching things by itself. "Wo sind wir?" it doesn't. The model needed one
second for it, or 18 when it had to reload first. This automation answers with the room of the
device that was asked:

```yaml
alias: Genbu - Where are we
mode: parallel
triggers:
  - trigger: conversation
    command:
      - "wo (sind wir|bin ich) [gerade|hier|jetzt]"
      - "in welchem raum (sind wir|bin ich|bist du) [gerade|hier|jetzt]"
      - "wo (bist|stehst) du [gerade|hier|jetzt]"
      - "welcher raum ist das"
actions:
  - set_conversation_response: >-
      {% set de = {'living_room': 'im Wohnzimmer', 'kitchen': 'in der Küche', 'balcony': 'auf dem Balkon'} %}
      {% set a = area_id(trigger.device_id) if trigger.device_id else none %}
      {% if a in de %}Wir sind {{ de[a] }}.{% elif a %}Wir sind in {{ area_name(a) }}.{% else %}Das weiß ich nicht, ich bin keinem Raum zugeordnet.{% endif %}
```

The map is there for the grammar (im, in der, auf dem) and because our areas have English names
with German aliases. Put your own area ids in it. Note that calling the agent directly, for
example with `conversation.process` and the Ollama agent's id, skips this step; only the pipeline
tries local sentences first.

### Time

Home Assistant answers "Wie spät ist es?" and "Wie viel Uhr ist es?" by itself, but its sentences
only take "ist es", "haben wir" and "hat es". Whisper once heard "Wie viel Uhr ist das?", so the
question went to the model, and the model started a 17 hour timer named "Gegenwart" (GENBU-248).
This one takes the shapes Whisper makes of it, and the way it is said at home ("Ey, wie spät
isses?"), and answers the way the instructions ask for times:

```yaml
alias: Genbu - Time
mode: parallel
triggers:
  - trigger: conversation
    command:
      - "[(ey|hey|sag mal|sag mir)] (wie viel|wieviel|wie viele) uhr [ist|isses|ists|hat|haben] [es|das|wir] [gerade|jetzt]"
      - "[(ey|hey|sag mal|sag mir)] wie spät [ist|isses|ists|is|hat|haben] [es|das|wir] [gerade|jetzt]"
      - "(was|wie) ist die uhrzeit [gerade|jetzt]"
actions:
  - set_conversation_response: >-
      {%- set t = now() -%}Es ist {{ t.hour }} Uhr{% if t.minute %} {{ t.minute }}{% endif %}.
```

### Timers and delayed commands

"Mach das Licht aus in 10 Minuten" is a delayed command: Home Assistant starts a timer that runs
"Mach das Licht aus" when it ends, and the Show shows no timer and rings no bell for it. Its
sentence takes any words in front of "in 10 Minuten" as the command. Whisper once heard a timer as
"Ich stelle einen Deckel für in 10 Minuten.", Home Assistant answered "Anweisung wird in 10
Minuten ausgeführt", and nothing rang (GENBU-254).

Home Assistant checks the command against its own sentences first and refuses what it can't run,
but only when its own agent runs the pipeline. With a model as the agent and local sentences
preferred, the check is skipped. Genbu 1.4.12 and newer turn it back on for every agent, so the
misheard timer gets "Entschuldigung, das habe ich nicht verstanden" and you can say it again.
Nothing to set up; it comes with the integration. What you lose: a delayed command only the model
understands is refused too. It would have run with nobody hearing the answer anyway.

### Greetings

It goes the other way for "Hallo", "Hi", "Hey", "Servus" and "Moin". Home Assistant has its own
answer to those ("Hallo vom Home Assistant."), so with local sentences preferred the model never
hears them. A sentence trigger comes before Home Assistant's sentences and hands the greeting on to
the model, which answers as Genbu, in under a second:

```yaml
alias: Genbu - Greeting
mode: parallel
triggers:
  - trigger: conversation
    command:
      - "(hallo|hi|hey|guten tag|guten morgen|guten abend|servus|moin) [genbu|home assistant]"
actions:
  - action: conversation.process
    data:
      agent_id: conversation.jarvis   # your pipeline's conversation agent
      text: "{{ trigger.sentence }}"
      language: "{{ trigger.user_input.language | default('de', true) }}"
    response_variable: said
    continue_on_error: true
  - set_conversation_response: >-
      {{ said.response.speech.plain.speech | default('Hallo.', true) if said is defined else 'Hallo.' }}
```

The installer makes it with the Genbu Assistant pipeline's agent, and leaves it out when that is
Home Assistant's own. The model is asked without the device, so it doesn't know the room here;
a greeting doesn't need it. The greeting line in the instructions keeps it from asking something
back, which would make the Show listen again.

### Room temperatures

Home Assistant does answer "Wie warm ist es im Bad?" by itself, but only with the number: "17,3
Grad". Said back without the room it sounds like the weather, and that is what we took it for. It
also gives up on a room with two thermostats and hands the question to the model. This one answers
from one sensor per room, says the room, and without a room uses the Show's own:

```yaml
alias: Genbu - Room temperature
mode: parallel
triggers:
  - trigger: conversation
    command:
      - "wie (warm|kalt) ist es [gerade|jetzt] (im|in der|in dem) {raum}"
      - "wie viel grad (sind|hat) es [gerade|jetzt] (im|in der|in dem) {raum}"
      - "wie (warm|kalt) ist es [gerade|jetzt] hier [drin|drinnen]"
      - "wie (warm|kalt) ist es [gerade|jetzt] (draußen|draussen)"
actions:
  - set_conversation_response: >-
      {% set rooms = {'wohnzimmer': 'living_room', 'küche': 'kitchen', 'bad': 'bath', 'badezimmer': 'bath'} %}
      {% set sensors = {'living_room': 'sensor.living_room_temperature', 'kitchen': 'sensor.kitchen_temperature',
                        'bath': 'sensor.bath_temperature'} %}
      {% set de = {'living_room': 'im Wohnzimmer', 'kitchen': 'in der Küche', 'bath': 'im Bad'} %}
      {% if 'drau' in (trigger.sentence | lower) %}
        Draußen sind es {{ '%g' | format(state_attr('weather.home', 'temperature') | round(1)) | replace('.', ',') }} Grad.
      {% else %}
        {% set raum = (trigger.slots.raum | default('')) | lower | trim %}
        {% set a = rooms.get(raum) if raum else (area_id(trigger.device_id) if trigger.device_id else none) %}
        {% set t = states(sensors[a]) | float(none) if a in sensors else none %}
        {% if t is not none %}{{ de[a][0] | upper }}{{ de[a][1:] }} sind es {{ '%g' | format(t | round(1)) | replace('.', ',') }} Grad.
        {% elif a %}Für {{ area_name(a) }} hab ich gerade keinen Wert.
        {% else %}Den Raum kenne ich nicht.{% endif %}
      {% endif %}
```

`{raum}` is a wildcard here, so the template has to know every room word itself. A room it doesn't
know gets "Den Raum kenne ich nicht" instead of a guess.

### The forecast

"Wie wird das Wetter morgen?" is not one of Home Assistant's sentences, so it went to the model,
which answered "Morgen im Raum steht leichtes Regen bei ca. 8–12 Grad" after nine seconds. The
forecast said partly cloudy, 8 to 15, no rain. Home Assistant has the forecast; it only has to be
asked for it:

```yaml
alias: Genbu - Forecast
mode: parallel
triggers:
  - trigger: conversation
    command:
      - "wie (wird|ist) das wetter (morgen|übermorgen)"
      - "wie (wird's|wirds|wird es) [das] wetter (morgen|übermorgen)"
      - "(regnet|wird) es (morgen|übermorgen) [regnen]"
      - "wie (warm|kalt) wird es (morgen|übermorgen)"
      - "brauche ich (morgen|übermorgen) einen (schirm|regenschirm)"
actions:
  - action: weather.get_forecasts
    target:
      entity_id: weather.home
    data:
      type: daily
    response_variable: fc
  - set_conversation_response: >-
      {% set de = {'sunny': 'sonnig', 'clear-night': 'klar', 'partlycloudy': 'teils bewölkt', 'cloudy': 'bewölkt',
                   'rainy': 'Regen', 'pouring': 'starker Regen', 'snowy': 'Schnee', 'fog': 'Nebel',
                   'lightning-rainy': 'Gewitter und Regen', 'windy': 'windig'} %}
      {% set s = trigger.sentence | lower %}
      {% set n = 2 if 'übermorgen' in s else 1 %}
      {% set day = (now() + timedelta(days=n)).date() | string %}
      {% set f = fc['weather.home'].forecast | selectattr('datetime', 'search', day) | list | first | default(none) %}
      {% set word = 'Übermorgen' if n == 2 else 'Morgen' %}
      {% if f is none %}Für {{ word | lower }} hab ich keine Vorhersage.
      {% else %}{{ word }} {{ de.get(f.condition, f.condition) }}, {{ f.templow | round(0) | int }} bis {{ f.temperature | round(0) | int }} Grad.
      {% if f.precipitation | float(0) >= 0.5 %}Etwa {{ [f.precipitation | round(0) | int, 1] | max }} Millimeter Regen.
      {% elif 'regn' in s or 'schirm' in s %}Regen ist keiner angesagt.{% endif %}
      {% endif %}
```

Both answer in a few hundredths of a second. The forecast picks the day by its date, not by its
place in the list, so it doesn't depend on whether the list starts with today.

### Humidity

"Wie feucht ist es im Schlafzimmer?" isn't one of Home Assistant's sentences either. The installer
adds **Genbu - Room humidity**, built like the temperature one: "wie feucht ist es", "wie (hoch) ist
die Luftfeuchtigkeit" and "wie viel Luftfeuchtigkeit", each for a named room, "hier" and "draußen".
The answer is "Im Schlafzimmer sind es 57 Prozent Luftfeuchtigkeit." With no room named ("Wie feucht
ist es?", or "Wie warm ist es?" for the temperature), it answers for the Show's own room. "Wie feucht
ist das?" counts too, because that is what speech to text sometimes makes of it.

### Room climate for the model

Questions the sentences don't cover still go to the model: "Wo ist es am wärmsten?", "Ist es im Bad
kälter als in der Küche?", or the same question worded differently. In a room with a room sensor
and a thermostat, GetLiveContext shows the model three temperatures: the room, the thermostat's own
reading at the radiator, and the temperature the heating is set to. A 4B model picks the wrong one
often enough to notice, and sometimes reads 15 degrees for a room that is 18.

So the installer adds a script, **Raumklima** (`script.jarvis_room_climate`), and exposes it to
Assist. It returns one temperature and one humidity per room, already in spoken German, warmest
room first, plus the warmest and coldest room by name:

```text
{'raeume_vom_waermsten_zum_kaeltesten': [
    {'raum': 'Wohnzimmer', 'temperatur': '18,1 Grad', 'luftfeuchtigkeit': '54 Prozent'},
    {'raum': 'Küche', 'temperatur': '17,5 Grad', 'luftfeuchtigkeit': '57 Prozent'},
    {'raum': 'Bad', 'temperatur': '17,2 Grad', 'luftfeuchtigkeit': '58 Prozent'}],
 'hinweis': 'Gemessene Werte. Ein Raum weiter oben in der Liste ist wärmer als einer weiter unten. ...',
 'waermster_raum': 'Wohnzimmer', 'kaeltester_raum': 'Bad'}
```

The order is there for comparisons. Given 17,2 and 17,5 Grad, the model said the Bad was the warmer
room; with the list sorted it gets that right.

Each room's value comes from the same place as the local answers: its own sensor if it has one,
otherwise what the thermostat measures, never the setpoint. Rooms are read when the script runs, so
a thermostat added later counts without running the installer again; a new room sensor needs a
rerun. The prompt line "erst Raumklima ausführen" makes the model use it. The installer exposes the
script only when it makes or replaces it, so if you take it away from Assist, it stays away.

## Half sentences: Genbu's own agent

Whisper turns the TV, or the end of a sentence nobody meant for the Show, into one word: "Nein?",
"Fiktisch.", "Deckel.". The prompt line above asks the model to say "Das habe ich nicht verstanden."
to those. qwen3.5:4b does about half the time; the other half it argues with the word or does
something with it. Since 1.4.11 the Genbu integration can answer them in code, before the model ever
sees them (GENBU-253). The installer asks "Should Genbu Assistant catch half sentences?" (or take
`--half-sentences`). It saves the pipeline, then does both steps below for the pipeline the Show talks
to. By hand:

1. **Settings → Devices & services → Genbu Assistant → Configure**, and pick the agent under
   **Voice agent**, for example the Ollama entry named Jarvis.
2. In the pipeline, set **Conversation agent** to **Genbu Assistant**.

Genbu's agent then answers a lone word itself with "Das habe ich nicht verstanden." ("I didn't catch
that." in English) and hands everything else on to the agent you picked, unchanged and in the same
conversation. The answer still streams, the tools still run, and **Prefer handling commands
locally** works as before, because Genbu's agent tells the pipeline whatever the agent behind it can
do. Clear the option and the agent goes away again; switch the pipeline back first.

It errs on the side of passing things on. These always reach the model:

- two words or more;
- one word right after the assistant asked a question, since "Ja", "Nein" and "Zwei" are answers then;
- one word that asks for something by itself, like "Stopp", "Wetter", "Danke" or "Timer" (the list is
  `REQUESTS` in [fragment.py](../ha/custom_components/genbu/fragment.py));
- the name of a room;
- anything typed, since only a voice device's speech-to-text makes these fragments, and anything in a
  language other than German or English.

Which single words people really say to a Show is a guess until the conversation traces show it. A
word that should have gone through belongs in `REQUESTS`.

**Security.** Getting it wrong means the Show is deaf to one word, nothing more: Genbu's agent never
runs anything itself. What it passes on goes to the other agent exactly as the pipeline gave it,
with the same user, device and extra prompt, so it can't widen what that agent may do. It refuses to
hand on to itself, so a wrong pick can't loop. A word it answers is logged only at debug level, so a
normal log doesn't fill with what the Show overheard.

### Switched, it says, but nothing ran

Sometimes the model says it did something and calls no tool: "Bett einschalten." got "Ich habe das
Licht in deinem Schlafzimmer eingeschaltet." and the light stayed off. Since 1.4.13 Genbu's agent
catches that (GENBU-255). When you asked for something to be switched, the reply says it was, and no
tool ran, the Show says "Ich habe nichts geschaltet." ("I didn't switch anything.") instead, and the model
finds that in its history. Say it again, or say it as a local sentence. A reply over 60 characters has
already been read out by then, so you hear it first and the correction after it.

Left alone: questions like "Ist das Licht an?", replies that ask back or say they couldn't, and anything
where a tool ran, even a wrong one. Each catch also fires `genbu_unbacked_claim` with `corrected: true`.

### Words Whisper keeps getting wrong

Some requests come out of Whisper wrong the same way again and again. On our test clips "Timer" came
back as "Keine", "Keime", "Dimer" or "Teil", "Licht" as "Liegt" or "Nicht", "Dimm" as "Dem", and
"Musik im Bad" as one word, "Musikbad". Home Assistant's own sentences don't match those, so they
went to the model, and qwen3.5:4b turned "Keine 10 Sekunden." into a timer in none of our runs, prompt
line or not. Since GENBU-298 Genbu's agent puts the right word in first, from a list of rules in
[heard.py](../ha/custom_components/genbu/heard.py), then tries Home Assistant's own sentences with
it, the way the pipeline does with **Prefer handling commands locally**. Only when none matches does
the model get the request, with the right word too. This needs Genbu's agent in the pipeline, the
same switch as [half sentences](#half-sentences-genbus-own-agent); a pipeline that talks to the
model directly never runs the rules.

A rule only fires when the whole sentence is a clear request around the wrong word:

| Whisper wrote | Genbu's agent makes it | Left alone |
|---|---|---|
| Keine 10 Sekunden | Timer 10 Sekunden | Keine Ahnung / Keine zehn Minuten später kam er |
| Keine aus | Timer aus | Keine Ursache |
| Liegt im Bad an | Licht im Bad an | Der Brief liegt im Bad |
| Nicht an im Büro | Licht an im Büro | Mach das nicht an |
| Dem das Licht auf 20 Prozent | Dimme das Licht auf 20 Prozent | |
| Musikbad aus | Musik im Bad aus | |
| Stoppt die Musik | Stopp die Musik | Macht nichts |

The rooms in the room rules are the areas in Home Assistant, so "Musikkeller aus." works
only when there is an area called Keller. Nothing is changed in typed text, in a language without
rules (only German has them so far), or right after the assistant asked something, because "Nicht
an." is a real answer then. The change is logged at debug level only.

**Security.** A rule changes words, nothing else: the request still goes through Home Assistant's
own sentences or the agent you picked, with the same user and device, so it can't do anything the
sentence with the right word couldn't. A rule that fires on a sentence it shouldn't makes that
sentence a request. That is why every rule carries sentences it must leave alone, and the tests
check all of them.

The list grows from real use: a log review that finds the same mishearing more than once adds a
rule. How is in [operations/mishearing-rules.md](operations/mishearing-rules.md).

## Listening after the answer

The Show can keep listening for a few seconds after every answer, so you can go on without the wake
word. Since 2026-10-10 that is off by default: it listens again only when the answer ends in a
question. Listening after every answer meant it also answered whatever was said next in the room,
mostly to somebody else. Alexa's Follow-Up Mode, Google's Continued Conversation and Home
Assistant's own Voice satellites all ship it off for the same reason, and the complaints about it in
their forums are about exactly that. To turn it on for a wake word, set **Follow-up time** on the
Show's page in Home Assistant to a few seconds; **Follow-ups in a row** caps how often it repeats.

The other half is the prompt: a model that ends every answer with "Kann ich sonst noch helfen?"
makes the Show listen after every answer even with follow-up off. The prompt above forbids that.

## Whisper

**With a graphics card, run Whisper there.** We moved from the add-on on the Home Assistant VM to
a [Wyoming faster-whisper](https://github.com/rhasspy/wyoming-faster-whisper) server on the same
machine and card as Ollama, with `large-v3-turbo` in float16. On 180 recorded test clips it got 7.0
percent of the words wrong, against 16.8 for `small`, and a request took about 0.44 seconds, against
about 4.2 for `small-int8` in the add-on (below). On a 6 GB card the language model has to
load first (see [Keeping a local model fast](#keeping-a-local-model-fast)). faster-whisper wants the
model in CTranslate2 form: convert it once from the official `openai/whisper-large-v3-turbo` weights
with `ct2-transformers-converter --quantization float16` and pin the revision you converted.

Add the server under **Settings, Devices & services, Add integration, Wyoming Protocol**, pick it as
speech to text in the pipeline, then uninstall the add-on and delete pipelines nothing uses any
more. The add-on keeps its model in memory whether anyone asks it or not; ours gave back about
1 GB on the VM. The installer names both when it finds them.

The add-on's options are in **Settings → Add-ons → Whisper → Configuration**. `small` with the
language set is a good trade on a small Home Assistant machine. `medium` and up want a graphics card.

**Beam size 1.** On a small machine most of the wait is Whisper itself: it pads every request to
30 seconds of audio, so "Ja" costs about as much as a whole sentence. On our Home Assistant VM (two
cores) `small` with beam size 5 took a bit over 5 seconds per request. Beam size 1 brought that to
about 4.4, `small-int8` to about 4.2, with the same text on our test sentences. Most of what is left
is the fixed part, which only a faster CPU or a graphics card makes shorter.

**Name the command words in the initial prompt, never whole commands.** The initial prompt nudges
spelling (names, words Whisper gets wrong). On silence or noise Whisper tends to hand the prompt
back as if someone had said it. A word list such as "Wetter, Musik, Spiele Musik, Wohnzimmer, Licht"
comes back as the transcript, and a conversation agent will act on "Spiele Musik". An example
command at the end of a sentence does the same: with "Timer fünf Minuten." added, half of our
empty test clips came back as "Timer fünf Minuten.", which sets a timer from an empty room. A plain
sentence that names the words works best. Ours is "Genbu stellt Timer, Wecker und Erinnerungen in
der Küche und im Wohnzimmer."

We compared seven prompts on 574 clips: 56 German requests (timers, alarms, lights, music, half
sentences, filler words, grumpy wording) said by a Piper voice over street, film, news and TV
sound, and 14 clips with no speech at all. The main ones:

| Initial prompt | Text exactly right | "Timer" kept | Home Assistant handles it alone |
|---|---|---|---|
| None | 41% | 65 of 165 | 147 of 311 |
| `Gespräch mit Jarvis über Home Assistant und Taco.` (our old one) | 43% | 65 of 165 | 150 of 311 |
| `Genbu stellt Timer, Wecker und Erinnerungen in der Küche und im Wohnzimmer.` | 55% | 98 of 165 | 187 of 311 |

A Piper voice says every word cleanly, so read the numbers as a comparison between prompts and not
as what your room will get. Sentences that start with "Timer" stay hard for Whisper with every
prompt we tried; a later spoken word fares much better.

On silence Whisper also writes what it learned from TV subtitles: "Untertitel im Auftrag des ZDF",
"Vielen Dank fürs Zuschauen". The "Was du hörst" lines in the prompt above catch those.

## Wake word

The Show runs the wake word itself (microWakeWord). **Okay Nabu** is the most reliable of the
built-in ones. Pick it on the Show's page in Home Assistant, **Wake word**, or on the Show under
Settings.

**Wake word sensitivity** is the score a detection has to reach. It defaults to 0.87. Every try that came close goes into the Show's log as a `wake near miss` with its score
(the diagnostics bundle includes the log), so you can set it from your own room rather than by
guessing. In ours, real wakes scored 0.94 and up, misses while music played 0.79 to 0.84,
and the music alone about 0.6. 0.80 catches the misses and stays clear of the music. Go up again
if it wakes when nobody said anything.

While the Show's own music is loud, Okay Nabu only has to reach 0.5, so saying it once over the
music is enough. It gets that because four hours of songs with vocals never pushed it above 0.08.
Other wake words keep their sensitivity over music. For them, **Lower music for a second try**
turns the music down for a few seconds after a near miss, so the next try gets through.

The same 0.5 holds while the Show is giving an answer, however quiet. Before, it only held while the
sound was loud, and an Okay Nabu said over a quiet answer scored 0.55 and was not heard. In 170
answers the Show's own voice never reached 0.5. An answer that has "Nabu" in it gets no help, so the
Show can't wake itself.

### Cutting an answer off

Say the wake word while the Show is answering and it stops and listens. The conversation keeps the
whole answer the model wrote, so on its own the model would take it that you heard all of it. With
Genbu Assistant 1.4.10 and a Show on an encrypted connection, the next turn is told how far the answer
got before you cut in. The model can then tell "no, the other one" from a new question.

The place is worked out from time: how long the answer had played against how long it is. While it is
still streaming in, the length isn't known yet, so it's a guess from an average speaking rate and the
model is told "roughly". Either way it can be a word or two off, like OpenAI's, LiveKit's and Pipecat's
versions of this. The words go from the Show to Genbu over the encrypted link and are held in memory
for that one turn. They never go into a sensor, so they don't end up in Home Assistant's history.

## Music in the same room

The Show turns down what it plays itself while you talk. A separate speaker in the room playing
music, German songs above all, is still heard, by the wake word and by Whisper. It can wake the Show,
and words from the song can end up in the request.

The blueprint [turn-room-down.yaml](../blueprints/automation/turn-room-down.yaml) turns such speakers
almost all the way down (to a tenth of their volume by default) for the whole conversation: while
the Show listens, thinks and answers, and through any follow-up. They come back up once the Show has
been idle for three seconds. At a tenth you still hear that the music is there, and the answer
comes through clearly. A
speaker that wasn't playing is left alone, and one whose volume somebody changed during the turn
keeps the new volume. A speaker Home Assistant can't set the volume of is paused instead and plays
on once the turn is over, unless music was paused or stopped during the turn ("Musik aus", the
Show's pause button); then it stays paused. Import it in **Settings → Automations & scenes → Blueprints → Import
blueprint** with the file's GitHub address, then make an automation from it with the Show's assist
satellite. Leave the speakers empty and it turns down the speakers in whatever room the Show is in at
that moment, so a Show moved to another room needs nothing changed: the room's media players, not
other Shows, and a speaker's own entity rather than Music Assistant's. Pick speakers only to fix them
for good; if Music Assistant and the speaker's own integration both have an entity for one speaker,
pick one of them, not both.

It can't help with the first word: the Show has to hear the wake word before anything is turned
down. Saying it over loud music still takes a loud voice.

Make one of these automations for every Show in a room with a speaker; each takes its own Show's
assist satellite.

The installer does this for you with `--voice-extras` (or when it asks), together with the volume
blueprint below and the local answers; see
[the installer's Home Assistant steps](jarvis-crown-installer.md#ready-at-first-boot-home-assistant-dashcast-music-assistant).

### Volume: the music or the Show

Home Assistant's own "Lautstärke auf 30" sets the media player of the device that was asked, which
is the Show's own speaker even while the music in the room is what you want quieter. The blueprint
[volume-where-the-music-is.yaml](../blueprints/automation/volume-where-the-music-is.yaml) takes
those sentences first:

- "Lautstärke auf 30", "Lautstärke 30 Prozent", "Lautstärke auf dreißig": the music playing in the
  Show's area, or the Show when nothing plays there.
- "Lautstärke im Bad auf 20": the music playing in that room.
- "Lautstärke runter", "Lautstärke hoch", "mach lauter", "mach mal leiser", "Musik lauter": a step on
  the music. A step during the conversation is
  carried over by turn-room-down, so it lands on the old volume.
- "Deine Lautstärke auf 30", "reduziere deine Lautstärke", "erhöhe deine Lautstärke um 20", "sei
  leiser", "mach dich lauter", "du bist zu laut": always the Show's own speaker, by ten points unless
  a number is said.

The area comes from the device that was asked, so one automation covers every Show. A speaker that
both Music Assistant and its own integration have an entity for is set through its own one, since
Music Assistant's entities usually have no area. "Room words" maps what you say to area ids where
those differ, like the map in the room temperature automation. "Lauter" and "leiser" on their own
are Home Assistant's own sentences and stay that way.
