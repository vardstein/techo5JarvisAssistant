# Putting a new Genbu Assistant build into Home Assistant

How to move a running Home Assistant to another build of the integration in
`ha/custom_components/genbu/`, and how to go back. First installs are in
[update-leader.md](../update-leader.md#setting-it-up). Home Assistant loads the integration only when
it starts, so nothing changes until the restart at the end.

## By hand

1. Note the live version: `"version"` in `/config/custom_components/genbu/manifest.json`
2. Copy the live folder somewhere outside `/config/custom_components`, for example
   `/config/genbu-backups/genbu-1.4.18/`. A copy left inside `custom_components` is read as another
   integration
3. Delete `/config/custom_components/genbu/` and copy the new folder in whole, `brand/` included.
   Copying over the old one leaves files a newer build no longer has, and Python still imports them
4. Check the configuration: **Developer tools, YAML, Check configuration**, or `ha core check` on the
   command line. It must say the configuration is valid
5. Restart Home Assistant. Then **Settings, Devices & services, Genbu Assistant** shows the new
   version on its device, and **Settings, System, Logs** has no errors from `custom_components.genbu`

To go back, do the same with the backup folder as the new one.

## From a root shell on the Home Assistant OS host

A script that runs as root outside Home Assistant, for example through the virtual machine's guest
agent, must treat `/config` as somebody else's folder. The Home Assistant container runs as root and
can put a link, a FIFO or a device anywhere in it, and root following one of those writes or reads
outside `/config`. The maintainer's deploy script keeps to these rules, and its test plants each case:

- Send the archive on standard input and unpack it in a fresh folder outside `/config` that no
  container sees, on the same filesystem as `/config`
- Before unpacking, list the archive and refuse anything that isn't a plain file or folder, any
  name outside `custom_components/genbu`, any `..` part and any leading slash. After unpacking,
  check the tree again, hard links included
- Check that `custom_components`, the live folder and the backup folder are plain folders and not
  links, and cap the payload size
- Move the live folder into the private stage first, then read its version and pack the backup
  there. The version goes into a file name, so cut it to letters, digits and dots
- Swap with `mv -T`, which is rename(2) on one filesystem. It replaces nothing through a link: a
  link planted at the target makes it fail
- If something fails after the live folder moved, put it back
- Set owner root and modes 644 and 755 on the new files. Unpacking as root otherwise keeps the
  owner from the machine the archive was made on
- On the machine that sends it, never put a name into a remote command line unless it is only
  letters, digits, dots, dashes and underscores

Then `ha core check` and `ha core restart`, each after asking whoever looks after that Home
Assistant.
