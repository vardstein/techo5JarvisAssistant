<div align="center">

<img src="docs/branding/genbu-icon.png" alt="Genbu: a tortoise with a snake wound around its shell" width="160">

# Genbu Show

**Linux firmware that turns unlocked Amazon Echo Shows into Home Assistant voice satellites with a touch screen**

Echo Show 5 and Show 8 · Alpine Linux and one Go daemon · Signed updates in three channels · Fork of TECHO5

[Devices](#compatible-devices) · [Install](#install) · [Genbu Assistant](#genbu-assistant) · [Updates](#updates-and-channels) · [Credits](#upstream-and-credits) · [Support TECHO5](#supporting-techo5) · [Docs](docs/)

</div>

## What it is

Genbu Show replaces Android and Alexa on an unlocked Echo Show with a small Alpine Linux image and one
Go daemon, `echod`. The Show then joins Home Assistant as an ESPHome device, and Home Assistant runs
the voice pipeline, the screen and the updates.

Genbu Show is a fork of [TECHO5](https://github.com/HuskerMinion/techo5), which did the hard work of
getting Linux onto these devices. The fork adds a Home Assistant integration called Genbu Assistant, an
installer with safety gates, a board catalogue and separate signed release channels. Everything under
the hood that makes a Show run Linux comes from TECHO5 and from
[EchoLocal](https://github.com/ygelfand/echolocal) before it.

> [!IMPORTANT]
> This is the `stable` branch, which carries the v1.0.2 stable release. Genbu Assistant, the board
> catalogue and the Echo Show 5 2nd gen come with a later stable release. Until then, links to them
> point to the commit where they were written.

The code and many docs still say Jarvis Show, the project's first name. Examples are
`tools/jarvis-show.py`, the `/jarvis-display` dashboard route and `/etc/jarvis-show-release.json` on
the Show. Both names mean the same project.

> [!NOTE]
> TECHO5's maintainers have no part in this fork. Please report problems with Genbu Show in this
> repository's issues, and keep TECHO5's tracker for TECHO5 itself.

## Compatible devices

Genbu Show supports three Echo Shows. All three run the same daemon and the same root filesystem, while
the boot image, the unlock payload and TWRP are made for each board and never mixed.

| Device | Year | Model number | Board | Status |
|---|---|---|---|---|
| Echo Show 8, 1st gen | 2019 | C7H6N3 | crown | Installs end to end |
| Echo Show 5, 1st gen | 2019 | H23K37 | checkers | Installs end to end, the unlock needs its hashes passed in |
| Echo Show 5, 2nd gen | 2021 | C76N8S | cronos | Comes with a later release |

The model number is printed on the underside of the Show. For a 1st gen Show 5 the installer takes the
unlock hashes with `--amonet-hashes`. A 2nd gen Show 5 needs that too, and an install also needs a
release whose root filesystem lists cronos.

From a later release on, the board catalogue in
[`catalogue/products/genbu-show-v1.json`](https://github.com/vardstein/techo5JarvisAssistant/blob/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/catalogue/products/genbu-show-v1.json) says which boards a
release covers. [docs/board-catalogue.md](https://github.com/vardstein/techo5JarvisAssistant/blob/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/docs/board-catalogue.md) explains the catalogue and what
is still open for each board, and [docs/board-catalogue-evidence.md](https://github.com/vardstein/techo5JarvisAssistant/blob/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/docs/board-catalogue-evidence.md)
has what each fact rests on.

TECHO5 covers more devices than this fork. The Echo Show 8 2nd gen (athena), the Echo Spot, the Echo Dot
2nd gen, the Echo 2nd gen and Android tablets run TECHO5 and its sister projects, which are linked from
[TECHO5's README](https://github.com/HuskerMinion/techo5#readme). Genbu Show doesn't build for them.

> [!WARNING]
> Unlocking and flashing can leave a Show that doesn't boot. Read the runbook first and keep the
> recovery backup the installer makes.

## Install

The installer runs on Linux with Python 3.10 or later, `adb`, `fastboot`, `git`, `bash` and GNU
`timeout`. It talks to the serial console, so your user needs to be in the `dialout` or `uucp` group.
Connect one Show on mains power, then run:

```sh
python3 tools/jarvis-show.py preflight
python3 tools/jarvis-show.py install --name <name>
```

`preflight` checks the computer and the input files and doesn't touch the Show. `install` works out the
board and fetches the pinned LineageOS zip and boot image. A Show that is still locked gets unlocked with
amonet. The installer then makes a recovery backup and checks the boot image, the root filesystem and
the backup before it erases anything, and it asks before every write.

At the end it adds the Show to Home Assistant as an ESPHome device. It then asks for the assistant and
the wake word, and sets up DashCast and Music Assistant.

These guides go into more detail:

- [docs/jarvis-show-runbook.md](docs/jarvis-show-runbook.md) has the install step by step
- [docs/jarvis-crown-installer.md](docs/jarvis-crown-installer.md) has every gate, command and switch,
  how to take a Show out again and how to find Shows
- [docs/one-command-installer.md](docs/one-command-installer.md) has the order of the safety gates

`tools/install-show.py` is TECHO5's installer and is still in the repository. This fork's releases are
made for `jarvis-show.py`.

## Genbu Assistant

Genbu Assistant comes with a later stable release, and the v1.0.2 release doesn't include it. It is a
Home Assistant integration in [`ha/custom_components/genbu`](https://github.com/vardstein/techo5JarvisAssistant/tree/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/ha/custom_components/genbu) that gives
the house one place for its Shows. To install it, copy that folder to `/config/custom_components/genbu/`
on Home Assistant and restart Home Assistant. The Show installer adds the integration from there.

### Updates for the whole house

Genbu Assistant reads the release channel once for the house and offers one update card, Genbu Show
firmware. Every Show follows that card, so all Shows stay on the same version and none of them asks
about an update on its own.

### Genbu Control Center

The Control Center is a page in the Home Assistant sidebar. It has a card for the house and one card per
Show, in groups that fold away. Each Show's card holds its automations and a switch for each optional
feature.

### The assistant

The wake word runs on the Show, with Okay Nabu as the default, and the voice pipeline runs in Home
Assistant. When the house's assistant is a language model, Genbu Assistant gives it a tool for the
Shows' firmware, so a request to update works however it is worded.

[docs/genbu-assistant.md](https://github.com/vardstein/techo5JarvisAssistant/blob/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/docs/genbu-assistant.md) has the design and what was decided, and
[docs/update-leader.md](https://github.com/vardstein/techo5JarvisAssistant/blob/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/docs/update-leader.md) explains how updates work across the house.

## Updates and channels

Releases are signed with an Ed25519 key, and a Show accepts only what that key signed
([docs/ota-identity.md](docs/ota-identity.md)). A Show installs an update into the spare of two root
filesystem slots, boots it on trial and falls back by itself if the new one doesn't settle.

Each channel has its own branch and release names. A Show follows its own channel setting, and once
Genbu Assistant is installed it sets one channel for the whole house.

| Channel | Branch | Release names |
|---|---|---|
| Stable | `stable` | `vX.Y.Z-stable.N` |
| Staging | `staging` | `vX.Y.Z-staging.N` |
| Dev | `dev` | `vX.Y.Z-dev.N` |

A push to one of those branches tests, builds, signs and publishes a release on its channel. Work moves
from dev to staging and then to stable.

- [docs/ota-channels.md](docs/ota-channels.md) explains how the channels serve updates and how
  versions rank
- [docs/release-pipeline.md](docs/release-pipeline.md) has what a release contains and how it is made
- [docs/WORKFLOW.md](https://github.com/vardstein/techo5JarvisAssistant/blob/3c08ad828601ddb7d0d53ab8edd391f89dcf2b97/docs/WORKFLOW.md) has the branches, from a task to stable

## What's in the repository

The main folders and tools are these.

| Path | Contents |
|---|---|
| `echod/` | The daemon with audio, wake word, echo cancelling, screen, touch, camera, Bluetooth and updates |
| `ha/` | Home Assistant parts, with Genbu Assistant from a later release on |
| `dashcast/` | Streams Home Assistant dashboards to the Show's screen |
| `tools/jarvis-show.py` | The installer, with its modules in `tools/jarvis_crown/` |
| `tools/linux/` | Tooling for the root filesystem and the boot image |
| `tools/release-jarvis-show.sh` | Signs and publishes a release |
| `docs/` | Design notes, runbooks and acceptance lists |

`echod` also speaks the ESPHome native API. [dashcast/README.md](dashcast/README.md) and
[tools/linux/README.md](tools/linux/README.md) describe those two folders.

## Tests

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
(cd echod && go vet ./... && go test ./...)
```

CI runs the checks on every pull request.

When you report a problem or open a pull request, remove anything personal first. That means serial
numbers, MAC and IP addresses, Wi-Fi names, tokens and people's names.

## Upstream and credits

Genbu Show is TECHO5 underneath. TECHO5 started from [EchoLocal](https://github.com/ygelfand/echolocal)
by Yuri Gelfand, which turned the Echo Dot 2 into an ESPHome satellite with a single Go daemon. Most of
what makes a Show run under Linux is their work. TECHO5's credits follow as upstream lists them.

### Supporting TECHO5

Genbu Show wouldn't exist without TECHO5. Anyone who finds this fork useful can support the original
project and its creator on [TECHO5's Buy Me a Coffee page](https://buymeacoffee.com/huskerminion).
Support given there goes to TECHO5's creator alone.

### The path here

- [EchoLocal](https://github.com/ygelfand/echolocal) (MIT, Yuri Gelfand), the daemon TECHO5 is built
  on, and [go-esphome-device](https://github.com/ygelfand/go-esphome-device), the ESPHome device API it
  speaks
- amonet-cronos and kaeru (k4y0z, [R0rt1z2](https://github.com/R0rt1z2)), the bootloader unlock and
  recovery that make any of this possible
- saiyaku-athena ([R0rt1z2](https://github.com/R0rt1z2) with bengris32 and FieryFlames (jackmthws),
  thanks to nuno407 for the META mode idea), the unlock for the 2nd gen Echo Show 8,
  [on XDA](https://xdaforums.com/t/unlock-root-twrp-unbrick-amazon-echo-show-8-2nd-gen-2021-athena.4804958/)
- The mainline Linux kernel, and everyone who brought the MT8183 into it for its Chromebooks, which the
  2nd gen Show 8's kernel is built on
- [vpavlin/mt8183-camera](https://github.com/vpavlin/mt8183-camera) (Václav Pavlín), cameras on MT8183
  Chromebooks with no ISP firmware, on BayLibre's and MediaTek's sensor interface and CAMSV drivers,
  which the 2nd gen Show 8's camera runs on (its OV13855 register tables are Rockchip's)
- [@proffalken](https://github.com/proffalken), the
  [step-by-step install from Linux](https://gist.github.com/proffalken/377ae50146affe1886dddaaacb87926b)
  that TECHO5's [Getting started](docs/getting-started.md) and cross-platform installers are based on
- LineageOS 18.1 for cronos (unofficial, R0rt1z2), built on
  [Amazon's GPL kernel source](https://github.com/amazon-oss/android_kernel_amazon_mt8163), the kernel
  TECHO5 rebuilds and the vendor drivers it keeps, with [TWRP](https://twrp.me/) as the way back
- ShowAssist and the
  [View Assist Companion App](https://github.com/msp1974/ViewAssistCompanionApp) (Mark Parker), what
  ran the Show before TECHO5 and the first proof it could be a Home Assistant satellite
- [jxlarrea/lineageos-echo-show-camera](https://github.com/jxlarrea/lineageos-echo-show-camera), the
  OV02B10 camera driver and sensor fixes, the privacy latch, and echo cancelling work on the Echo Show
  family
- [bengris32/linux-mtk](https://github.com/bengris32/linux-mtk), the mainline MT8163 effort and a map
  of the hardware
- The BQ Aquaris E10 GPL source release, MediaTek's ISP register map for this chip generation, which
  let the camera run from userspace
- [@Empty2k12](https://github.com/Empty2k12), the first hardware findings from an Echo Show 5 1st gen
  (checkers), including the recipe that made its speaker play, in
  [TECHO5 pull request #2](https://github.com/HuskerMinion/techo5/pull/2)
- [@JonGilmore](https://github.com/JonGilmore), who tested every 1st gen build on a real unit over two
  days and whose reports found or confirmed the microphones, the mute latch cutting their power, the
  camera and the spoken replies

### What runs on the device

- [microWakeWord](https://github.com/kahrendt/microWakeWord) (Kevin Ahrendt), the
  [ESPHome wake word models](https://github.com/esphome/micro-wake-word-models), and
  [zserge/microwakeword](https://github.com/zserge/microwakeword) for Go
- [Home Assistant](https://www.home-assistant.io/) and [ESPHome](https://esphome.io/), for Assist, the
  native API and the reason to build any of this
- [Music Assistant](https://www.music-assistant.io/) and [Sendspin](https://github.com/Sendspin/sendspin-go)
- [Radio Browser](https://www.radio-browser.info/), through Home Assistant's integration, for stations
  near home
- For the rain map and weather alerts, the U.S. [National Weather Service](https://www.weather.gov/) for
  the radar and the [alerts](https://www.weather.gov/documentation/services-web-api) (public domain),
  with the radar's map tiles from the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/)
  at Iowa State University, [RainViewer](https://www.rainviewer.com/api.html) for the radar outside the
  U.S., NASA's [GIBS](https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api)
  for the Blue Marble map and NOAA's GOES satellites' clouds, and
  [GeoNames](https://www.geonames.org/) (CC BY 4.0) for the town names
- [Alpine Linux](https://alpinelinux.org/), BusyBox, Dropbear, wpa_supplicant, [BlueZ](https://www.bluez.org/),
  [bluez-alsa](https://github.com/arkq/bluez-alsa) (arkq), and
  [webrtc-audio-processing](https://gitlab.freedesktop.org/pulseaudio/webrtc-audio-processing)
- Go libraries go-mp3 (Hajime Hoshi), godbus, gorilla/websocket, zeroconf, mewkiz/flac, pion/opus,
  cobra, viper, protobuf and the Go fonts, and for calls [diago](https://github.com/emiago/diago) and
  [sipgo](https://github.com/emiago/sipgo) (Emir Aganovic), [Pion](https://github.com/pion) SRTP and
  RTP, and zaf/g711

[NOTICE](NOTICE) has the licences of the code carried in this repository.

## Licence

Genbu Show is under GPL-3.0 or later, see [LICENSE](LICENSE). Anyone may use, change, share and sell
it, as long as what they pass on stays open under the same terms.

TECHO5 and EchoLocal are both under the MIT licence. Their code stays under MIT, and its notices are in
[NOTICE](NOTICE) along with those of every other part.

Genbu Show isn't affiliated with Amazon. Echo and Alexa are trademarks of Amazon.com, Inc.

---

<sub><img src="docs/branding/openjade-stone.svg" alt="" width="16" height="16" align="top">&nbsp;<b>openJade</b> · Genbu Show</sub>
