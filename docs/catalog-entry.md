# Catalog entry draft

The Hermes plugin catalog takes one file in a pull request to
`NousResearch/hermes-agent`: `plugin-catalog/onsite.yaml`. This page
holds a draft of that file and the steps to submit it. Nothing here
has been filed.

Only the repository's owner, or a major contributor, may submit it.

## The entry

Three things are filled in on the day: `sha`, the commit in `image`
and the commit in each line of `screenshots`. All must be the same
full commit, because the catalog shows the README and the pictures
as they were at that commit. `sha` is 40
small hex characters and must name a commit, not a tag.

The README the catalog shows is the one in the plugin's folder,
`onsite/README.md`, because the entry has a `subdir`. That page
carries the status line and the disclosure. The repository's own
README is not shown there.

```yaml
name: onsite
title: Onsite
repo: https://github.com/saxby-tools/hermes-onsite
subdir: onsite
sha: <the 40-character commit being listed>
version: "0.1.0"
description: >-
  Open a project folder on your own computer and the Hermes that
  lives on your server works in it. Its terminal and file tools run
  on the computer the folder lives on, as you, over the SSH you
  already have. The folder you open picks
  the computer: no switch phrase, no mode. Risky commands
  stop at Hermes' own approval prompt in the app you are holding. In
  Hermes Desktop a chip names the computer in use, a pane starts a
  session on it or opens one of its folders as a project, the app's
  own file tree shows its
  real files, a command that stops to ask for a login or a token
  opens a card where you type it, and a settings page
  adds and tests computers. MCP servers
  can run on the computer too, and Hermes can see and drive its
  screen, through Hermes' own driver or the screen sharing the
  computer already has. Disclosure —
  runs model-authored shell commands and file edits on the SSH
  targets you name, with that account's full authority and no
  sandbox; Hermes' approval prompt is the only gate. Uses the system
  ssh client and the keys your SSH setup offers, and never reads or
  stores a key. Reads one optional secret through Hermes,
  ONSITE_SCREEN_PASSWORD, if a target's screen sharing asks for a VNC
  password. Mounts each target's whole disk in a folder on the
  server, so anything on the server that reads or writes under the
  mount reads or writes the target's real files as that account. On
  a macOS server it runs a helper process per target for this, a
  file server on 127.0.0.1 only that stays running until stopped or
  the server restarts; on a Linux server it runs sshfs, which the
  user installs. Keeps one ssh connection open per target in use,
  one per mounted target, one per MCP server you add and one per
  session that uses a target's
  screen. While Hermes Desktop is in view, logs in to the session's
  target every five seconds and after each tool call to see that it
  is up, and to every target while its pane is open. Files each target's host key in
  known_hosts on first contact. May hold a sleep lock on a target
  while a command runs. Hermes' own SSH code, which it reuses,
  writes a small file to the target's /tmp for each environment it
  builds, holding the shell's exported variables, functions and
  aliases; the plugin removes it when that environment is closed.
  Writes a few small state files under plugin-data/onsite. The
  mounts are in ~/.local/share/onsite/mount. A command the agent
  hands to the user runs in a terminal the server opens, only after
  the user presses Start; what the user types there passes through
  the server to the command and is not saved or logged. Serves 16
  routes to the desktop app
  under /api/plugins/onsite. Two write the plugin's own settings, one
  sets terminal.backend, one makes a key pair on the server, and two
  mount a target's disk, one of which lists a folder's folders, and
  seven serve that card. Adds a section to the system prompt that
  names the session's computer. After /onsite moves a session, adds
  one note to the user's next message to tell the agent. No
  telemetry, no other network calls, no self-update, nothing
  installed on a target.
maintainer: saxby-tools
tier: community
category: tools
requires_hermes: ">=0.23.2,<1.1"
docs_url: https://saxby-tools.github.io/hermes-onsite/
image: https://raw.githubusercontent.com/saxby-tools/hermes-onsite/<the same commit>/docs/brand/banner.png
screenshots:
  - https://raw.githubusercontent.com/saxby-tools/hermes-onsite/<the same commit>/docs/screenshots/01-session.png
  - https://raw.githubusercontent.com/saxby-tools/hermes-onsite/<the same commit>/docs/screenshots/02-files.png
  - https://raw.githubusercontent.com/saxby-tools/hermes-onsite/<the same commit>/docs/screenshots/03-approval.png
  - https://raw.githubusercontent.com/saxby-tools/hermes-onsite/<the same commit>/docs/screenshots/05-machines.png
  - https://raw.githubusercontent.com/saxby-tools/hermes-onsite/<the same commit>/docs/screenshots/06-away.png
readme: true
platforms: [linux, macos]
known_issues:
  - "Linux and macOS servers only. Hermes runs on Windows, but this plugin has never been run on a Windows server and refuses to load on one."
  - "The server has to be able to log in to the user's computer over SSH: on the same network or over a VPN. A computer behind a home router with no VPN is not reachable."
  - "Imports private Hermes modules to reuse Hermes' own SSH, local and screen-driver code: 20 in compat.py and 4 in screenbackend.py. hermes plugins validate lists them as warnings. requires_hermes has an upper bound for that reason, so the plugin stops loading at Hermes 1.1 until it has been run against it. It has been run on 0.23.2 and 1.0.4."
  - "Needs plugins.isolation in_process (the default): Hermes cannot hand a terminal environment across the plugin-host boundary."
  - "Hermes only runs a session in a folder that exists on the host, so the plugin mounts each target's disk there. A macOS server needs nothing for it. A Linux server needs the sshfs program, and the error names the install line when it is missing. The Linux mount has run in a container only, never on a real Linux server."
  - "Hermes' own Docker image is not ready for the mount as shipped. It lacks sshfs and the FUSE device, has no place for a mount outside the Hermes home, only lets the desktop app read /opt/data, and only lets file tools write there. The README lists the five things to set up, under Hermes in Docker. Tried on a test rig only."
  - "The mount is a network disk. A program on the server that walks a big folder through it is slow, and file locks do not cross it. Hermes' own commands run on the target and are not affected."
  - "Screen control needs either Hermes' screen driver installed on the target by its owner, or screen sharing (VNC) turned on there. Screen sharing sees pixels only: Hermes clicks by position and cannot name a button. Both have been tested only on a Linux X11 desktop. The approval prompt for a screen action cannot name the computer."
  - "Screen sharing borrows two packages Hermes itself ships, Pillow for the picture and cryptography for a VNC password. They are not declared as the plugin's own, and are only imported when a session uses that route."
  - "Editors over ACP: Hermes leaves the screen tool out, and patch only works where the same path exists on both computers."
  - "In Hermes Desktop 0.23's Bots tab the chip follows the app's active profile, which may not be the bot in view. It names the profile it asked."
  - "A real sleeping laptop, macOS as a target and the mobile apps have not been tested. See the repository's issues."
capabilities:
  provides_tools:
    - your_turn
  provides_hooks:
    - pre_tool_call
    - pre_llm_call
    - subagent_start
  provides_middleware: []
  requires_env: []
```

