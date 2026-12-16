# onsite

![onsite: a marble Hermes in a winged helmet, at work on a laptop](docs/brand/readme.png)

Open a project folder on your own computer and the
[Hermes](https://github.com/NousResearch/hermes-agent) that lives on
your server works in it.

Hermes stays on your server. Its commands and file edits run on the
computer the folder lives on, as you. It is the way of working you
know from Claude Code, Codex and the other big coding apps, for a
Hermes that lives somewhere else.

- **Open a folder. That is the whole switch.** The folder you open
  picks the computer. There is no switch phrase and no mode.
- **Approve where you are.** Risky commands stop at Hermes' own
  prompt, in the app you are holding. A chip in the desktop app names
  the computer in use.
- **No program to run on your computer.** The server logs in to it
  over SSH, as you. Your computer needs its SSH server on and the
  server's key accepted. The server has to be able to reach it,
  directly or over a VPN.

It is a Hermes plugin. Hermes itself is not patched.

New to it? The [guide](docs/guide.md) shows each screen in plain
words.

**Status: v0.1.0, a first release candidate.** Phases 1 to 4 of the
build pass on a test rig, against a container and against a real
laptop. The last step, a person using it from the real clients, has
not happened. See [What is tested](#what-is-tested).

Site: <https://saxby-tools.github.io/hermes-onsite/>

<!-- onsite:shots /-->

## How it compares to the big coding apps

| What the big coding apps do | Hermes on a server, alone | With onsite |
| --- | --- | --- |
| Work in the project folder you open | Works on the server | Yes. The folder picks the computer |
| Run commands and edit files on your computer, as you | No | Yes |
| Ask before risky steps, in the app you are using | Yes, for the server | Yes, the same prompt |
| Show where the work is happening | No | A chip and a pane in the desktop app |
| Browse your computer's files and start work in a folder | No | Its real files, in the app's own file tree. "Open project" in the pane picks a folder on your computer. Both seen in the real app on a test rig |
| Finish a command that asks for a login or a token | No | A card in the desktop app, where you type it. Seen in the real app on a test rig, with a real model |
| Use the tools on your computer | No | MCP servers run there |
| See and use your computer's screen | The server's screen only | Yes, by two routes. Narrowly tested |
| Offer a settings screen | No | One page: turn onsite on, add computers, have the server make a key. Seen in the real app on a test rig |
| Work from a phone | Not checked | Not tested |

## How it works

<!-- onsite:diagram {"caption": "Chat goes to the host. Tool calls come back past the gate."} -->

```text
  the machine you sit at                    the always-on host
  ----------------------                    ------------------
  Hermes CLI, TUI, Desktop  --- chat --->   Hermes agent loop
  or an editor                              memory, skills, model
                                                   |
                                            approval gate (stock)
                                                   |
                                            onsite backend (this plugin)
                                              |              |
  your shell and files  <--- SSH, as you ---  laptop       mac
                                              target      target
                                                         (local)
```

<!-- /onsite:diagram -->

One backend plugin routes each session's tool calls to a named
target. The clients, the agent loop and the approval gate are stock
Hermes.

A session picks its target once, from the folder it was opened in:

1. A target set with `/onsite <target>` wins for that session.
2. Otherwise the longest matching path wins.
3. Otherwise the default target is used.

A session never moves to another machine by itself. If its target is
down, tool calls fail with an error that names the target.

<!-- onsite:notice {"kind": "terms"} -->

- **Host.** The server Hermes runs on. This page also calls it the
  server.
- **Target.** A computer Hermes' tools can run on: the host itself,
  or one it reaches over SSH. The desktop app calls it a machine.
- **Profile.** One Hermes set-up on the host, with its own settings
  and plugins. A host can hold several.
- **Gateway.** The Hermes service on the host that the apps talk to.
- **Agent plugin.** The part of onsite that runs on the host.
- **Desktop UI.** The part of onsite that runs inside the Hermes
  Desktop app, on the computer the app is on.
- **Folder rule.** Anything that ties a folder to a target: a
  prefix, a path map or a mount.
- **Mount.** A folder on the host that shows a target's whole disk,
  files and all. Nothing is copied.
- **Hermes home.** The folder that holds a profile's `config.yaml`.

<!-- /onsite:notice -->

In the examples the host's target is named `mac` and the other is
`laptop`. Both are only names.

## Requirements

- A server that runs Linux or macOS. Hermes also runs on Windows,
  but onsite has never been run on a Windows server and refuses to
  load on one. A target runs Linux or macOS too.
- Hermes v0.23.2 or v1.0.4. Those are the two releases onsite has
  been run on. Any release from 0.23.2 up to the last 1.0 will load
  the plugin. Hermes 1.1 will not load it. A later release of onsite
  lifts that once it has been run there. `hermes --version` says
  what you have, and `hermes update --check` says what an update
  would bring. Hermes will offer the update. If you take it and
  `/onsite` is gone, that is why: set `terminal.backend` back to
  `local` until onsite catches up. See [Limits](#limits) and
  [Hermes 1.0](#hermes-10).
- `plugins.isolation: in_process`, which is Hermes' default.
  `hermes config get plugins.isolation` prints it. Hermes cannot run
  a terminal backend under the other setting.
- For an SSH target: the host must be able to log in to that machine
  with a key and no prompt, and the machine needs `bash`. So the
  machine runs an SSH server and has the host's public key in its
  `authorized_keys`. On a Mac the SSH server is one switch: System
  Settings, General, Sharing, Remote Login. On Linux it is the
  OpenSSH server, `sshd`. Its file transfer, SFTP, must be left on,
  as it is unless someone turned it off.

  Check it from the host, as the user Hermes runs as. This must
  return at once, with no question:

  ```bash
  ssh you@laptop.example true
  ```

  The first time, it asks whether to trust the machine's key. Say
  yes once. If it asks for a password, `ssh-copy-id
  you@laptop.example` on the host is the usual fix, after
  `ssh-keygen` if the host has no key yet. The host must be able to
  reach the machine: on the same network, or over a VPN.

  With no shell on the host, the desktop app can do this part. See
  [Set up in the desktop app](#set-up-in-the-desktop-app).
- On a Linux server, the `sshfs` program, to show a target's files
  on the server. A macOS server needs nothing. See
  [A target's files on the host](#a-targets-files-on-the-host).
- No Python packages of its own. It drives the `ssh` program you
  already have and uses only what Hermes ships.

## Install

onsite has two parts. The agent plugin runs on the server. The
desktop UI runs in the Hermes Desktop app, on the computer the app is
on. A set-up that only uses a terminal needs the agent plugin alone.

A profile loads plugins only from its own folder. For any profile but
the default, write `hermes -p <profile>` in place of `hermes`, here
and in every command on this page.

### Option 1 (recommended): two installs, one on the server and one in the desktop app

1. On the server, run:

   ```bash
   hermes plugins install https://github.com/saxby-tools/hermes-onsite/tree/main/onsite --enable
   ```

2. In the desktop app, open Hermes Market, then Plugins, and click
   "Install from Git". Before Hermes 1.0 the list is under
   Capabilities, then Plugins.
3. Paste this address and click "Review repository":

   ```text
   https://github.com/saxby-tools/hermes-onsite/tree/main/onsite/desktop
   ```

4. Click Install.

It is done when a chip that starts with "onsite" shows at the bottom
right of the app.

### Option 2: one install, all from the desktop app

For a profile that does not have onsite yet.

1. In the desktop app, open Hermes Market, then Plugins, and click
   "Install from Git". Before Hermes 1.0 the list is under
   Capabilities, then Plugins.
2. Paste this address and click "Review repository":

   ```text
   https://github.com/saxby-tools/hermes-onsite/tree/main/onsite
   ```

3. The dialog lists two parts, "Agent plugin" and "Desktop UI".
   Under "Install for agent", pick the profile to install into.
   Before Hermes 1.0 the label is "Install for profile".
4. Click Install. Both parts install and turn on.

### Troubleshooting

| What happens | What to do |
| --- | --- |
| The dialog says "No agent or desktop plugin artifacts found in this repository." | The address is missing its folder. Paste the whole address from the option, through `/onsite` or `/onsite/desktop`. |
| No chip after the install | In the plugin list, find Onsite and turn on its switch. Hermes 1.0 lists it under Installed, as `onsite-desktop`. Before 1.0, open Onsite's entry and turn on the switch labelled Desktop. |
| Onsite has no Desktop switch | The desktop UI is not on this computer. Run steps 2 to 4 of option 1 again. If the app is on the server itself, click Rescan, beside "Install from Git". |
| Option 2 says the agent plugin already exists | That profile has it. The desktop UI was still installed. Turn on its Desktop switch. Leave "Force reinstall" off, or it replaces the plugin on the server. |
| "Install from Git" cannot fetch the address | The computer needs `git`. Without it, copy the desktop UI by hand, below. |
| `hermes onsite` is not a command | The plugin is installed but off. Run `hermes plugins enable onsite`. |
| `/onsite` is unknown in a new chat | Restart the Hermes gateway. A running gateway should pick the plugin up without one. |
| Hermes warns about a custom, unreviewed source | Expected until onsite is in the Hermes catalog. |
| Something in the app does nothing, or the file tree stays on Loading | Press F12 in the app to open its inspector. If nothing opens, F12 is turned off in Settings, Advanced. In the Console tab, type `[onsite]` in the filter box and click again. Each step is written there with how long it took and how it ended. |
| `hermes plugins list` says "provenance: drift" | Expected. Hermes says it of any plugin installed from a folder of a repository. |
| The pane says a machine "cannot be mounted" because the place "is inside the Hermes home" | The server has no usual place for mounts. Hermes' Docker image is one such server. Open Settings, Plugins, Onsite, click Edit, and name a folder outside the Hermes home under "Folder on the server for its files". See [A target's files on the host](#a-targets-files-on-the-host). |
| The file tree reads "Path is outside the managed read boundary" | Hermes runs in its Docker image and only lets the app read `/opt/data`. See "Hermes in Docker" under [A target's files on the host](#a-targets-files-on-the-host). |
| The agent says "Write denied" and names `HERMES_WRITE_SAFE_ROOT` | Hermes runs in its Docker image, which only lets file tools write under `/opt/data`. See "Hermes in Docker" under [A target's files on the host](#a-targets-files-on-the-host). |
| The chip reads `onsite: no answer` | The server did not reply in time. It may be busy or restarting. The chip asks again every five seconds. Hover over it for the reason. |

#### Copy the desktop UI by hand

Run both lines on the server. They put one file on the computer the
app runs on:

```bash
ssh you@laptop.example mkdir -p .hermes/desktop-plugins/onsite
```

```bash
scp "$(dirname "$(hermes config path)")/plugins/onsite/desktop/plugin.js" you@laptop.example:.hermes/desktop-plugins/onsite/plugin.js
```

<!-- onsite:notice {"kind": "untested"} -->

The command in option 1 has been run into an empty Hermes home, and
into a fresh profile on Hermes' own Docker image. The address that
ends in `/onsite/desktop` has been pasted into the real app once, on
a test rig with app version 0.23.2. It installed and the chip came
up with no switch to turn on. The address for both parts has been
pasted into the real app once, on a test rig with app version 1.0.4,
for a profile that had no onsite. Both parts installed and the chip
came up with no switch to turn on. The command in option 1 has also
been run into a fresh profile on Hermes 1.0.4's Docker image.

<!-- /onsite:notice -->

### Update and remove

Neither has been tried with this plugin. Both are Hermes' own
commands, run on the server:

```bash
hermes plugins update onsite
```

To remove the plugin, hand the terminal back to Hermes first, so
that no session points at a backend that is gone:

```bash
hermes config set terminal.backend local
```

```bash
hermes plugins remove onsite
```

### To work on the plugin itself

Clone the repository on the server and link the one folder into a
profile:

```bash
git clone https://github.com/saxby-tools/hermes-onsite.git
```

```bash
mkdir -p "$(dirname "$(hermes config path)")/plugins"
```

```bash
ln -s "$PWD/hermes-onsite/onsite" "$(dirname "$(hermes config path)")/plugins/onsite"
```

```bash
hermes plugins enable onsite
```

## Set up

There are two ways. In Hermes Desktop it is one page and needs no
shell on the host. On the host it is five commands.

### Set up in the desktop app

This is the way for someone who cannot log in to the host, such as a
person on a team whose Hermes is run for them. The plugin must be
installed and enabled first, by whoever runs the host.

1. Open Settings, then Plugins, then **Onsite**. With more than one
   profile, pick yours in the "Applies to" row.
2. Click **Add a machine**. Give it a name, the address the host
   reaches it at, and the account to log in as.
3. If the host has no key your computer accepts, click **Make a key
   on the server**. The host makes a key pair in its own files. The
   private half never leaves it. The page shows the public half.
4. Add the public half to the account you named, on your own
   computer. It is one line in a terminal there. The page's "Show
   me the steps" opens it:
   [Give the server a key](docs/guide.md#give-the-server-a-key).
5. Click **Test connection**. It should read "Connected".
6. Click **Save**.

Saving the first machine does two more things, and the page says so:

- It adds the host itself as a second machine, named `server`, and
  makes that the default. So a session in a folder that belongs to
  no machine keeps running on the host, as it did before. Tick
  "Make it the default" on your own machine if you want otherwise.
- It turns onsite on for the profile, which is step 2 below. It
  does that only if the profile still has Hermes' own terminal
  backend. If someone chose another, such as `docker`, it is left
  alone, and the page has a "Turn on" button that says what it
  would replace. "Turn off" gives back what was there.

A made key is a file under `plugin-data/onsite/keys/` in the
profile's Hermes home, named for the machine. Removing the machine
on the page deletes it. The entry you added on your computer ends in
`onsite-` and the machine's name; delete it too when you no longer
want the host to log in.

The plugin holds no command that adds a key anywhere, and it never
writes to a target's keys. Hermes scans a plugin before it installs
it and refuses one that carries such a command, with no override.
That is why the line is in the guide and not on the page.

The Run button in the app needs no set-up. Step 3 below is only for
`/run` typed by hand.

<!-- onsite:notice {"kind": "untested"} -->

This page has been walked in the real app, version 0.23.2, on a
test rig: a blank profile on Hermes' own Docker image, a container
standing in for the laptop, and the guide's Linux line run by hand
in that container. The guide's Mac line has not been run. It has not been walked by a person on their own computer,
and not on Hermes Desktop 0.23.4. The profile row uses the app's own
door to its server, which is not part of the plugin SDK. If a later
app takes that door away, the row gives way to a line that names the
profile the page edits.

<!-- /onsite:notice -->

### Set up on the host

Five steps.

**1. Name your targets.** This is a dry run that prints the
settings:

```bash
hermes onsite init --ssh laptop=you@laptop.example --local mac
```

Add `--apply` to write them. With no flags, on a terminal, it asks
instead.

- `--ssh NAME=USER@HOST` names a machine the host reaches over SSH.
  `USER@HOST` is what you would type after `ssh` on the host. Add
  `:PORT` for a port other than 22. `--key NAME=FILE` and
  `--known-hosts NAME=FILE` name a key file and a known-hosts file
  for one target, when your SSH setup does not already.
- `--local NAME` names the host itself. With one such target, it is
  the default: the target used when no folder rule matches. With
  none or more than one, or to pick another, add `--default NAME`.
- It writes the whole list each time. A target left out is removed,
  and so is any setting it has no flag for, such as `screen`. Use
  it for the first set-up. After that, change one target in
  `config.yaml` or on the Onsite page in the desktop app's Settings.

Two more flags say which folders belong to a target. Most set-ups
need neither, because the host mounts each target's disk and a
session opened there runs on that target. See
[A target's files on the host](#a-targets-files-on-the-host).

- `--prefix NAME=/PATH` is for a folder with the same path on the
  host and the target. A session opened under it runs on that
  target.
- `--map NAME=/HOST/PATH=/TARGET/PATH` is for a folder both machines
  share under different paths, such as a network mount.

**2. Select the backend.** This is what "Turn on" does on the Onsite
page in the desktop app. It applies to sessions started after the
change:

```bash
hermes config set terminal.backend onsite
```

**3. Check it.**

```bash
hermes onsite status
```

The list at the end should read `up` for each target, and `*` marks
the default. The lines above it say where a session started in the
folder you are standing in would run, and why. `DOWN` is followed by
SSH's own reason. Fix that first: the `ssh` check under
[Requirements](#requirements) must pass. If step 2 was missed, the
first line says onsite is set up but turned off.

**4. Try it.** The laptop must read `up` in step 3. Open a folder
that is on the laptop. Use one that exists there:

```bash
hermes onsite open laptop:~/work/site
```

It mounts the laptop's disk on the host and prints where that folder
is. Go to the folder, start `hermes` there and ask it to run
`uname -n`. It prints the laptop's name, and `/onsite` says
`laptop`. If it prints the host's name, the session was started
before step 2, or in another folder. On a Linux host the command may
say that `sshfs` is missing, with the line that installs it. In
Hermes Desktop the pane does the same with a click. The
[guide](docs/guide.md) shows it.

After the first three steps, `config.yaml` holds these keys. The
order may differ, and Hermes keeps others of its own beside them:

```yaml
terminal:
  backend: onsite

plugins:
  enabled:
    - onsite
  entries:
    onsite:
      settings:
        default: mac
        targets:
          laptop:
            kind: ssh
            user: you
            host: laptop.example
          mac:
            kind: local
```

### Target settings

| Key | For | Meaning |
| --- | --- | --- |
| `kind` | all | `ssh` or `local`. |
| `host`, `user` | ssh | Where to log in, and as whom. |
| `port` | ssh | Default 22. |
| `key` | ssh | A private key file. Default: your SSH setup decides. |
| `known_hosts` | ssh | A known-hosts file for this target alone. |
| `prefixes` | all | Sessions opened under these folders go to this target. |
| `path_map` | all | A folder on the host, and the same folder on the target. |
| `path` | ssh | `interactive` (default) or `none`. See below. |
| `inhibit_sleep` | ssh | Default true. See below. |
| `connect_timeout` | ssh | Seconds. Default 3. |
| `mount` | ssh | The folder on the host where the target's disk is mounted. Default: `~/.local/share/onsite/mount/<profile>/<name>` in the home folder of the account Hermes runs as. A place inside the Hermes home is refused. See [A target's files on the host](#a-targets-files-on-the-host). |
| `start` | ssh | The folder on the target a new session opens in. A full path. Default: the folder a login there lands in, your home folder. |
| `screen` | ssh | How its screen is reached: `auto` (default), `driver` or `sharing`. See [Screen control](#screen-control-on-a-target). |
| `screen_port` | ssh | The port its screen sharing listens on. Default 5900. |

**`path_map`** is for when the two machines name one folder
differently. A host that mounts your laptop's `~/Development` at
`/Users/you/Development` needs a map. It both routes the session and
translates the folder. `hermes onsite init` writes one with
`--map laptop=/Users/you/Development=/home/you/Development`:

```yaml
laptop:
  kind: ssh
  user: you
  host: laptop.example
  path_map:
    /Users/you/Development: /home/you/Development
```

**`path: interactive`** reads PATH once per connection from an
interactive shell on the target. A plain SSH shell skips
`.zshrc` and `.bashrc`, where many people build PATH, so tools such
as `node` would otherwise be missing.

**`inhibit_sleep`** holds a sleep inhibitor on the target while a
command runs. It uses `systemd-inhibit` or `caffeinate` when the
target has one and allows it. It is never held between commands.

On a `systemd` laptop, expect less than the name promises. An SSH
login is refused a blocking lock and gets a delay lock, which holds
sleep off for five seconds by default (`InhibitDelayMaxSec` in
`logind.conf`). That covers a short write. A long one can still be
cut by a closing lid.

### A target's files on the host

Hermes only runs a session in a folder the host can see, and the
desktop app's folder picker and file tree read the host's disk. So
the host mounts each SSH target's whole disk in a folder of its own.
You see the target's real files there. Nothing is copied, and a file
saved there is saved on the target.

Open a session in a folder under the mount and it runs in the real
folder on the target. There is no set-up. In Hermes Desktop, the
pane has two buttons under each machine. "New session" starts in the
machine's start folder. "Open project" lists the machine's folders,
and opens the one you pick as a project. From a terminal:

```bash
hermes onsite open laptop:~/work/site
```

It prints where that folder is on the host. Start `hermes` there.
With a name alone, `hermes onsite open laptop`, it is the target's
start folder.

**Where it is mounted.** On the host, at
`~/.local/share/onsite/mount/<profile>/<target>`. That is the
standard folder for a program's own data, in the home folder of the
account Hermes runs as. Nothing is added to the top of that home
folder. `<profile>` is the name of the profile's folder, and
`hermes` for the default one. The target's root is the top of the
mount, so `/home/you/work` on the laptop is
`.../mount/<profile>/laptop/home/you/work` on the host. To mount it
somewhere else, add
`--mount laptop=/Users/you/Mounts/laptop` to the `init` command, or
set `mount` in the target's settings. On a macOS host the folder
above it, here `Mounts`, must be one that only your account can
open. The plugin makes it that way when it is not there yet. It
never changes a folder that is.

The mounts are kept out of the Hermes home on purpose. Deleting a
profile deletes everything under its folder, and that would reach
through a mount into the target's own files. So onsite refuses to
mount anywhere inside the Hermes home, at the default place or at
one you name. The Hermes home is the folder that holds every
profile, `~/.hermes` on most set-ups. For the same reason,
do not name a mount place in a folder that gets emptied, such as a
cache or a temporary folder, or inside a git repository. Take a
mount down with `hermes onsite mount --stop` before you delete the
folder it is in.

**When there is no default place.** On some set-ups the home folder
of the account Hermes runs as is inside the Hermes home. Hermes'
own Docker image is one. Its home folder is `/opt/data`, which is
the Hermes home, and a named profile gets a home folder inside its
own profile folder. The default place would then be inside the
Hermes home. onsite does not use it and does not guess another. The
mount fails, and the message names both folders. Make a folder
outside the Hermes home that the account Hermes runs as can write
to, such as `/mnt/onsite`, and name a place in it with `--mount` or
the `mount` setting: `/mnt/onsite/laptop`. In the desktop app that
is the field "Folder on the server for its files" on the Machines
page. If an older version of onsite left a mount inside the Hermes
home, the same check takes it down.

**Hermes in Docker.** Hermes' own image needs five things before a
target's files show in the desktop app and can be edited. They were
worked out on a
test rig built from `nousresearch/hermes-agent:v0.23.2`, not on
anybody's real server.

1. **`sshfs` in the image.** It is not there. Build your own image
   on top of Hermes' and add it: `apt-get install -y sshfs`.
2. **The FUSE device.** The rig starts the container with
   `--device /dev/fuse --cap-add SYS_ADMIN --security-opt
   apparmor=unconfined`. Hermes does not run as root in the image,
   so the rig also runs `chmod 0666 /dev/fuse` as root when the
   container starts.
3. **A place for the mounts**, outside `/opt/data` and owned by the
   account Hermes runs as, as said above. Name it in each target's
   `mount`.
4. **`HERMES_DASHBOARD_FILES_ROOT=/mnt/onsite`** in the container's
   environment. In this image Hermes lets the desktop app read files
   under `/opt/data` and nowhere else. Without the setting a session
   on a target still works, and its commands and file tools run on
   the target, but the app's file tree reads "Path is outside the
   managed read boundary". With it, the app reads the mounts and
   nothing else, so a session on the server itself has no file tree.
   The setting is Hermes' own, and Hermes' docs do not list it.
5. **A wider write guard.** The image sets
   `HERMES_WRITE_SAFE_ROOT=/opt/data`, and Hermes' file tools then
   refuse to write anywhere else, on a target too. The agent is told
   "Write denied". Commands in the terminal are not held back. Add
   the folders you work in on the target, named as they are there,
   after a colon: `HERMES_WRITE_SAFE_ROOT=/opt/data:/home/you`.

**Where a new session starts.** In the folder a login on the target
lands in, which is your home folder there. The plugin asks the
target for it. To start somewhere else, add
`--start laptop=/home/you/work` to the `init` command, or set
`start` in the target's settings.

**The target as a project.** The first time you press "New session"
for a target, the plugin also files that start folder under the
app's own Projects, named after the target. From then on you can
pick `laptop` in the app's project list and start a chat there the
app's own way. That matters in one case. Hermes Desktop hides
"Change working directory" on a saved chat when the server is not
the app's main connection, and its "Open folder" picker starts in
the server's home folder, a long way from the mount. A new chat
started from the project has the folder menu, and its picker opens
on the target's files. A folder that already has a project keeps
that project and its name. Seen once in the real app, with a
project made by hand.

**Any folder as a project.** "Open project" under a machine does
for a folder on that machine what the app's "Open folder as project"
does for one on the server. It opens a tree of the machine's folders
under the bar, starting where a new session would. Click a folder to
pick it and open it in place. Click it again to close it. The arrow
above the tree puts the folder above on top. The line under the tree
names the folder picked, and "Open as project" opens it. The plugin
then asks Hermes for a project named after the folder and starts a
session in it. The tree shows each path as it is on the machine, not
as the server mounted it. It is read through the mount, so it shows
what the app's file tree will show. Folders whose names start with a
dot are left out until you click the eye above the tree. A folder
with more than 500 folders in it is cut short.

The plugin draws the tree itself because the app gives a plugin no
way to open its own picker, and does not lend a plugin its Files
pane. That is the one place the plugin draws folders of its own. It
is made of the Files pane's parts: the app's icon component, its
class names and its colours. So it follows the app's theme, and a
row in it measures the same as a row in the Files pane. It picks a
folder and does nothing else.

**When it is mounted.** The first time something asks: the pane
opening, `hermes onsite open`, or the chip's check for a session
that is already in a mounted folder. It then stays until the host
restarts, and comes back the same way. To mount every SSH target, or
one, by hand:

```bash
hermes onsite mount
```

```bash
hermes onsite mount laptop
```

To take one down. Nothing on the target changes:

```bash
hermes onsite mount laptop --stop
```

**What the host needs.** It depends on the host's system.

- **macOS: nothing.** macOS can mount a network disk for a normal
  user. The plugin runs a small file server for it, a helper process
  per target that listens only on the host's own loopback address,
  and reads the target's files over SSH's file transfer, SFTP.
- **Linux: `sshfs`.** Linux has no such door without root, so the
  host needs the `sshfs` program. When it is missing, the error
  names the line to run for your distribution. The plugin never runs
  it for you:

  | Distribution | Run on the host |
  | --- | --- |
  | Debian, Ubuntu | `sudo apt install sshfs` |
  | Fedora, RHEL, CentOS | `sudo dnf install fuse-sshfs` |
  | Arch | `sudo pacman -S sshfs` |
  | Alpine | `sudo apk add sshfs` |
  | openSUSE | `sudo zypper install sshfs` |
  | NixOS | `nix-env -iA nixos.sshfs` |

**When the target is away.** On a macOS host the mount stays, and
reading it fails within a few seconds, not forever. On a Linux host
the mount lets go about twelve seconds after the target stops
answering. The folder is then empty and reads fail at once, so a
sleeping laptop cannot hold Hermes up. Either way it works again by
itself once the target is back: within seconds while the desktop app
is in view, and otherwise at the session's next command or file
edit.

<!-- onsite:notice {"kind": "untested"} -->

The macOS route runs on one real host against one real Linux laptop.
The Linux route has run in a container only, never on a real Linux
server. The Linux route has been used from the real desktop app, on
a test rig: the file tree, a target frozen in mid-session and its
return. The macOS route has been seen there once, by one person.

<!-- /onsite:notice -->

### MCP servers on a target

An MCP server can run on a target, so its tools act there. Hermes
starts a local MCP server by running a command, and that command can
be `ssh`. This shows the call. To add the server, put `--apply`
before the `--`:

```bash
hermes onsite mcp laptop files -- npx -y @modelcontextprotocol/server-filesystem /home/you
```

The server is named for its target, here `laptop_files`, and Hermes
lists its tools as `mcp__laptop_files__...`. To Hermes it is an
ordinary MCP server, so its own approval prompts apply. No tool call
is rerouted.

Hermes loads MCP servers for a whole profile, so every session sees
these tools. The plugin refuses one in a session that runs on another
machine, and tells the agent to say so. A session never acts on a
second machine by itself.

### Screen control on a target

Hermes' `computer_use` tool can act on a target's screen. It follows
the session: a session on the host keeps the host's screen, and a
session on a target gets that target's.

There are two ways to a target's screen.

| Route | Needs on the target | What Hermes gets |
| --- | --- | --- |
| Hermes' driver | Hermes' own screen driver, installed by you | Windows and buttons by name, and a check that a click landed |
| Screen sharing | The screen sharing the machine already has | Pixels only. Hermes clicks by position and looks again to see what happened |

A target is left on `screen: auto`. It uses the driver when the
target has one, and screen sharing when not. Set `screen: driver` or
`screen: sharing` to choose. The plugin never installs anything on a
target. This checks a target, names the route it would use and says
what is missing:

```bash
hermes onsite screen laptop
```

**Hermes' driver.** The driver is a program named `cua-driver`. It
runs on the target and talks to Hermes over the SSH link. You
install it there yourself. If the target has a Hermes of its own,
`hermes computer-use install` on the target does it. If not, install
`cua-driver` the way its own project describes.

**Screen sharing.** Turn on the target's screen sharing so that it
listens only on the target itself, at `127.0.0.1`. The plugin reaches
it through SSH, so nothing is opened in a firewall and SSH stays the
lock. The target's SSH server has to allow forwarding, which it does
unless someone turned it off. Screen sharing here means VNC:

- On Linux with X11, `x11vnc -localhost -nopw -forever -shared`
  shares the desktop you are logged in to.
- On a Mac, turn on Screen Sharing, then "VNC viewers may control
  screen with password" in its settings. A Mac always asks for that
  password. How to keep a Mac's Screen Sharing to `127.0.0.1` alone
  has not been worked out here.
- GNOME's own sharing on Wayland speaks RDP, not VNC. It is not
  covered.

A VNC password never goes in the settings. Put it in the profile's
`.env` file, under the one name the plugin declares. `hermes config
env-path` prints where that file is:

```text
ONSITE_SCREEN_PASSWORD=...
```

Hermes hands it to the plugin for that profile only. It is used for
any target whose screen sharing asks for a password, so targets that
need different passwords are not covered yet. To pin a target to
screen sharing:

```yaml
laptop:
  kind: ssh
  host: laptop.example
  user: you
  screen: sharing
```

**Turn it on.** Link the screen backend into place and select it.
The first command is a dry run. Add `--apply` to make the link:

```bash
hermes onsite screen-install
```

```bash
hermes config set computer_use.backend onsite-screen
```

Hermes' own approval prompt and hard blocks still stand in front of
every click and keystroke, on both routes. The prompt does not name
the machine, so check the status chip or `/onsite` when it matters.
Over screen sharing, the key combinations Hermes hard-blocks are
checked a second time by the plugin, because several key names are
one key there.

This is new and narrowly tested. The driver has run on a Linux X11
desktop in the test rig, with Hermes' pinned version. Screen sharing
has run against `x11vnc` in the same rig, with and without a
password. Neither has been tried on a Mac. See
[What is tested](#what-is-tested).

## Use

| What | CLI and TUI | Hermes Desktop |
| --- | --- | --- |
| See where tools run | `/onsite`, or `hermes onsite status` | A chip on the right of the status bar. |
| Move this session | `/onsite <target>`, back with `/onsite auto`. The agent is told with your next message. | Same, typed in the chat. |
| Approve a risky command | Hermes' own prompt | Hermes' own prompt. |
| Finish a command that asks you for something | Not here. The agent gives you the command to run yourself | A card above the message box. |
| Open a folder on a machine | `hermes onsite open laptop:~/work`, then start `hermes` in the folder it prints | "Open project" under the machine in the pane, then pick the folder. "New session" opens its start folder. |
| Add or change a machine | Edit `config.yaml`. `hermes onsite init` is for the first set-up: it rewrites the whole list | Settings, Plugins, Onsite, then Machines. |
| Test a machine | `hermes onsite status` | "Test connection" in the machine's form. |

### When a command needs you

Some commands stop and ask for something only you have: a login, a
token, a passphrase, a one-time code. The agent has no way to answer,
so it has a tool, `your_turn`, that hands the command to you.

In Hermes Desktop a card opens above the message box with the exact
command, the computer and the folder. Nothing runs until you press
Start. You type your answer in the card, and it is hidden when the
command asks for a secret. When the command is over, Continue gives
the agent the exit code. It sees what was printed only if you tick
"Show the agent what it printed". Skip and Stop are there too.

The agent waits for about six minutes. If you take longer, the card
stays, and Continue tells the agent with a message from you.

What you type goes through the server to the computer, the same way a
password typed into Hermes' own `sudo` question does. onsite does not
save it or log it. The agent is never given it, unless the command
prints it and you tick the box.

A plain `sudo` command needs no card. Hermes asks for that password
itself. A script that runs `sudo` on the inside does need one.

## When a target is down

- A tool call returns an error that names the target, within about
  three seconds. No command is sent. The chip's own check allows one
  second more, so its hover text reads "no answer in 4s".
- Later calls fail at once for ten seconds, then one call checks
  again. Service resumes by itself when the target is back.
- A link lost while a command is running is reported as "no exit
  status". The command may have run. It is never retried, because a
  retry could repeat a write.

The agent is told the same thing in plain words, and told not to work
around it.

## What it touches

Read this before you install it. It is the full list, as far as the
code has been read for it.

**On a target.** It runs shell commands and reads and writes files
there, as the account you named, with everything that account may do.
The commands and edits are the ones the agent asks for. Hermes'
approval prompt is the only gate.

The plugin also runs a few commands of its own there. Each time a
session's environment is built, and each time an MCP server starts
there, it starts your interactive shell once to read PATH. It also
tries the sleep lock then. Hermes rebuilds an environment that has
sat unused for a few minutes. While a command runs it may hold that lock
(`systemd-inhibit` or `caffeinate`). To see whether a target is up it
logs in and runs `true`. To check a screen it reads the environment
of your own desktop processes and asks its screen sharing to answer.

For the mount, it keeps one link open to the target's SFTP server,
the file transfer its SSH server already has. Through it, anything
on the host that reads or writes under the mount reads or writes the
target's real files, as your account there: the desktop app's file
tree and folder picker, Hermes, and any program you point at that
folder. On a macOS host it refuses to write the files macOS leaves
on every disk it looks at, such as `.DS_Store` and names that start
with `._`.

With screen control on, it starts Hermes' screen driver there, or
connects to the screen sharing the target already runs. Either can
see the screen and send clicks and keys.

It installs nothing on a target. It does not copy Hermes'
credentials, skills or cache there, which Hermes' own SSH backend
does. Hermes' SSH code, which the plugin reuses, writes one small
file to the target's `/tmp` each time it builds a session's
environment, named `hermes-snap-` and an id. It holds your shell's
exported variables, functions and aliases, and only your account can
read it. Hermes leaves these files behind. The plugin removes each
one when its environment is closed. If Hermes is stopped without
closing it, or the target is down at that moment, the file stays
until the target's temp folder is next cleared.

**On the host.** It starts `ssh` processes: one kept open per target
while sessions use it, one per mounted target, one for each MCP
server you add, and one per session that uses a target's screen.
Short ones come and go: a check that a target is up, a screen check.

It mounts each SSH target's disk in a folder on the host. On macOS
that is a helper process per target, `mountd.py` from the plugin's
own folder, which keeps running after the command that started it.
The helper is a file server that listens on `127.0.0.1` only, on a
port the system picks. It hands the disk out once, to the host's own
`mount_nfs`, under a name made of random characters. It answers
whoever can reach the mount as your account on the target, so the
folder that holds the mounts is closed to every account but yours,
and a mount place that others can reach is refused. On Linux it
runs `sshfs` instead, which is its own process. Either stays until
`hermes onsite mount --stop` or a restart of the host. With Hermes
Desktop open and in view, the chip asks for the state every five
seconds and after each tool call. Each time, the plugin logs in to
the session's target to see that it is up. While the pane is open it
logs in to every SSH target, to draw the list.

It files each target's host key on first contact: in your
`known_hosts`, or in the file a target's `known_hosts` setting
names. It writes a few small files under `plugin-data/onsite/` in
the profile's Hermes home: which target each session is pinned to,
each session's folder, and the commands it has handed to you. One
small state file per mount is there too, in `mount-state/`. A key
you ask for on the Onsite page is in `keys/` there, two files to a
machine, and the private one can be read by Hermes' account alone.
"Turn on" and a first machine saved on that page write
`terminal.backend`, through the function behind `hermes config
set`. The backend that was there is kept in `backend.json`, so "Turn
off" can give it back. The
mounts themselves are in `~/.local/share/onsite/mount/`, or where
you name. "New session" adds one entry to the profile's list of
Projects for each target, through Hermes' own `projects.create`.
"Open project" adds one for each folder you open with it.
`hermes onsite screen-install
--apply` makes one link, `plugins/onsite-screen`, in the profile's
Hermes home. `hermes onsite mcp --apply` adds an MCP server to the
profile with Hermes' own `hermes mcp add`.

**Your keys.** It uses the `ssh` program and whatever keys your SSH
setup offers. It never reads, copies or stores a key. A VNC password,
when a target's screen sharing asks for one, is `ONSITE_SCREEN_PASSWORD`
from the profile's own secrets. The plugin asks Hermes for it each
time a link opens and never writes it down.

**The network.** It opens SSH connections to the targets you name.
The macOS file server is reachable from the host itself and from
nowhere else. It sends no telemetry and calls no other service.
It does not update itself.

**Inside Hermes.** It registers a terminal backend, one tool
(`your_turn`), three hooks, one slash command, one CLI command
and one section of the system prompt. The section tells the agent
which machine the session runs on. One hook runs before each tool
call. It can refuse an MCP tool that belongs to another machine; it
never approves anything. The other runs before each turn. After
`/onsite` moves a session, it adds one note to your next message
that tells the agent which machine its tools now run on. The third
notes which chats belong to a subagent, because nobody would see a
card there. The plugin serves 16 routes to the desktop
app under `/api/plugins/onsite/`. Two write the plugin's own
settings, one names the profile's terminal backend and one makes a
key on the server. Two mount a target's disk, and one of those lists
the folders in a folder there. Seven are for the card: one lists the
commands handed to you, one starts the command you pressed Start on,
and one passes it what you type. The desktop half adds a status chip,
a pane, a card above the message box and one settings page. If the
agent has stopped waiting, Continue sends it a message as you. Once linked and selected, the
screen backend is one more thing Hermes loads.

**Private Hermes code.** It imports Hermes modules that are not
plugin API, to reuse Hermes' own SSH, local and screen code. They are
listed in `onsite/compat.py` and `onsite/screenbackend.py`. A Hermes
release can
move them, which is why `requires_hermes` has an upper bound.

## Hermes 1.0

Hermes 1.0 came out on Dec. 8, 2026. onsite loads on it from this
build on. Hermes 1.0 skips an older copy of onsite, and a profile
set to the `onsite` backend is then left with no terminal. So
update onsite first, then Hermes:

```bash
hermes plugins update onsite
```

<!-- onsite:notice {"kind": "untested"} -->

What was run on Hermes 1.0.4, on Dec. 14, 2026: phases 1 to 3 of
the test rig, 69 checks, on Hermes' own Docker image against a
container that stands in for the laptop. And in the real desktop
app, version 1.0.4 built from source, with a scripted model: the
chip, the pane, "New session", "Open project", the file tree, a run
card and its Run button, Hermes' approval prompt, the settings page
and both install options. Phase 4, the two screen phases, a real
model and a person's own install have not been run on 1.0.

<!-- /onsite:notice -->

### Hermes 1.0 can reach your computer by itself

Hermes 1.0 has its own way to let an agent on a server work on your
computer. The desktop app on that computer runs the agent's
commands. It needs no SSH and no set-up. If that is all you want,
you may not need onsite.

This table is from a reading of Hermes 1.0.4's source, not from
use.

| | Hermes 1.0, built in | onsite |
| --- | --- | --- |
| How the server reaches your computer | Through the desktop app, which has to be open there | Over SSH. No app has to be open |
| Clients | The desktop app | The desktop app, the CLI, the TUI and editors over ACP |
| Where a chat starts | Your home folder | The project folder you open |
| Your computer's files in the app's file tree | No | Yes |
| More than one computer, picked by folder | One for each chat | Yes |
| A card for a command that asks you for something | No | Yes |
| MCP servers on your computer | No | Yes |

Both can be on at once, and Hermes turns its own on for each agent
by default. They were run in one chat once, on the test rig with a
scripted model. A call marked for "your computer" ran on the
computer the app was on, in the home folder. The plain calls ran on
the laptop through onsite, in the project folder. What a real model
does when it is offered both ways to one computer is not known.

## Limits

Read these before trusting it with real work.

- **No sandbox.** An SSH target can do anything its user can.
  Hermes' approval prompts are the only gate. Keep them on.
- **Private Hermes APIs.** The plugin reuses Hermes' own local, SSH
  and screen-driver code, which is not public plugin API. Those
  imports are in `compat.py` and `screenbackend.py`. It has been run
  on Hermes 0.23.2 and 1.0.4, and `requires_hermes` stops it loading
  at 1.1.
- **"New session" on a named profile widens the session list.** On
  any profile but the default, the button turns on the app's "All
  profiles" view. Without it, Hermes Desktop 0.23.2 leaves the file
  tree loading forever from the second session in a folder on. Click
  the profile again to see its sessions alone. That puts you on a new
  chat; the session you made stays in the list.
- **Editors over ACP.** Hermes previews an edit by reading the file
  on the host. In an editor such as Zed, `patch` only works where the
  same path exists on both machines, as in a shared folder.
  `write_file` and the terminal work everywhere.
- **The folder must exist on the host.** Hermes will not run a turn
  in a folder the host cannot see, and the desktop app's folder
  picker and file tree read the host's disk. So the plugin mounts
  each SSH target's disk on the host. A host that cannot mount, such
  as a Linux server without `sshfs`, gets an error with the fix and
  no second way in.
- **A mount is a network disk.** Each file read crosses the network.
  On one home network a save took about 0.2 seconds, and so did
  `git status` in one repository. A program on the host that
  walks a big folder through the mount will be slow. Hermes' own
  commands do not go through it. They run on the target.
- **No file locks through the mount.** Two programs that lock one
  file, one on the host and one on the target, do not see each
  other's lock.
- **A sleeping target stops the work.** Reads through its mount fail
  in a few seconds and tool calls say the target is down. That is
  meant. Nothing moves to another machine.
- **Linux and macOS servers only.** The plugin refuses to load on a
  Windows server. On a Linux server the mount has run in a container
  and nowhere else.
- **The Bots tab in Hermes Desktop 0.23.** The app sends the chip's
  requests to its active profile, which is set in the Sessions tab.
  With a bot's chat open in the Bots tab, the chip can describe a
  different profile. It names the one it asked.
- **Before the first message,** `/onsite` cannot know a session's
  folder and says so.
- **Screen sharing sees pixels.** On that route Hermes cannot name a
  button, list windows or check that a click did what was meant. It
  clicks by position and looks again. The driver route is the better
  one where you can install it.
- **A VNC password is weak.** It is cut to eight characters and
  protected by a cipher broken long ago. That is the protocol, not
  the plugin. Keep screen sharing on the target's loopback address,
  where only SSH can reach it.
- **One slow case.** A target that freezes in the few seconds before
  a call can take about seven seconds to report, not three.
- **Host-only guards.** Hermes guards keyed on the backend name
  `local`, such as the self-repo guard, do not run for a `local`
  target here.
- **Lost on SSH targets.** LSP diagnostics and host-side search
  speedups. `/rollback` checkpoints run on the host and do not cover
  a remote target.

[DECISIONS.md](DECISIONS.md) has the reason for each.

## What is tested

| Phase | What | Checks | Result |
| --- | --- | --- | --- |
| 1 | Routing, file tools, approvals | 18 | Pass |
| 2 | A stopped, a frozen and a returning target | 20 | Pass |
| 3 | `/onsite`, `your_turn` outside the app, `hermes onsite status` and `init`, CLI and TUI | 28 | Pass |
| 4 | Routes for status, machines and a mounted disk; desktop plugin logic | 17 | Pass |
| Share | A target's screen through screen sharing, with no Hermes session: link, pixels, typing, a drag, each button | 8 | Pass |
| Screen | A target's screen through a Hermes session and its approval prompt: look, deny, approve | 10 | Pass, by Hermes' driver and again by screen sharing |
| 5 | A person at the real clients | 0 | Not run |

Phases 1 to 4 last ran on Dec. 15, inside Hermes' own images of
1.0.4 and 0.23.2, against a container that stands in for the laptop.
Two of phase 4's checks run the desktop tests, which need React. The
images have none, so those ran on a Mac.

Before that day the same phases passed against a real Linux laptop
over a real network, with three more checks of the sleep lock. The
two screen phases run on a container with its own desktop. The output
of those runs is in [rig/results/](rig/results/), and the laptop's
files start with `real-`. They are older than the card, so phase 3
there still names the tool it replaced.

The card was used in the real Hermes Desktop 1.0.4 app on Dec. 15,
with a real model and a container for the laptop: a login, an
installer that runs `sudo` inside, Skip, Stop, a laptop that stopped
answering, an answer after the agent had given up, and a command on
the server itself. What was typed was looked for on the server's disk
and in the app's files, and was in neither. The login also ran
against a 0.23.2 server.

The screen phase goes through the Hermes gateway. On Nov. 27 it
passed twice on the rig's own desktop: with Hermes' driver, and for
the first time over screen sharing. Each run has ten checks. A
gateway that loaded an older copy of the plugin holds an older
screen backend until it is restarted, and the phase fails there.

One real-model command has also run from the host's copy of a shared
folder and landed on the laptop, as the laptop's user.

Hermes' own check, `hermes plugins validate`, passes on a copy
installed from GitHub. It warns that the plugin imports private
Hermes modules, which [Limits](#limits) covers.

<!-- onsite:notice {"kind": "untested"} -->

Not yet tested by anyone:

- A laptop that really sleeps or drops off the network. The rig
  fakes both by cutting a relay in front of the laptop's SSH port.
- A person approving a command a real model asked for, in the TUI,
  the desktop app and an editor. The prompt has been answered both
  ways in the real desktop app, for a command a scripted model
  asked for.
- The app's own folder picker on a mounted disk. The card, the
  "New session" and "Open project" buttons, the Onsite settings page
  and the app's file tree have been used inside the real Hermes
  Desktop app, on a test rig with a Linux server in Hermes' own
  Docker image. "Open project" and the card have not been used by a
  person on their own computer, or against a macOS server. The card
  has not been seen in the 0.23.2 app. Nothing has been tried on Hermes Desktop 0.23.4 by
  this build.
- A macOS machine as an SSH target, and `caffeinate`.
- `hermes plugins install` into a profile on a real server, and the
  desktop app's "Install from Git" with the address for both parts.
  The command has run into an empty Hermes home and into a fresh
  profile on Hermes' Docker image, and the app has installed the
  desktop part from its own address.
- Screen control on macOS, on Wayland, or on any desktop a
  person is using. It has run only against the rig's own X11
  desktop.
- Screen sharing against any server but `x11vnc`, or on a Mac.
- An MCP server on a target, beyond one test server run by hand on
  the laptop.

<!-- /onsite:notice -->

### Run the tests

Unit tests need `pytest`. Six of them also need the two packages
Hermes ships for pictures and ciphers, and are skipped without them:

```bash
uv run --no-project --with pytest --with pillow --with cryptography python -m pytest
```

The desktop tests borrow React and jsdom from a Hermes checkout:

```bash
node --test tests/desktop.test.mjs
```

The rig needs Docker and a Hermes test profile. It is a dry run
unless `--apply` is given:

```bash
python3 rig/run.py
```

```bash
python3 rig/run.py --apply
```

To test against a real machine, name it. It must take your SSH
key with no prompt. The rig writes only under
`~/.cache/onsite-rig` there and removes it at the end:

```bash
python3 rig/run.py --apply --real you@laptop.example
```

Screen control is tested on a container with a desktop nobody looks
at, Hermes' own screen driver and a VNC server. Its results start
with `desk-`. The `screen` phase goes through a Hermes session and
its approval prompt. Add `--share` to run it over screen sharing:

```bash
python3 rig/run.py --apply --desk --phase screen
```

```bash
python3 rig/run.py --apply --desk --share --phase screen
```

The `share` phase drives the same desktop with the plugin's own
code and no Hermes session, so it needs no running gateway:

```bash
python3 rig/run.py --apply --desk --phase share
```

It swaps the test profile's `config.yaml` for the run and puts it
back at the end. It never restarts the Hermes gateway.

## Layout

```text
onsite/              the plugin: all that an install puts on a host
  plugin.yaml        the manifest
  __init__.py        register(ctx)
  compat.py          what the terminal side imports from Hermes
  config.py          parse and validate the settings
  routing.py         pick a target from a folder
  runtime.py         shared state: pins, breakers, status, settings
  provider.py        the `onsite` terminal backend
  targets/           one class per kind of target: ssh, local
  health.py          probe and circuit breaker
  remote.py          SSH options, PATH, sleep inhibitor
  paths.py           tell a host folder from a target folder
  link.py            one ssh process, read and written as a pipe
  oneshot.py         run one short script on a target
  sftp.py            an SFTP client over the ssh program
  remotefs.py        a target's files, with a short memory
  nfsd.py            a small NFS server for a macOS host
  mounts.py          mount a target's disk on the host
  mountd.py          the helper process that serves one mount
  mcptools.py        MCP servers that run on a target
  screen.py          find a target's desktop, and pick a route to it
  screenbackend.py   Hermes' screen driver, run on a target
  rfb.py             the screen-sharing (VNC) protocol
  screenshare.py     clicks, keys and pictures over screen sharing
  sharebackend.py    Hermes' screen tool, through screen sharing
  onsite-screen/     the folder Hermes finds the screen backend by
  exits.py           the four ways a command can end
  hooks.py           file tools on the right folder, MCP tools on
                     the right machine, a note after a move
  moves.py           a session's move, held until its agent is told
  pins.py            the target each session is pinned to
  turns.py           the commands the agent handed to the user
  seat.py            the terminal such a command runs in
  store.py           the small files those are kept in
  commands.py        /onsite, hermes onsite
  tools.py           your_turn
  prompt.py          the per-session note in the system prompt
  messages.py        most of the text shown to a person or the model
  wizard.py          hermes onsite init
  api.py             what the desktop half is told and may change
  dashboard/         the HTTP routes Hermes mounts
  desktop/plugin.js  chip, pane, card, new session, Machines
tests/               unit tests
rig/                 the end-to-end rig and its saved results
docs/                the design page, brand files, QA journeys, drafts
site/                the site's build: Eleventy, layouts, styles
```

## License

Copyright (C) 2026 saxby-tools.

onsite is free software. You can redistribute it and modify it
under the terms of the GNU Affero General Public License as published
by the Free Software Foundation, either version 3 of the License, or
(at your option) any later version. See [LICENSE](LICENSE).

It comes with no warranty.

In short: you may use, study, change and share it. If you share a
changed copy, or run one as a service for other people, you must
offer them its source under the same license. Hermes itself is MIT
licensed, which allows a plugin under these terms.

Built by Claude Code from a brief. Every commit after the first
says so.
