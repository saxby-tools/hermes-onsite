# onsite

Open a project folder on your own computer and the Hermes that lives
on your server works in it.

Hermes stays on your server. Its commands and file edits run on the
computer the folder lives on, as you, over the SSH you already have.
The folder you open picks the computer. Risky commands still stop at
Hermes' own approval prompt, in the app you are holding.

**Status: v0.1.0, a first release candidate.** It passes its test
rig against a container and a real Linux laptop. No person has yet
walked it through the real clients. It has been run on Hermes
0.23.2 and 1.0.4. Any release between them loads it but has not
been tried. Hermes 1.1 does not load it.

This folder is the plugin. It is all that an install puts on your
server. The guide, every setting and the test record are on the site
and in the repository:

- <https://saxby-tools.github.io/hermes-onsite/>
- <https://github.com/saxby-tools/hermes-onsite>

## Set up

First, the server must be able to log in to your computer over SSH
with a key and no prompt. `ssh you@laptop.example true`, run on the
server, must return at once. The server runs Linux or macOS. A Linux
server also needs the `sshfs` program. When it is missing, onsite
says so and names the line that installs it.

Then install it on the server. Until it is in the Hermes catalog,
that is:

```bash
hermes plugins install https://github.com/saxby-tools/hermes-onsite/tree/main/onsite --enable
```

Then, still on the server:

```bash
hermes onsite init --ssh laptop=you@laptop.example --local mac --apply
```

```bash
hermes config set terminal.backend onsite
```

```bash
hermes config set plugins.entries.onsite.allow_gateway_injection true
```

```bash
hermes onsite status
```

The first names your computers. `laptop` and `mac` are names you
choose, for your computer and for the server. `you@laptop.example`
is what you would type after `ssh`. Leave off `--apply` to see the
settings without writing them. The second turns onsite on for new
sessions. The third is for commands the agent proposes and waits
on: it lets `/run`, typed in the chat, hand one to the agent. The
Run button in the desktop app works without it. The fourth should
show each computer as `up`.

In Hermes Desktop the first two need no command and no way in to the
server. Open Settings, Plugins, Onsite and click "Add a machine". If
the server has no key your computer accepts, "Make a key on the
server" makes one and shows its public half, for you to add to your
own computer. "Show me the steps" opens the guide's page on it.
Saving the first machine turns onsite on.

To start work, open a folder on your computer. Use one that exists
there. From a terminal on the server, `hermes onsite open
laptop:~/work` prints a folder. Start `hermes` in it and ask it to
run `uname -n`. It should print your computer's name. In Hermes
Desktop, click the onsite chip at the bottom right. A pane opens.
Under your computer, click "Open project" and pick a folder, or "New
session" for your home folder. The app's own file tree then shows
your computer's real files.

Hermes Desktop needs the plugin's desktop part on the computer the
app runs on. In the app, open Hermes Market, then Plugins, click
"Install from Git" and paste. Before Hermes 1.0 the list is under
Capabilities, then Plugins.

```text
https://github.com/saxby-tools/hermes-onsite/tree/main/onsite/desktop
```

It is done when a chip that starts with "onsite" shows at the bottom
right of the app. If none shows, find Onsite in that list and turn
on its switch. Hermes 1.0 lists it under Installed, as
`onsite-desktop`.

## What it touches

Read this before you turn it on.

- **It runs the agent's shell commands and file edits on the
  computers you name,** as the account you named, with everything
  that account may do. There is no sandbox. Hermes' approval prompt
  is the only gate. Keep it on.
- **It uses your SSH.** It runs the `ssh` program with whatever keys
  your SSH setup offers. It never reads, copies or stores a key. It
  files each computer's host key in `known_hosts` on first contact.
- **It mounts each computer's disk on the server,** so the server
  and the desktop app see your real files. Anything on the server
  that reads or writes under the mount reads or writes your
  computer's files, as your account there. On a macOS server the
  plugin runs a helper process per computer for this: a small file
  server that listens on `127.0.0.1` only and stays running. The
  folder that holds the mounts is closed to every account but yours.
  On a Linux server it runs `sshfs`, which you install.
- **It keeps `ssh` processes open on the server:** one per computer
  in use, one per mounted computer, one per MCP server you add
  there, and one per session that
  uses a computer's screen. With Hermes Desktop in view, it also
  logs in to the session's computer every five seconds and after
  each tool call, to see that it is up, and to every computer while
  the pane is open.
- **On your computer it installs nothing.** It may hold a sleep lock
  while a command runs. It starts your interactive shell to read
  PATH each time a session's environment is built. Hermes' SSH code,
  which it reuses, writes a small file to `/tmp` there each time,
  holding your shell's exported variables, functions and aliases,
  readable by your account only. The plugin removes it when that
  environment is closed.
- **Screen control is off until you turn it on.** Then it can see a
  computer's screen and send clicks and keys, through Hermes' own
  driver or the screen sharing that computer already runs. It reads
  one optional secret through Hermes, `ONSITE_SCREEN_PASSWORD`, for
  screen sharing that asks for a VNC password.
- **On the server it writes** a few small state files under
  `plugin-data/onsite/`. The mounts are in
  `~/.local/share/onsite/mount/`, or where you name. A place inside
  the Hermes home is refused: deleting a profile there would delete
  your computer's files through the mount. Nothing is added to the
  top of your home folder, and no file is copied.
- **Inside Hermes** it adds a terminal backend, one tool, two hooks,
  two slash commands, one CLI command, a section of the system
  prompt and seven routes for the desktop app. Two routes write the
  plugin's own settings and one mounts a disk. After `/onsite` moves
  a session, it adds one note to
  your next message to tell the agent.
- **It imports private Hermes modules** to reuse Hermes' own SSH,
  local and screen-driver code. A Hermes release can move them,
  which is why it stops loading at Hermes 1.1.
- **No telemetry, no other network calls, no self-update.**

## Limits

- On your computer, Hermes can do anything your account can.
- Hermes only runs a session in a folder the server can see, so the
  plugin mounts your computer's disk there. The mount is a network
  disk: a program on the server that walks a big folder through it
  is slow. Hermes' own commands run on your computer and are not.
- Servers on Linux and macOS only. It refuses to load on a Windows
  server. The Linux mount has run in a container, never on a real
  Linux server.
- Hermes in its own Docker image needs five things set up by hand
  before your computer's files show in the app and can be edited:
  `sshfs` in the image, the FUSE device, a folder for the mounts and
  two Hermes settings. The repository's README lists them under
  "Hermes in Docker".
- When your computer sleeps, the work stops until it is back.
- A real sleeping laptop, a Mac as a target and the phone apps have
  not been tested.
- Screen control has only run on a Linux X11 desktop.

The full lists are in the repository's README, under "What it
touches", "Limits" and "What is tested".

## License

Free software under the GNU Affero General Public License, version 3
or later. See `LICENSE` in this folder. It comes with no warranty.