## Before it is filed

- [ ] Every box in the [QA journeys](qa.md) is ticked, or has an
      issue.
- [ ] `hermes plugins validate --install-deps <clone>/onsite` passes
      on a clean clone at the commit being listed, against the
      current Hermes release. The path is the plugin's folder, not
      the top of the clone. It passed on Nov. 24 on a copy installed
      from GitHub, with the one warning about private imports. It
      passed again on Dec. 14 on Hermes 1.0.4, on a copy installed
      from GitHub at `19cd140`, without `--install-deps`, and on
      Dec. 15 on a copy of the files. Hermes 1.0 gives two
      warnings: the private imports, and the desktop part's use of
      `window.hermesDesktop`.
      Its scanner calls the plugin safe.
- [x] The plugin has been run on the current Hermes release and
      `requires_hermes` covers it, in `plugin.yaml` and here. Done
      for v1.0.4 on Dec. 14: the range ends at 1.1. Hermes 1.0
      enforces the entry's range, so `hermes plugins install onsite`
      refuses on a release the range leaves out. Check for a newer
      release on the day.
- [x] A banner picture exists with the new name:
      `docs/brand/banner.png`, 1200 by 600, all art and no words,
      because the catalog's cards and listing page set the title
      themselves. It is in the entry as `image`. Pin it to the same
      commit as `sha`.
