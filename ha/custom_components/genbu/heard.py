"""Words a Show's speech-to-text gets wrong in a way that keeps coming back (GENBU-298): "Timer" written as
Keine, Keime, Dimer or Teil, "Licht" as Liegt or Nicht, "Dimm" as Dem, "Musik im Bad" glued into Musikbad.
The model behind Genbu's agent maps these back only now and then, so Genbu's agent (conversation.py) puts the
right word in first and then tries Home Assistant's own sentences with it, the way the pipeline does, before
the model gets the words.

Every rule matches the whole sentence, so the misheard word is only changed where the rest of the sentence is
a clear request: "Keine 10 Sekunden." becomes a timer, "Keine zehn Minuten später kam er." and "Keine Ahnung."
stay as they are. Nothing is changed right after the assistant asked something, since a short answer like
"Nicht an." is a real answer then.

How a rule is added: a log review (GENBU-285) finds a request that was misheard the same way more than once.
Write a made-up sentence like it into the rule's "fixes" and a few that must stay as they are into "keeps",
then the rule; the tests run every example of every rule. The bench in the agent tooling (prompt_bench.py)
shows whether the model then does the right thing with the new words."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
import re

NUMBER = (r"(?:\d+(?:[.,]\d+)?|eine[nr]?|ein|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|"
          r"fünfzehn|zwanzig|dreißig|vierzig|fünfundvierzig|fünfzig|sechzig|neunzig|anderthalb|halbe?n?)")
DURATION = rf"{NUMBER}\s+(?:sekunden?|sek|minuten?|min|stunden?|std)"
PERCENT = r"\d+\s*(?:prozent|%)"
# A room, as in "im Bad" or "in der Küche"; {room} is one of the house's area names.
IN_ROOM = r"(?:im|in\s+der|in\s+dem|in|vom|von\s+der)\s+{room}"

# Words around the sentence that don't change what it asks for.
POLITE = r"(?:(?:bitte|mal|jetzt|ok|okay|hey|genbu)[\s,]+)*"
END = r"(?:[\s,]+(?:bitte|mal|jetzt|danke))*"


@dataclass(frozen=True)
class Rule:
    """pattern matches the whole sentence without its closing punctuation (only its start when whole is
    False), case ignored. Its group "word" is replaced with say, or with what say gives for the match and the
    house's area names (folded name to name). {room} in pattern stands for any area name. fixes are
    sentences the rule puts right, with what they become; keeps are sentences it must leave alone."""

    name: str
    lang: str
    pattern: str
    say: str | Callable[[re.Match, dict[str, str]], str]
    fixes: tuple[tuple[str, str], ...] = field(default=())
    keeps: tuple[str, ...] = field(default=())
    whole: bool = True


def _glued(found: re.Match, rooms: dict[str, str]) -> str:
    return f"{found.group('what')} im {rooms.get(found.group('room').casefold(), found.group('room'))}"


def _dim(found: re.Match, rooms: dict[str, str]) -> str:
    # Home Assistant's light sentences want the room before "auf": "Dimme im Wohnzimmer auf 30 Prozent".
    room = found.group("before") or found.group("after")
    parts = ("Dimme", found.group("light"), room, "auf", found.group("percent"))
    return " ".join(" ".join(p.split()) for p in parts if p)


# The ihr form of a verb, which the speech-to-text writes when the end of the word runs into the next one.
IHR = {"stoppt": "Stopp", "macht": "Mach", "schaltet": "Schalte", "stellt": "Stelle", "weckt": "Weck",
       "dimmt": "Dimme", "spielt": "Spiele"}


TIMER_WORD = r"(?P<word>keine|keime|keiner|dimer|deimer|teil|tima|taima)"
STOP = r"(?:aus|stopp|stop|stoppen|abbrechen|beenden|löschen|weg)"

RULES: tuple[Rule, ...] = (
    Rule("timer", "de",
         rf"{POLITE}(?:(?:stell|stelle|setz|setze|mach|mache|start|starte)\s+(?:mir\s+)?(?:einen\s+|ein\s+|den\s+)?)?"
         rf"{TIMER_WORD}\s+(?:auf\s+|für\s+|von\s+)?{DURATION}(?:\s+und\s+{DURATION})?{END}",
         "Timer",
         fixes=(("Keine 10 Sekunden.", "Timer 10 Sekunden."), ("Keime 90 Sekunden", "Timer 90 Sekunden"),
                ("Dimer auf 5 Minuten.", "Timer auf 5 Minuten."),
                ("Stell einen Teil auf 3 Minuten.", "Stell einen Timer auf 3 Minuten."),
                ("Keine zwei Minuten und 30 Sekunden", "Timer zwei Minuten und 30 Sekunden"),
                ("Bitte Keine fünf Minuten.", "Bitte Timer fünf Minuten.")),
         keeps=("Keine Ahnung.", "Keine Ursache.", "Keine zehn Minuten später kam er.", "Keine 10 Sekunden mehr!",
                "Der andere Teil liegt noch im Keller.", "Teil 3 von 5.")),
    Rule("timer, time first", "de",
         rf"{POLITE}{DURATION}\s+{TIMER_WORD}{END}",
         "Timer",
         fixes=(("10 Sekunden Dimer.", "10 Sekunden Timer."), ("Zehn Minuten Keine", "Zehn Minuten Timer")),
         keeps=("10 Sekunden keiner da.", "Zehn Minuten keine Antwort.")),
    Rule("timer stop", "de",
         rf"{POLITE}(?:den\s+)?{TIMER_WORD}\s+{STOP}{END}",
         "Timer",
         fixes=(("Keine aus.", "Timer aus."), ("Dimer stopp!", "Timer stopp!"), ("Den Teil abbrechen", "Den Timer abbrechen")),
         keeps=("Keine aus Versehen.", "Keine Angst.", "Teil aus Holz.")),
    Rule("light", "de",
         rf"{POLITE}(?:(?:mach|mache|schalt|schalte)\s+(?:das\s+)?)?(?P<word>liegt|lied|lischt)"
         rf"(?:\s+{IN_ROOM})?\s+(?:an|aus|ein|ab)(?:\s+{IN_ROOM})?{END}",
         "Licht",
         fixes=(("Liegt aus.", "Licht aus."), ("Mach das Liegt im Bad an.", "Mach das Licht im Bad an."),
                ("Lied in der Küche aus", "Licht in der Küche aus")),
         keeps=("Das liegt im Bad.", "Es liegt an dir.", "Der Schlüssel liegt im Bad an der Wand.",
                "Spiel das Lied aus dem Film.")),
    # "Nicht" is a real word in an answer ("Nicht an."), so it is only taken as "Licht" with a room named.
    Rule("light, Nicht with a room", "de",
         rf"{POLITE}(?P<word>nicht)\s+(?:(?:an|aus|ein)\s+{IN_ROOM}|{IN_ROOM}\s+(?:an|aus|ein)){END}",
         "Licht",
         fixes=(("Nicht an im Büro.", "Licht an im Büro."), ("Nicht im Bad aus", "Licht im Bad aus")),
         keeps=("Nicht an.", "Nicht aus!", "Mach das nicht an.", "Nicht im Bad.", "Nicht an der Wand im Bad.")),
    Rule("dim", "de",
         rf"{POLITE}(?P<word>(?:dem|denn|dämm|dimmer|dimer|timer|dim)\s+(?P<light>das\s+licht\s+)?"
         rf"(?:(?P<before>{IN_ROOM})\s+)?auf\s+(?P<percent>{PERCENT})(?:\s+(?P<after>{IN_ROOM}))?){END}",
         _dim,
         fixes=(("Dem das Licht auf 20 Prozent.", "Dimme das Licht auf 20 Prozent."),
                ("Timer auf 30 Prozent im Wohnzimmer.", "Dimme im Wohnzimmer auf 30 Prozent."),
                ("Dimmer das Licht in der Küche auf 40 Prozent bitte", "Dimme das Licht in der Küche auf 40 Prozent bitte")),
         keeps=("Timer auf 30 Minuten.", "Denn das kostet 20 Prozent mehr.", "Dem Mann auf 20 Prozent.")),
    # Two words the speech-to-text glued together: "Musikbad aus." is "Musik im Bad aus.".
    Rule("glued room", "de",
         rf"{POLITE}(?:(?:mach|mache|schalt|schalte|spiel|spiele)\s+(?:die\s+|das\s+)?)?"
         rf"(?P<word>(?P<what>musik|licht|radio)(?P<room>{{room}}))\s+(?:an|aus|ein|ab|leiser|lauter|weiter){END}",
         _glued,
         fixes=(("Musikbad aus.", "Musik im Bad aus."), ("Mach das Lichtküche an", "Mach das Licht im Küche an")),
         keeps=("Musikbad.", "Musikbadewanne aus.")),
    # "Stoppt die Musik.": Home Assistant's own sentences only know "Stopp", so the rest has to follow.
    Rule("ihr form", "de",
         rf"{POLITE}(?P<word>{'|'.join(IHR)})\s+"
         r"(?=(?:die\s+musik|das\s+licht|den\s+timer|mich|einen\s+(?:timer|wecker))\b)",
         lambda found, rooms: IHR[found.group("word").casefold()],
         fixes=(("Stoppt die Musik.", "Stopp die Musik."), ("Weckt mich morgen um 7 Uhr", "Weck mich morgen um 7 Uhr"),
                ("Macht das Licht in der Küche aus.", "Mach das Licht in der Küche aus.")),
         keeps=("Macht nichts.", "Die Musik stoppt.", "Er macht das Licht aus.", "Stoppt die Uhr."),
         whole=False),
)

CLOSING = re.compile(r"[\s.!?,;:]*$")


@lru_cache(maxsize=8)
def _compiled(lang: str, rooms: frozenset[str]) -> tuple[tuple[Rule, re.Pattern], ...]:
    room = ("(?:" + "|".join(sorted((re.escape(r) for r in rooms if r), key=len, reverse=True)) + ")" if rooms
            else r"(?!)")  # no rooms: a rule that needs one never matches
    return tuple((rule, re.compile(rule.pattern.replace("{room}", room), re.I)) for rule in RULES
                 if rule.lang == lang)


def fix(text: str, lang: str | None, rooms: set[str] | frozenset[str] = frozenset()) -> str | None:
    """text with a misheard word put right, or None when no rule matches. rooms: the house's area names."""
    if not lang or not text:
        return None
    text = str(text)
    core = CLOSING.sub("", text)
    tail = text[len(core):]
    lead = core[:len(core) - len(core.lstrip())]
    core = core.strip()
    names = {r.casefold(): r for r in rooms if r}
    for rule, pattern in _compiled(lang, frozenset(names)):
        found = pattern.fullmatch(core) if rule.whole else pattern.match(core)
        if found:
            new = rule.say if isinstance(rule.say, str) else rule.say(found, names)
            start, end = found.span("word")
            return lead + core[:start] + new + core[end:] + tail
    return None
