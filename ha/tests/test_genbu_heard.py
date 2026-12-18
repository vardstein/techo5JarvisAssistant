"""GENBU-298: misheard words are put right only where the whole sentence is a clear request."""

import pytest

from custom_components.genbu import heard

ROOMS = {"Bad", "Küche", "Wohnzimmer", "Büro", "Schlafzimmer"}


@pytest.mark.parametrize("rule", heard.RULES, ids=lambda rule: rule.name)
def test_every_rule_has_examples(rule):
    assert rule.fixes, f"{rule.name}: a rule needs at least one sentence it puts right"
    assert rule.keeps, f"{rule.name}: a rule needs at least one sentence it leaves alone"


@pytest.mark.parametrize("said,meant", [f for rule in heard.RULES for f in rule.fixes])
def test_fixes(said, meant):
    assert heard.fix(said, "de", ROOMS) == meant


@pytest.mark.parametrize("said", [k for rule in heard.RULES for k in rule.keeps])
def test_keeps(said):
    assert heard.fix(said, "de", ROOMS) is None


@pytest.mark.parametrize("said", [
    # Things a TV or a person says near a Show, from the GENBU-298 bench (made-up wording)
    "Andreas Scheuer.", "Keine Ahnung, was du meinst.", "Ich hab dir doch gesagt, dass er nicht mehr kommt.",
    "Get out of the car, now!", "und dann hat er einfach", "Timer 10 Minuten.", "Licht im Bad an.",
    "Wie spät ist es?", "", "   ", "Nicht.", "Keine.", "Dimmer.",
])
def test_everything_else_is_left_alone(said):
    assert heard.fix(said, "de", ROOMS) is None


def test_rooms_only_from_the_house():
    assert heard.fix("Nicht an im Büro.", "de", set()) is None
    assert heard.fix("Nicht an im Keller.", "de", ROOMS) is None
    assert heard.fix("Nicht an im Keller.", "de", ROOMS | {"Keller"}) == "Licht an im Keller."
    assert heard.fix("Musikbad aus.", "de", {"bad"}) == "Musik im bad aus."


def test_only_for_a_language_with_rules():
    assert heard.fix("Keine 10 Sekunden.", "en", ROOMS) is None
    assert heard.fix("Keine 10 Sekunden.", None, ROOMS) is None


def test_case_spacing_and_closing_kept():
    assert heard.fix("  keine 10 sekunden!! ", "de", ROOMS) == "  Timer 10 sekunden!! "
    assert heard.fix("DIMER AUF 5 MINUTEN", "de", ROOMS) == "Timer AUF 5 MINUTEN"
