# Adding a mishearing rule

How to teach Genbu's agent one more word that speech to text keeps getting wrong. What the rules
do and why is in [voice-setup.md](../voice-setup.md#words-whisper-keeps-getting-wrong). The rules
live in [heard.py](../../ha/custom_components/genbu/heard.py).

## When a rule makes sense

- The same request came out wrong the same way more than once, in a log review or a test
- Home Assistant's own sentences would handle the request with the right word. Check that first in
  **Developer tools, Assist**: type the sentence with the right word and look at the intent it finds.
  This only matches, it runs nothing
- One odd transcript is no reason. Whisper writes all sorts of things once

A word the model gets right on its own most of the time doesn't need a rule either. The prompt's
"Was du hörst" lines cover the rare cases.

## Steps

1. Write a made-up sentence like the misheard one. Never copy text from a conversation log into
   the repository: logs stay private, the example only has to sound the same
2. Find the rule it belongs to in `RULES`, or add one. Put the example in `fixes` as a pair of what
   Whisper wrote and what was meant
3. Add sentences to `keeps` that use the same wrong word in ordinary speech and must stay as they
   are: TV dialogue, a sentence that starts the same way, the word as a real answer. A rule without
   keeps fails the tests
4. Change the pattern until all fixes and keeps pass:
   `python -m pytest -q tests/test_genbu_heard.py` from `ha/`, in a Python with
   `pytest-homeassistant-custom-component` installed
5. Run the whole integration test suite, then the repository's own tests
6. Optional, with Ollama at hand: add a case to the agent tooling's `prompt_bench.py` and run it with
   `--heard heard.py`, so the model gets the fixed words the way the agent hands them on
7. Ship it as a new build of the integration, see
   [update-the-integration.md](update-the-integration.md)

## Writing the pattern

- A rule matches the whole sentence, so write out everything a request around the word may contain:
  a verb in front, a room, a duration, "bitte" at the end. `POLITE`, `END`, `DURATION`, `PERCENT`
  and `IN_ROOM` in heard.py are there for that
- Name the misheard word's group `word`. Only that part is replaced; case, spacing and the closing
  stay as Whisper wrote them
- `{room}` in a pattern stands for the house's area names. Without areas it matches nothing
- `whole=False` lets a rule look only at the start of a sentence. Use it only with a lookahead that
  still pins down what follows, like the "ihr" form rule does
- `say` can be a function when the right text depends on the match, like the glued room rule. The
  dim rule uses one to move the room in front of "auf", because Home Assistant only matches it there

## Checking it on the real thing

After the new build runs, say the sentence to a Show and look at what happened in
**Settings, Voice assistants**, the pipeline's **Debug**: the speech to text line keeps what Whisper
wrote, and the conversation step shows whether Home Assistant or the model handled it. With
`custom_components.genbu: debug` in the logger settings the log also has a line "heard ... as ...".