- [ ] Five screenshots are in `docs/screenshots/`, for `screenshots`
      and for the pull request: a session, the file tree, an
      approval, the settings page and a laptop that is away. A sixth,
      of the card, is still to be taken. They were taken in the real
      app, version 0.23.2, on a test rig: Hermes' own Docker image, a container that stands in
      for the laptop, and a scripted model in place of a real one.
      Say so in the pull request. Hermes Desktop 1.0 has a new
      look, so these five no longer show the app a reader has. They
      are to be taken again in the 1.0 app, light and dark. Pin
      each to the same commit as `sha`. The guide's pictures are
      drawings and must not be listed
      as screenshots. The animation there, `00-new-session.gif`,
      is for the site alone.
- [ ] The status line says what is true on the day, in both
      `README.md` and `onsite/README.md`. The second is the one the
      catalog shows.

## What the pull request should say

The submission guide asks the pull request to say what the plugin
does, which Hermes surfaces it uses and everything the disclosure
rule covers, with screenshots of anything that has a screen. Saying
how it differs from entries already listed is our own addition. The
catalog that ships with Hermes 1.0.4 has ten entries that run
commands or change files on a person's own computer. Six are close:

- **`hermes-remote-hands`** is the nearest. It also uses plain SSH
  and puts no program of its own on the computer. It adds six
  separate tools for one Mac, beside Hermes' own. Onsite moves
  Hermes' own terminal and file tools, and handles more than one
  computer.
- **`hyperactive`** also uses plain SSH with nothing installed. It
  adds its own set of device tools, as one part of a larger
  plugin.
- **`local-hands`** runs a small program on each computer. It dials
  a hub on the server and asks you before acting. The agent switches
  computers with a tool. Onsite runs no program of its own on your
  computer and has no second prompt.
- **`sidecar`** runs a daemon on the computer, which asks the
  person at the keyboard.
- **`hermes-teleoperator`** puts its own receiver program on each
  computer and switches a conversation between computers over SSH.
  It routes MCP tools too. Onsite adds nothing to the computer and
  picks it from the folder a session is opened in.
- **`tether`** needs Hermes on your computer, which must be a Mac or
  run Windows. You switch by saying "tether" and a name, and the
  person at that computer allows each session on its own screen.

The other four are `hermes-tenuo`, `workbench-link`,
`hermes-drawbridge` and `hostd-client`. Each runs its own program,
worker or daemon on the computer, or works through the desktop app
on one shared folder. `hermes-vnc` overlaps onsite's screen-sharing
route and nothing else.

None of the ten says it picks the computer by folder, or opens a
folder that exists only on your computer. None says it shows your
computer's files in the app's file tree, or lists run buttons
there. Several have a page or a pane in the desktop app, so a
desktop part is not a difference. Nor is "installs nothing": two
others say the same.

Hermes 1.0 can also reach the computer its desktop app runs on, by
itself. Say so in the pull request, and say what onsite adds: no
app has to be open on the computer, the CLI, the TUI and editors
work too, the folder picks the computer, and its files show in the
file tree. The README's section on Hermes 1.0 has the table.

These lines were checked on Dec. 14 against each plugin's entry in
the catalog that ships with Hermes 1.0.4. Read them against the
catalog again on the day. No entry is named `onsite` or anything
near it. `hermes-ssh` says only that it manages "SSH connections
and remote workspaces in Hermes Desktop". Read its README before
filing.

The pull request must also repeat the disclosure, and say where the
private imports are: in two files, `compat.py` and
`screenbackend.py`. The second names every member it needs and fails
with a plain message if one moves. The first fails with an import
error for the three environment classes. Its other private imports
are made when they are needed. If one of those moves, the feature
that needs it stops with a line in the log and no message to the
user.
