# A local AI server for the Shows

How to set up and check the machine that answers for the Shows when Home Assistant uses Ollama for
the language model and a separate faster-whisper server for speech to text. The reasons behind each
step are in [voice-setup.md](../voice-setup.md). This page is the order to do them in.

## Setting up

1. Install Ollama and pull one model that can call tools. A 4B model fits a 6 GB card next to
   Whisper
2. In Ollama's systemd unit set `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_CONTEXT_LENGTH=16384` and
   `HOME` to Ollama's own folder, for example `Environment=HOME=/var/lib/ollama`. Without `HOME`
   the `ollama` command stops with "$HOME is not defined" when a unit or timer runs it
3. Convert `openai/whisper-large-v3-turbo` to CTranslate2 float16 with
   `ct2-transformers-converter --quantization float16`. Write down the revision you converted, so a
   rebuild gives the same model
4. Run the Wyoming faster-whisper server with that model on the card, language `de`, beam size 5
   and the initial prompt `Genbu stellt Timer, Wecker und Erinnerungen in der Küche und im Wohnzimmer.`
   ([why](../voice-setup.md#whisper))
5. Make the Whisper service start after Ollama has loaded its model. Ollama needs more free card
   memory while it loads than once it runs, so on a 6 GB card Whisper loaded first pushes part of
   the model onto the CPU
6. In Home Assistant add the Ollama integration and one conversation entry with the instructions
   from [voice-setup.md](../voice-setup.md#the-instructions). Set **Think before responding** off,
   **Keep alive** -1, **Context window size** 16384
7. Add the Whisper server through **Settings, Devices & services, Add integration, Wyoming
   Protocol**
8. Make or change the pipeline: the Wyoming server for speech to text, the Ollama entry as
   conversation agent, Piper for speech
9. In **Settings, Voice assistants, Expose**, open the cog and turn off exposing new entities. Then
   go through the list and expose only what people ask about
10. Run the installer for any Show. After it adds the Show it runs the language model check (below)

## Checking

The installer's check runs after every Show it adds and asks before each change. `--ai-check`
applies the changes without asking, except that unavailable entities stay exposed, since a device
that is only switched off looks the same. `--no-ai-check` skips the check. It looks at:

- entities exposed to Assist, and the ones that are unavailable or unknown
- whether Home Assistant exposes new entities on its own
- the Ollama entry's thinking, keep alive and context window, and how long its instructions are
- pipelines that no Show or other device uses
- the Whisper add-on, when it runs and no pipeline listens through it

Everything it changes is saved to the backups folder first. It never deletes a pipeline or
uninstalls an add-on: it names them, and you remove them in Home Assistant.

On the server itself:

```sh
ollama ps                                  # the model shows 100% GPU
nvidia-smi --query-gpu=memory.used,memory.total --format=csv
journalctl -u ollama -n 50                 # no "out of memory", no reload every few minutes
```

If `ollama ps` shows a CPU share, stop Whisper, unload and load the model, then start Whisper again.

## Cleaning up after a move

Moving from the Whisper add-on to the server leaves two things behind:

- the add-on, which keeps its model in memory on the Home Assistant machine whether anyone uses it
  or not (about 1 GB for `small-int8`). Uninstall it under **Settings, Add-ons, Whisper** once no
  pipeline uses it
- the pipeline that used it, if you made a new one instead of changing it. Delete it under
  **Settings, Voice assistants**

The installer's check names both when it finds them.
