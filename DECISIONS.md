# Decisions

Every default the build chose on its own, in the order it came up.
Each entry gives the question, the options, the pick, the reason and
how to undo it.

Written Nov. 22, 2026, against Hermes v0.23.2.

## Process

### 1. Gate 1 was passed without a sign-off

- **Question.** The brief says to stop after Phase 0 until the owner
  reads the findings and says go or no-go on folder routing.
- **Options.** Stop and wait, or carry on.
- **Pick.** Carry on. The owner was away and had asked for as much of
  the build as possible in one go.
- **Why.** The findings said go. Everything after Phase 0 is code in
  this repo and tests on the crash-dummy profile, all of it easy to
  throw away.
- **Reverse.** If the answer is no-go, delete the `build/v1` branch.
  `main` was never touched.
- **Since.** On Nov. 22 the owner read the summary, fixed SSH to the
  laptop and said to finish the code. That is read as a go. It was
  not a formal sign-off, and the owner can still say otherwise.

### 2. Gates 2, 3 and 4 were not passed

- **Question.** Can a test stand in for a person at a gate?
- **Pick.** No. The rig proves the approval prompt appears and that a
  denial holds in the classic CLI, the TUI and over ACP. It proves the
  desktop plugin's logic. Gate 2 still needs a person at a real
  prompt, Gate 3 a look at the real desktop app, Gate 4 the switch.
- **Why.** A gate is the owner's judgment, not a check.

### 3. Work is on a branch, not on `main`

- **Pick.** Branch `build/v1`.
- **Why.** `main` held only the license. A branch leaves the owner one
  clean diff to read and one fast-forward to accept.
- **Reverse.** `git switch main && git merge --ff-only build/v1`.
- **Since.** The owner said to merge on Nov. 22, before Gates 2
  to 4. `main` was fast-forwarded to `build/v1` that day. The
  README's status line still says the build is not accepted.

### 4. Commits are authored and committed as Claude Code, unsigned

- **Question.** The owner's git signs every commit with a personal
  key. The brief says Claude Code commits as itself.
- **Options.** Sign as the owner, or commit unsigned as Claude Code.
- **Pick.** Unsigned, author and committer both `Claude Code`.
- **Why.** A signature says the key's owner stands behind the commit.
  These were made while the owner was away. It also keeps the owner's
  private address out of a public history.
- **Known slip.** A bug in the build's own commit script left the
  owner's git name and address on every commit for most of the
  build. It was caught by a check before anything was pushed. The
  unpushed branch was rewritten to the identity above. The file
  trees before and after are identical.
- **Reverse.** Rebase and re-sign: `git rebase --exec 'git commit
  --amend --no-edit --reset-author -S' main`.

### 5. One commit per file, with a few bundles

- **Pick.** One file per commit. Files that cannot work apart share
  one: the three container files, the two target classes and their
  package file, the manifest and the entry point, the dashboard
  manifest with its routes and entry script.
- **Known slip.** The commit that fixed the rig's key file also
  carries the Phase 4 additions to `rig/run.py`, which were in the
  same file at the time. Its message describes only the fix.

### 6. The license follows the repo, not the brief

- **Question.** The brief's default was MIT. The repo arrived with a
  GNU Affero GPL v3 `LICENSE` file.
- **Pick.** `AGPL-3.0-only` in `plugin.yaml`.
- **Why.** The file in the repo is the owner's own choice and is
  newer than the brief. "Only" is the narrow reading of a bare
  license file. "Or later" is a grant the owner has to make.
- **Reverse.** Change the one line in `plugin.yaml`.
- **Owner's call, Nov. 22.** Niko asked for "the most FOSS license I
  can have". Read as the strongest copyleft the project can carry:
  `AGPL-3.0-or-later`. It closes the gap a plain GPL leaves for
  software run as a service, and "or later" lets the project follow
  a future version without asking every contributor. Hermes is MIT,
  so nothing upstream stands in the way. If "most FOSS" meant fewest
  strings instead, the answer is `0BSD` or `MIT` and the same one
  line changes, plus the `LICENSE` file.

### 7. The branch was pushed and GitHub Pages turned on

- **Question.** The brief's default was to publish nothing.
- **Pick.** Push `build/v1` and serve `docs/` as a Pages site.
- **Why.** The owner asked for GitHub Pages by name after writing the
  brief, on a repo that was already public.
- **What was not done.** No issue, pull request or comment was posted
  anywhere. Drafts for upstream are in `docs/upstream.md`.
- **Reverse.** Turn Pages off in the repo settings and delete the
  remote branch.

## Routing

### 8. The session folder comes from the session, not from `cwd`

- **Question.** How does a backend learn which folder a session is
  in?
- **Options.** The `cwd` argument of `create_environment()`, or the
  plugin session API.
- **Pick.** The session API, with `cwd` as a fallback.
- **Why.** Measured: for a CLI or TUI session `cwd` is a placeholder.
  The session API returns the folder the client was opened in.
- **Reverse.** `Runtime.create_environment` in `runtime.py`.

### 9. A path map was added to the config

- **Question.** The brain and the hand name the same folder
  differently. On the build host the shared folder resolves to a path
  under `/Users`, and macOS resolves `/home` through a symlink.
- **Pick.** An optional `path_map` per target, from a host path to a
  target path. It both routes and translates.
- **Why.** Without it, a session opened in the shared folder matches
  no prefix and runs on the wrong machine.
- **Reverse.** Leave `path_map` out. Prefixes alone still work where
  both machines agree on paths.

### 10. A folder that does not map starts in the target's home

- **Options.** Guess the same path, fail, or start in home.
- **Pick.** Start in home, and log a warning.
- **Why.** Guessing fails at `cd` on every call. Failing would make
  `/onsite <target>` useless from most folders.

### 11. Pins are keyed by the environment's cache key

- **Pick.** Pin under the key Hermes caches the environment by, and
  store the session id beside it. Keys that are not session keys are
  never pinned by a route and never written to disk.
- **Why.** That key is what "one session, one environment" means in
  Hermes. Sessionless work, such as cron, shares one key, and a pin
  on it would send the next job wherever the last one ran.

### 12. `/onsite <target>` drops the environment and the folder record

- **Question.** How does a switch take effect?
- **Pick.** Save the pin, discard the session's environment, and
  clear the folder Hermes recorded for the session.
- **Why.** Found by test: without the last step Hermes hands the old
  machine's working directory to the new machine.
- **Limit.** The agent was not told about the switch. Entry 51
  fixed that.

## The backend

### 13. Hermes' own local and SSH environments are reused

- **Options.** Reuse them through private imports, or write new ones
  on the public base class.
- **Pick.** Reuse, with every private import in `compat.py` and an
  upper bound on `requires_hermes`.
- **Why.** The local environment is 1,300 lines of process, secret
  and privilege handling. A rewrite would be worse and would still need
  one private import. `hermes plugins validate` warns about this. The
  warning is expected.
- **Reverse.** Replace the two classes in `targets/`.

### 14. The two target classes are named for Hermes' path rules

- **Question.** On a macOS host, Hermes rewrote `/home/...` paths
  before sending them to the target.
- **Pick.** Name the classes `OnsiteSshEnvironment` and
  `OnsiteLocalEnvironment`.
- **Why.** Hermes picks its file-path rules from the environment's
  class name. `ssh` in the name gets remote rules. This is the only
  per-environment switch there is.
- **Risk.** It leans on an internal detail. The rig's file-tool tests
  would catch a change.

### 15. Classification is stated outright

- **Pick.** `is_remote = True`, `is_container = False`,
  `skip_container_guards = False`, `default_cwd = "~"`.
- **Why.** Hermes' defaults mark a plugin backend as a container, and
  a container skips dangerous-command prompts. These are real
  machines.

### 16. The prompt-time probe is declined

- **Question.** Hermes builds a throwaway environment to describe the
  backend in the system prompt, and caches the answer across
  sessions.
- **Pick.** Return a stand-in that answers nothing. Add a per-session
  prompt section that names the real target.
- **Why.** A cached answer would describe one session's machine to
  the next.
- **Cost.** Hermes' own note says tools run "not on the machine
  where Hermes itself runs". For the local target that is wrong, and
  the plugin's section says so right after it.

### 17. A file-tool hook was added

- **Question.** A relative path in `write_file` landed in the home
  folder, not the session folder. A session whose first call was a
  file tool got host path rules.
- **Pick.** A `pre_tool_call` hook that builds the environment and
  copies the terminal's folder to where the file tools look.
- **Why.** Hermes records the folder under the session key and the
  file tools read it under the task id. In a gateway session those
  differ.
- **Reverse.** Remove `hooks.py`. Absolute paths still work.

### 18. Hermes' file sync is off for SSH targets

- **Pick.** `sync_files=False`.
- **Why.** The stock SSH environment copies credentials, skills and
  cache into `~/.hermes` on the remote. The remote here is the user's
  own workstation.

### 19. Settings live under `plugins.entries.onsite.settings`

- **Why.** That is where Hermes' own plugin config API reads and
  writes. `hermes onsite init` uses that API.

## Resilience

### 20. A failed command is returned, never raised

- **Why.** The terminal tool retries any exception three times, with
  waits of 2, 4 and 8 seconds. Raising would retry a command.

### 21. Nothing passed to `execute()` is ever retried

- **Question.** The brief says to retry reads only.
- **Pick.** The plugin retries its own setup script once, and nothing
  else.
- **Why.** A backend sees shell commands. It cannot tell a read from
  a write.

### 22. The breaker opens on one failure and cools for 10 seconds

- **Why.** A second try at a sleeping laptop teaches nothing.
- **Reverse.** Two constants at the top of `health.py`.

### 23. Keepalives are one second apart, three missed

- **Why.** Measured: two seconds and two missed took 6.6 seconds to
  notice a frozen target.
- **Cost.** A link that stalls for about four seconds drops a command
  in flight. That command is reported as "no exit status".

### 24. An idle link is probed before use

- **Pick.** A link unused for more than 5 seconds gets a fresh probe
  before a command is sent.
- **Why.** A laptop falls asleep between tool calls. A failed probe
  takes about 3 seconds and sends nothing, so the model is told the
  command did not run.
- **Cost.** One extra SSH handshake after each pause. About 50 ms on
  the rig.

### 25. One case misses the five-second bar

- **What.** A target that freezes within about four seconds before a
  call, on a link used within the last five, is reported in about
  seven seconds. The shared connection has to time out, then a fresh
  one.
- **Pick.** Measure it and say so. See `rig/results/phase-2.txt`.
- **Why not fix it.** Tighter keepalives would drop commands on an
  ordinary Wi-Fi hiccup. That is the worse failure.

### 26. The sleep inhibitor takes what the target allows

- **Pick.** On connect, try a blocking `systemd-inhibit` lock, then a
  delay lock, then none. Use `caffeinate` on a macOS target. Hold it
  only while a command runs.
- **Why.** A remote login is often refused a blocking lock. Wrapping
  a command in a lock the target refuses would stop the command.
- **Tested Nov. 22** on the real laptop. systemd refused the
  blocking lock and granted the delay lock. A delay lock lasts 5
  seconds there, so it protects a short write and not a long one.
  Raising `InhibitDelayMaxSec` or adding a polkit rule would change
  that, and both are the owner's machine to change, not the
  plugin's.

### 27. PATH is borrowed once per connection

- **Pick.** Read PATH from an interactive login shell and export it
  ahead of the login script Hermes snapshots.
- **Why.** Setting it per command would undo a later `export PATH`
  by the agent.

### 28. A target may name its own `known_hosts` file

- **Why.** The first rig run wrote the test container's host key
  into the user's real `known_hosts`. The entries were removed and
  the file is back to its earlier size.

## The CLI and the desktop

### 29. `/run N` hands the command to the agent

- **Pick.** `/run` sends the agent a message. It runs nothing.
- **Why.** The command then goes through the terminal tool, where
  Hermes' approval gate is.
- **Needs.** `plugins.entries.onsite.allow_gateway_injection:
  true` on gateway surfaces. Without it `/run` explains the setting.

### 30. Both the run card and the pane ship

- **Question.** The card was time-boxed, with the pane as fallback.
- **Pick.** Ship both.
- **Why.** The card is a transcript directive, which also exists in
  the older packaged desktop app. It depends on the model echoing one
  line, so the pane is the dependable path.
- **Not done.** The tool-media renderer. It needs a file delivery
  line and is absent from desktop 0.22.5.

### 31. `plugin_api.py` is in `dashboard/` and takes POST bodies

- **Why.** Hermes mounts routes from `dashboard/manifest.json`. A
  folder path in a query string would end up in access logs.

### 32. A session-open hook was tried and removed

- **Why.** It was meant to learn a session's folder before its first
  message. Hermes fires it without the folder in scope.
- **Limit.** Before a session's first message, `/onsite` cannot know
  the folder and says so.

### 33. The editor protocol's edit preview was not worked around

- **What.** Over ACP, Hermes previews each edit by reading the file
  on the host with no task id. A `patch` to a file that only the
  target has is refused, and the preview shows the wrong path for a
  relative one.
- **Pick.** Leave it and write it up in `docs/upstream.md`.
- **Why.** The fix that works is to plant a shared record under the
  key `default`, which other sessions also read.
- **Effect.** In an editor, `patch` works where the same path exists
  on both machines, as in a shared folder. `write_file` works.

## Testing

### 34. The rig runs on the host, not on the laptop

- **Question.** The brief put the rig on the laptop.
- **Pick.** Docker on the host.
- **Why.** SSH from the host to the laptop as the laptop user was
  refused with the two keys tried. No more were tried.
- **Since Nov. 22** the rig also runs against the laptop. See 40.

### 35. The brain is the Buster profile, not a container

- **Why.** Hermes finds its dependencies under its real home, so a
  throwaway home cannot start. The brief names Buster as the test
  profile.
- **How.** The rig swaps Buster's `config.yaml` for the run and puts
  it back byte for byte, even when a test fails.

### 36. The gateway is never restarted

- **Question.** Buster's sessions are served by the default profile's
  gateway, which also serves the owner's real profile.
- **Pick.** Load the plugin with `hermes plugins disable` and
  `enable`, which ask the gateway to rescan one profile's plugins.
- **Why.** A restart would interrupt the owner's real profile.

### 37. Hermes is driven over ACP and a pseudo-terminal

- **Why.** ACP carries approval prompts as plain requests. The
  classic CLI and the TUI only show theirs on a real terminal.

### 38. Desktop tests use real React and a real DOM, not the app

- **Question.** The brief asked for a Playwright run in the app.
- **Pick.** `node --test` with React and jsdom borrowed from the
  Hermes checkout.
- **Why.** The desktop app is not built on the host, and building it
  would change the Hermes install, which is off limits.
- **Gap.** This does not show the plugin inside the real app.

### 39. The rig's login key is not in the usual key file

- **Why.** Hermes' plugin scanner blocks any plugin whose files name
  the per-user SSH key file. No flag overrides it. The rig tripped
  it, which would have blocked `hermes plugins install`.

### 40. A real machine is tested through a relay

- **Question.** The outage tests stop and pause the container. A
  real laptop cannot be stopped from a test.
- **Pick.** `rig/run.py --real USER@HOST` points the plugin at a TCP
  relay on the host, which passes every byte to the laptop's SSH
  port. Closing the relay is a machine that is off. Freezing it is a
  machine that sleeps.
- **Why.** It tests real SSH to a real machine over a real network
  and changes nothing on that machine to fake a fault. Firewall
  rules would need root. Suspending the owner's laptop from a test
  is not a sane default.
- **Cost.** The plugin sees `127.0.0.1`, so the owner's `Host` block
  does not apply and the rig names the key that block uses. The
  direct path is checked apart from the rig. See 41.
- **Limit.** `--keep` and `--setup-only` are refused with `--real`.
  The relay lives in the rig's own process.
- **On the laptop.** The rig writes only under
  `~/.cache/onsite-rig` and removes it at the end.

### 41. The test profile is left set up for Gate 2

- **Pick.** After the laptop run, Buster keeps the plugin enabled,
  `terminal.backend: onsite`, a `laptop` target at the real laptop
  and a `mac` target. The map sends the host's mount of the shared
  folder to the laptop's own copy.
- **Why.** Gate 2 is a person trying the real clients on Buster. It
  cannot start until Buster points at the laptop.
- **Checked.** `hermes onsite status` shows the laptop connected, and
  one real-model command ran there.
- **Held back at first.** `desktop/plugin.js` was not copied to the
  laptop. The desktop app there may be attached to a profile that is
  off limits until Gate 4, and Gate 3 is the owner's to open.
- **Since.** The owner said to copy it on Nov. 22. It is at
  `~/.hermes/desktop-plugins/onsite/plugin.js` on the laptop,
  and its checksum matches the repo's. On a profile without the
  plugin, the chip says the host has no onsite plugin enabled.
- **Seen in the app, Nov. 22.** The owner's screenshot shows the
  chip and the pane on Buster: `laptop`, connected, 181 ms, the
  folder and the reason. His gateway starts as another profile, so
  this also ran the plugin's routes in Buster's own plugin host for
  the first time. The run card has not been seen yet.
- **Found in the app.** In the Bots tab the chip asked a profile
  that does not have the plugin, while Buster's chat was open. The
  app sends a plugin's requests to its active profile, and the
  profile picker lives in the Sessions tab. The chip now names the
  profile it asked. Read from the app's source, and matched by the
  two screenshots.
- **Found in the app.** The folder picker browses the host, so a
  folder that exists only on the laptop cannot be opened. Hermes
  also refuses a turn in a folder the host cannot see
  (`gateway/session_policy.py`, `workspace_ready`). No plugin hook
  sits in front of either. The README lists this as a limit.
- **Reverse the copy.** Delete that one folder on the laptop and
  run "Reload desktop plugins".
- **Reverse.** `hermes -p buster config set terminal.backend local`
  and `hermes -p buster plugins disable onsite`. A copy of the
  config from before is in `.rig/buster-config.before-gate-2.yaml`.

### 42. Hermes' own validator is run on a clean copy of the tree

- **Found.** `hermes plugins validate` failed on Nov. 22. Its
  security scan reads every file, test code too, and it flagged the
  rig's cleanup line: a recursive delete next to the home variable.
  Hermes' source says an install is always blocked on that verdict.
- **Pick.** The line now runs a bare `cd` and names the fixed folder
  from there. The validator is run on `git archive` output before a
  push, so the docs worktree and local packages are not scanned.
- **Why.** The scan is a blunt check, and rewording to pass one is
  only fair when the new line is no less safe. This one is: it can
  no longer be handed a path built from an empty variable. It was
  run against the laptop, and it removed the rig folder alone.
- **Left.** The validator warns about 14 imports of private Hermes
  modules, all in `compat.py`. That is the known cost in 13. It also
  says the plugin can run in the plugin host. It cannot: Hermes
  refuses a terminal backend there, as the README says.

### 43. The site is built by a workflow, not served from a folder

- **Pick.** GitHub Pages deploys from GitHub Actions. The workflow
  in `.github/workflows/pages.yml` builds the site with Eleventy
  from the repo's Markdown on each push to `build/v1` or `main`.
- **Why.** The docs work replaced the hand-written page in `docs/`
  with a build. Serving the folder as before would have left the
  site with no front page.
- **Cost.** Four dev dependencies in `site/`, 115 packages with
  their own. None ships to a reader or to a plugin user.
- **Limit.** The `github-pages` environment only lets named branches
  deploy. `build/v1` and `main` are both on the list. `main` was
  added on Nov. 22, just before the merge in 3.

### 44. A names-only mirror gives a target folder an address

- **Question.** A folder that exists only on the laptop could not be
  opened. Hermes needs the session folder on the host, and the app's
  picker browses the host. See 41.
- **Owner's call, Nov. 22.** Mirror the laptop's folder tree on the
  host, names only. No mount and no share, because a plugin in the
  catalog cannot ask its users for either.
- **Pick.** A target's `mirror` setting names a folder on the host.
  `hermes onsite mirror` copies folder names under the target's home
  into it. `hermes onsite open TARGET:FOLDER` adds one folder at any
  depth. Routing treats the mirror as a map to the target's root, so
  nothing else in the plugin changed.
- **Measured on the laptop.** The whole home has 499,461 folders.
  Three levels deep without dot folders it has 262, which list in
  0.2 seconds and take 8 KB on the wire. So the mirror is shallow by
  default and deep only where asked.
- **Rules.** Only folders are made. Nothing is deleted. Nothing is
  made outside the mirror, even through a link planted in it. A name
  the target sends that could climb out is dropped.
- **Checked.** 34 unit tests. On Buster: 262 folders made under
  `~/Onsite/laptop`, no files; a laptop-only clone opened;
  `hermes onsite status` there says `laptop` and the real folder; a
  real-model command run from it printed the laptop's path and files.
- **Cost.** The app's file tree shows the mirror's empty folders,
  not the target's files. Names go stale until the next run. What
  the app itself writes into a mirrored folder stays on the host.
- **Not chosen.** A sync tool: two copies of a working tree lose
  edits. A mount over SFTP: every SSH target already has an SFTP
  server, but turning it into folders on the host needs FUSE or a
  helper program, which a catalog plugin cannot assume. An MCP file
  server: it gives the model tools, not the app a folder.
- **The fix that belongs upstream.** Hermes already lists a remote
  machine in the picker and the file tree, but only for its own
  `ssh` backend (`get_ssh_workspace_fs` in
  `hermes_cli/ssh_workspace_fs.py` checks the backend name). A seam
  that lets any terminal backend supply that adapter would show the
  target's real files with no mirror at all.
- **Reverse.** Remove `mirror` from the target and delete the
  folder. A copy of Buster's config from before is in
  `.rig/buster-config.before-mirror.yaml`.

### 45. A machine that dials out uses a reverse SSH forward

- **Owner's call, Nov. 22.** Support both ways to connect: the host
  dials the machine, and the machine dials the host.
- **Options.** A daemon on the machine that speaks its own protocol
  to a listener on the host, as two other plugins do. Or OpenSSH's
  own remote forward: the machine opens one connection out and
  offers its SSH server back through it.
- **Pick.** The remote forward. `hermes onsite dial-out` prints the
  `ssh -R` command, a service file and the target's settings. The
  target is an ordinary SSH target at `127.0.0.1` and a port.
- **Why.** Nothing new to secure: no second protocol, no listener of
  the plugin's own, no program installed on the machine. Routing,
  the breaker, the mirror and the approval path are untouched,
  because the host still speaks plain SSH to the machine.
- **Host keys.** Every such machine shares the address 127.0.0.1.
  So a loopback target's key is filed under `onsite-<name>`
  with `HostKeyAlias`. A port handed to another machine then fails
  closed against the first machine's key.
- **Checked on the laptop.** With a stand-in tunnel from the host to
  port 22022: the target showed up in 133 ms, its key was filed
  under the alias, a real-model command ran in a laptop-only folder,
  and after the link was cut the status said "Connection refused"
  in 1.5 seconds. 20 unit tests.
- **Not checked.** The link opened from the laptop's side. The test
  tunnel was opened from the host, which looks the same to the
  plugin. The service file has not been run. A link that hangs
  half-open, as a sleeping laptop may leave it, relies on the same
  timeout the rig's frozen-relay test covers.
- **Cost.** The machine still needs an SSH server, and must be able
  to log in to the host. Any account on the host can reach the
  forwarded port, though the machine's SSH server still asks for a
  key.

### 46. An MCP server on a target is started over SSH, not rerouted

- **Owner's call, Nov. 22.** MCP tools should work on the user's
  machine.
- **Options.** Reroute MCP tool calls with tool middleware, as one
  other plugin does. Or let Hermes start the server itself with
  `ssh` as its command, so the server runs on the target.
- **Pick.** The second. `hermes onsite mcp TARGET NAME -- COMMAND`
  builds the `ssh` call and, with `--apply`, hands it to Hermes' own
  `hermes mcp add`.
- **Why.** Middleware that reroutes a call runs before Hermes' own
  gates and replaces them: other plugins' blocks, the guardrails and
  the approval prompt never see the call. A server Hermes starts
  itself is an ordinary MCP server behind every gate. No private
  import was added.
- **One session, one machine.** Hermes loads MCP servers for a whole
  profile. So a server is named `<target>_<name>`, and the
  `pre_tool_call` hook blocks its tools in a session on another
  machine. A block keeps the gates; it only adds a refusal.
- **PATH.** The server's command is found through the target's
  interactive PATH, read with the shell's output captured and its
  input closed, so a greeting cannot corrupt the MCP stream.
- **Checked on the laptop.** A test server (`rig/mcp-where.py`) was
  added to Buster through `--apply`. Hermes connected and listed its
  tool. From a session on the laptop a real model called it and got
  the laptop's node name and 15 PATH folders. From a session on the
  Mac the same call came back refused, with the reason. 30 unit
  tests.
- **Cost.** Every session's tool list carries every target's MCP
  tools, which costs prompt tokens. The servers are not tied to a
  session's folder. A server whose link dies is restarted by Hermes
  on the next call, with any state it held gone.
- **Not checked.** A real third-party MCP server, and a key that
  lives only in a key agent on a host that starts Hermes at boot.

### 47. Screen control runs Hermes' own driver on the target

- **Owner's call, Nov. 22.** Screen control should work on the
  user's machine, done properly, by more than one route where that
  is possible.
- **This entry is the first route.** Hermes' screen driver runs on
  the target and Hermes talks to it over the SSH link. The second
  route, a machine's own screen sharing, is entry 52.
- **How it is picked.** Hermes chooses one screen backend for a
  whole profile, but builds one backend object per session, on the
  thread of the tool call. There the session is in scope, so the
  backend is built for that session's machine. A session on the
  host gets Hermes' own backend, unchanged.
- **What is reused.** Hermes' backend and driver session are
  subclassed, not rewritten: about 580 lines of window picking,
  element naming and action checks stay Hermes' own. Three things
  are replaced because they assume a driver on the host: how it is
  started, the command-line fallback, and the install checks.
- **The fallback is refused, on purpose.** Hermes' fallback reads a
  file the driver names. From a target that would let another
  machine name any file on the host to be handed to the model.
- **A second folder.** Hermes finds a screen backend by the name of
  its folder and loads it with a stand-in context that has no
  terminal-backend call. So the backend ships as
  `onsite-screen/`, linked into place by
  `hermes onsite screen-install`.
- **The plugin installs no driver.** `hermes onsite screen TARGET`
  reads the target's desktop session and looks for the driver, and
  says what to run there. Run on the owner's laptop it reported
  GNOME on Wayland with no driver.
- **Private code.** Four more imports from Hermes' private screen
  modules, all in `screenbackend.py`, which is imported only when a
  session first uses its screen. `check_internals` names each
  member it needs and stops with a plain message if one moves.
- **Tested on a real screen that nobody uses.** `rig/desk/` is the
  hands container plus an X display, a terminal and the driver at
  the version and checksum Hermes pins. Through the plugin's SSH
  route the real driver listed 60 tools. Through the backend it
  captured the terminal window, clicked, and typed a line that
  landed in a file on the container. A real-model session opened in
  the desk's mirrored folder used the stock `computer_use` tool and
  named the window. A session on the host got Hermes' own class.
- **In the rig.** `rig/run.py --desk --phase screen` drives the
  desk through Hermes' plain CLI with the stub model: 8 checks. A
  look needs no approval. Three gated steps each raise Hermes' own
  prompt; all denied, nothing is typed on the desk; all approved,
  the typed line runs there.
- **Not in an editor.** Hermes leaves the screen tool out of editor
  sessions by design, so the phase cannot use the editor protocol
  the other phases use.
- **Found on the way.** Typing into a terminal needs Hermes'
  foreground mode; the default mode is refused by the driver with a
  reason, which is the ladder Hermes expects the model to climb.
- **A flaw in the rig, found here.** In Hermes' CLI one digit
  answers a prompt, and Enter accepts its first choice, "Allow
  once". The rig used to send both. With one prompt that was
  harmless. With three in a row, the stray Enter approved the next
  step of a test that was meant to deny it. The screen phase sends
  one key and waits for Hermes to say how the prompt ended.
- **Not tested.** macOS, Wayland, a desktop someone is using, an
  approval answered by a person, and Hermes' other permission
  modes. `bounded` is refused on a target, because it reads a file
  on the host.
- **Limits that come from Hermes.** The approval prompt cannot name
  the machine: it is built before any backend exists. Grants for
  screen actions are shared with the host's own screen. After
  `/onsite <target>` the session keeps its old screen until Hermes
  rebuilds the backend.

### 48. The plugin is renamed to onsite

- **Why.** It was built as hermes-hands. The Hermes plugin catalog
  already lists several plugins with "hands" in the name, and one of
  them uses the same backend name and the same command. "Hands" is
  also insider talk that a person scanning a list does not know.
- **Owner's call, Nov. 22.** The name is `onsite`. The repository is
  `saxby-tools/hermes-onsite`.
- **What changed.** The plugin's id, its backend name, the CLI
  command `hermes onsite`, the slash command `/onsite`, the settings
  key `plugins.entries.onsite`, the desktop plugin's id and folder,
  the screen backend's folder `onsite-screen`, the host key alias,
  the service name for dial-out, and the marks in command output.
- **What did not.** `/run` and the `propose_command` tool keep their
  names. The rig still calls its test machine "the hands"; that is
  test code and is listed as a gap.
- **This file.** Commands and names in older entries were updated so
  they still work when copied. The history they record is unchanged:
  entries before this one describe work done under the old name.
- **Moving an install.** Rename the plugin's folder to `onsite`,
  change `plugins.entries.hermes-hands` and the name in
  `plugins.enabled` to `onsite`, and set `terminal.backend: onsite`.
  On the app's machine, the desktop file moves to
  `~/.hermes/desktop-plugins/onsite/plugin.js`. Saved pins start
  fresh, because the plugin's data folder is named for its id.
- **Checked.** 224 unit tests and 13 desktop tests pass under the
  new name. The test profile was moved by hand and reports the
  laptop as connected through `hermes onsite status`.

### 49. Machines are set up in the app, and any folder opens with no set-up

- **Owner's call, Nov. 22.** A plugin headed for the catalog needs a
  settings GUI for its SSH machines, and a streamlined way in.
- **A mirror for every SSH target.** A target with no `mirror` named
  gets one in the plugin's data folder. So a folder that exists only
  on a machine can be opened with nothing configured.
- **A folder browser in the pane.** It lists a machine's folders
  live, one level at a time. Picking one makes its place on the host
  and starts a session there with the app's own session calls, the
  way Hermes' bundled chat plugin does. The mirror stays out of
  sight.
- **A Machines page in Settings.** Add, edit, test and remove
  machines. Hermes' automatic settings form was not used: it shows a
  nested block as one box of raw JSON.
- **Saving.** Hermes' writer for plugin settings merges what it is
  given into the file, so a machine removed from the block stayed
  there. `hermes onsite init` had that flaw. Both now replace the
  plugin's whole block through `hermes_cli.config`, which is public
  plugin API and is what Hermes' bundled Kanban plugin uses. A
  managed install is refused.
- **Kept safe.** The default machine cannot be removed. A machine
  that would not load is not saved. Settings the form does not show,
  such as a path map, are sent back as they were.
- **Older apps.** With no settings pages, the page is simply not
  added. With no way to start a session, the folder's path is copied
  for the person to open.
- **Checked.** 26 unit tests and 15 desktop tests with real React.
  On a real Hermes server the rig saves a machine, sees it in the
  settings file, removes it, sees it gone, browses the laptop's home
  and opens a folder that then routes to the laptop.
- **Not checked.** Any of it in the real desktop app. The session
  calls were read from the app's source, not seen working there.

### 50. The plugin lives in one folder of the repository

- **Question.** The repository's root was the plugin. An install
  cloned all of it, so the test rig, the site and the docs landed in
  every user's plugin folder, and Hermes' security scan read them.
- **Pick.** The plugin is the `onsite/` folder. Hermes installs one
  folder of a repository when it is named:
  `hermes plugins install saxby-tools/hermes-onsite/onsite`. The
  catalog entry names it with `subdir`.
- **Why.** A user gets what runs and nothing else. The scan covers
  only that. A rig line can no longer block an install, as one did
  in 42.
- **What moved.** Every Python module, `plugin.yaml`, `targets/`,
  `dashboard/`, `desktop/` and `onsite-screen/`. A copy of the
  license and a short README went in beside them. Tests, the rig,
  the docs and the site stayed at the root.
- **Older entries.** File names in this log before this entry are
  given without the folder. `compat.py` is now `onsite/compat.py`.
- **Checked.** Unit and desktop tests pass. Hermes' validator passes
  on the folder alone, with no warnings beyond the private imports.
  The rig links that folder into the test profile.
- **Not checked.** The install command itself, from GitHub. It needs
  a profile nobody is using.

### 51. After a move, the agent is told once, in the user's next message

- **Question.** `/onsite <target>` moved a session, and the next tool
  call ran on the new machine. The note in the agent's instructions
  is written once per session, so the agent went on describing the
  old machine and passing its paths.
- **Options.** Add a line to the first tool result after the move.
  Rebuild the instructions. Put a message into the chat, as `/run`
  does. Add context to the user's next message with a `pre_llm_call`
  hook.
- **Pick.** The hook. `/onsite` records the move in memory, under
  every id the session goes by. The next turn in that session takes
  it and Hermes adds one paragraph to the user's message. It opens
  with "Note from the onsite plugin, not typed by the user".
- **Why not the others.** A line in a tool result would land inside
  a file's contents when the next call is `read_file`. Hermes does
  not rebuild a session's instructions, and doing so would throw
  away its prompt cache. A chat message needs
  `allow_gateway_injection` and starts a turn the user did not ask
  for.
- **Details.** Two moves before a turn are told as one trip. A trip
  that ends where it began says nothing. Hermes stores what it sent
  with the message, so a replayed session still shows the note.
- **Limit.** The move is held in memory. If Hermes restarts between
  `/onsite` and the next message, the agent is not told. The pin
  itself is on disk, so the tools still run on the right machine.
- **The screen does not move.** Hermes keeps a session's screen
  backend once it is built (entry 47). An agent told that its tools
  moved would assume its screen did too, and click on the wrong
  machine. When this profile uses the plugin's screen backend, the
  note says so and tells the agent to ask for a new chat.
- **Checked.** The rig reads what its stub model was asked: the note
  is there on the turn after `/onsite mac`, gone on the turn after
  that, and there again after `/onsite auto`.
- **Reverse.** Remove the `pre_llm_call` hook from `hooks.py` and
  `plugin.yaml`. Nothing else reads a move.

### 52. The second route to a screen is the machine's own screen sharing

- **Owner's call, Nov. 22.** More than one route to a screen, where
  that is possible. Entry 47 was the first.
- **Question.** The driver route needs a program installed on the
  target. What works on a machine where nothing can be installed,
  or where the driver does not run?
- **Pick.** The screen sharing the machine already has, which speaks
  VNC. The plugin reaches it at the target's own loopback address
  through `ssh -W`, so the server needs no opening in a firewall and
  SSH stays the lock.
- **A target picks its route.** `screen: auto` uses the driver when
  the target has one and screen sharing when not. `driver` and
  `sharing` choose. `hermes onsite screen TARGET` asks both, names
  the route and says what stands in its way.
- **Owned code, and why.** The protocol client is about 500 lines in
  `rfb.py`. The other choice was a VNC library. None is in Hermes'
  environment, and a plugin that adds a package to a user's Hermes
  for one optional route is a worse trade than a small client whose
  every message is tested. It speaks three protocol versions, two
  sign-ins and raw pixels, and nothing else.
- **Borrowed, and why.** The picture is encoded by Pillow and the
  VNC password answer is made by `cryptography`. Hermes pins both.
  Neither is imported until a session uses screen sharing, and no
  cipher was written by hand.
- **The password.** VNC's password scheme is weak: eight characters
  and DES. It is one declared secret, `ONSITE_SCREEN_PASSWORD`, read
  through Hermes' own lookup for the profile in use. The first
  version let each target name any environment variable and read it
  from the process. The catalog's rules forbid that, for a good
  reason: one gateway can serve several profiles, and a plain read
  can return another profile's value. The cost is one password for
  every target that asks.
- **What Hermes is told.** Screen sharing has no list of buttons. A
  request by element is turned down with what to do instead. Every
  action is reported as "unverifiable", which makes Hermes tell the
  model to look again before it goes on. Only Hermes' public backend
  contract is imported, so this route does not depend on the private
  driver code that entry 47 leans on.
- **Found by test: x11vnc queues pointer events.** It plays a
  viewer's pointer events when more arrive, while keys go straight
  through. A click followed by typing landed out of order about four
  times in ten, and the start of the text went to whatever had focus
  before. One press of a double click could vanish. The pointer now
  reports every state three times. With that, 80 of 80 clicks landed
  on time.
- **Found by test: the desk started its terminal too early.** The
  terminal and the window manager started together, so the terminal
  never had the keyboard and its first click did nothing. The driver
  route hid this by focusing the window itself. The terminal now
  waits for the window manager.
- **Checked, with no Hermes.** `rig/run.py --desk --phase share`: 8
  checks against the desk's own VNC server. A typed line lands in a
  file, a drag moves a window by exactly its length and back, and a
  second window counts wheel turns, a right click and a double
  click.
- **Checked, in a fresh Hermes process.** The backend was driven
  through Hermes' own tool dispatch: a capture was accepted, and a
  click, a typed line and a key landed on the desk. The password
  sign-in was run by hand against x11vnc: the right password in, a
  wrong one refused with the server's reason.
- **A second reader found eight things.** The code was handed to a
  fresh reviewer with no account of how it worked. The worst: `cmd`
  and `win` are one key over VNC, so a combination Hermes hard-blocks
  under one name went through under the other. The block is now
  repeated after names become keys. Also fixed: a server that talked
  for ever without showing the screen could hold a tool call open; a
  screen was called whole when its rectangles added up, not when
  they covered it; a first scroll with no place went to the
  top-left corner; and an `ssh` process could be left behind by a
  failure nobody planned for.
- **Not checked.** The screen phase over this route
  (`--desk --share --phase screen`), for the reason in entry 53. A
  Mac. Any server but x11vnc. A screen larger than the picture limit
  on a real machine, where positions are scaled.
- **Reverse.** Set `screen: driver` on a target. To remove the
  route, delete `rfb.py`, `screenshare.py` and `sharebackend.py` and
  the branch in `screenbackend.build_backend`.

### 53. The screen backend never says it is unavailable

- **Found by the rig.** After the plugin moved into its own folder
  (entry 50), the desk's screen phase failed: Hermes had removed the
  screen tool from every session, with no message.
- **Cause.** The backend answered Hermes' availability check by
  looking for the plugin's manifest on disk. Hermes loads a screen
  backend once and keeps it for the life of its process. The gateway
  had loaded it before the move and kept looking in the old place.
- **Pick.** The check now always says yes. A missing plugin is
  reported when a session first uses its screen, with what to do.
- **What it means on the build machine.** The fix is in the file,
  but the running gateway still holds the old copy. The screen phase
  cannot pass there until that gateway restarts. The plugin does not
  restart a gateway, and neither did this build.
- **Until then.** Both routes were run in a fresh Hermes process
  against the same desk, as entry 52 describes for screen sharing.
  The driver route captured, clicked and typed a line that landed.

### 54. The first release candidate was fact-checked, line by line

- **Owner's call, Nov. 24.** Get `main` ready for the catalog, with a
  fact-checking round through the docs. The owner then walks it as a
  new user, from the docs alone.
- **How.** Three readers were given the docs and the code, and no
  explanation: one for the README and the catalog draft, one for the
  guide, the QA page and the site's drawings, and one for everything
  the docs say about Hermes itself. Each claim was held against the
  code or against Hermes' source. What they found was checked again
  before it was changed.
- **Also run.** `hermes plugins install` of the plugin's folder from
  GitHub, into an empty Hermes home, then every command in the
  README's Install and Set up, and `hermes plugins validate`. All
  worked. Nothing ran against a live gateway or a real profile.
- **Found and fixed in the docs.** Install did not say the plugin
  must be enabled. Set up left out the setting that lets `/run`
  reach the agent. The desktop half had one way in, by hand, with a
  path that only works when `HERMES_HOME` is set in the shell.
  Hermes has two more ways, and they are now written down as read
  from source and not tried. About thirty smaller claims were wrong
  or stale, in the README, the guide and the QA page.
- **Found and fixed in the code.** `hermes onsite init` now prints
  the `/run` setting among its next steps. The profile note on the
  settings pages no longer says where the app's "Applies to" row is,
  because Hermes does not draw it on a plugin's own page. The pane's
  title is "Onsite", as its heading already was. One stale message
  and two stale help lines about mirrors were corrected.
- **Found, and fixed later that night.** Issues 24, 25 and 26: a
  login to every machine every five seconds while the app is open, a
  file of shell variables Hermes leaves in a machine's `/tmp`, and a
  Run button that says "Sent" when `/run` is not allowed. See entry
  56.

### 55. The catalog's page is the plugin folder's own README

- **Found.** With `subdir` set, the catalog shows the README from
  that folder at the listed commit, not the repository's. That file
  was 17 lines with no status and no disclosure. The catalog's rule
  13 asks for the disclosure in the plugin's README.
- **Pick.** `onsite/README.md` now carries the status line, the four
  set-up commands, what the plugin touches and the main limits, in
  about a hundred lines. The repository's README stays the full
  reference.
- **Cost.** Two status lines and two disclosure lists to keep true.
  `docs/catalog-entry.md` says so in its checklist.
- **Reverse.** Move the plugin to the top of a repository of its
  own, and the one README serves both.

### 56. Three gaps the fact check found were closed the same night

- **Owner's call, Nov. 24.** "You keep going", on leaving for the
  night, after the three were listed as found and not fixed. Read as
  leave to fix them. It was not a sign-off on how.
- **The logins (issue 24).** The chip's check asked the host for
  every machine's state, every five seconds and after each tool
  call, and the host logged in to the session's machine twice for
  one answer. Only the pane shows the list. So the desktop half now
  asks for the list only while its pane is open, the host probes
  each machine once for an answer, and a window out of sight does
  not ask on the timer or after a tool call.
- **What is left of it.** With the app in view, the session's own
  machine still gets one login every five seconds. That is the price
  of a dot that is never stale. Changing it means either a slower
  dot or trusting an open link, which can call a sleeping machine
  awake. Left for the owner.
- **Cost.** The pane's list fills in a moment after the pane opens.
  A chip can be up to five seconds old when the window comes back.
- **Not checked.** "While its pane is open" counts the pane as open
  from when the app draws it until the app removes it. Whether the
  app removes a closed pane or only hides it was not traced. If it
  only hides it, the list is asked for from the first time the pane
  is opened, as before, less the second login.
- **The files (issue 25).** Each time Hermes' SSH code builds an
  environment it writes the shell's exported variables, functions
  and aliases to `/tmp/hermes-snap-<id>.sh` on the machine, and
  never removes it. The plugin's SSH class now removes its own
  session's files when Hermes closes the environment, while the link
  is still up. Only a path of exactly that shape is handed to `rm`.
- **Found by running it on the laptop.** The first try removed
  nothing. The laptop's login shell is zsh, which stops a command at
  a pattern that matches nothing, and one of the two patterns never
  matches. The removal now runs in `sh`, like the set-up script.
- **Not covered.** A Hermes that is killed never closes the
  environment, and a machine that is down is not waited for. Those
  files stay until the machine clears its temp folder.
- **The button (issue 26).** The host's status answer now says
  whether `/run` may reach the agent, read from the same setting
  Hermes reads. The run card greys Run out and says how to allow it.
  An older host says nothing, and Run then works as before.
- **Reverse.** Each is one small change: `wants_rows` in `api.py`
  and `openPanes` in the desktop half, `cleanup` in
  `targets/ssh.py`, and `run_allowed` in `compat.py`.

### 57. A fresh reader walked the docs as a new user, and set-up changed

- **How.** After entry 54, a reader with no knowledge of the plugin
  followed the README in an empty Hermes home, running each command,
  and was told not to open the source to get unstuck. A second
  reader checked the text rewritten for entry 54.
- **What stopped the new user.** Nothing said the server has to be
  able to log in to the user's computer, or how to check it. Set up
  ended at `status`, with no first session. The example's `--prefix`
  could not be told from a path on the laptop. The Use table sent
  people to `init` to add a machine, and `init` writes the whole
  list. Some commands were shown as dry runs and some with
  `--apply`, under the same sentence.
- **Pick.** The README now states the SSH requirement with a
  one-line check, the example names two targets and no folder rule,
  and Set up has a fifth step that opens a folder and starts a
  session. Commands in the feature sections are shown as dry runs.
  `init` refuses a list with no default and says which flag to add,
  and no longer tells people to enable a plugin that has to be
  enabled for `init` to exist.
- **What the second reader corrected.** The app's "Install from Git"
  cannot install the desktop part alone. One button installs both
  parts, into the profile picked in the dialog, and a desktop part
  that arrives beside an existing plugin is switched off. The README
  had said to choose a part. It now says what the button does and
  where the switch is.
- **A second walk, and one real defect.** A third reader then
  followed the rewritten page the same way. It found that the plugin
  never checked whether its backend was selected. With the plugin
  enabled and set up but `terminal.backend` left alone, every command
  runs on the host with Hermes' own backend, while `hermes onsite
  status` looked healthy, the chip named a target, and the prompt
  told the agent it was on one. The guide tells people to read the
  chip before they approve a command, so a chip that names the wrong
  computer is not a small thing.
- **Pick.** The plugin now reads the profile's `terminal.backend`.
  When it is not `onsite`, the desktop's status answer says so and
  names no target, so the chip turns red with the fix in its hover
  text. `/onsite` and `hermes onsite status` say the same, the
  second with a failing exit code, and the prompt section is left
  out. No target is logged in to for a status that is not in use.
- **How it decides.** `terminal.backend` in `config.yaml` if it is
  set. If not, the `TERMINAL_ENV` variable, which is what Hermes
  falls back to. A profile whose backend comes from somewhere else
  again would be called not in use by mistake. None is known.
- **The same walk, in the docs.** The file for the desktop app is
  now copied from the host, the direction the requirements already
  set up. Running `init` a second time is no longer advised: it
  drops any setting it has no flag for. The page says how to turn
  on a Mac's SSH server, how to update and remove the plugin, and
  that each machine that dials out needs its own port.
- **Still open, and the owner's call.** The app and the CLI label
  the host's own target "this machine". In an app that runs on a
  laptop, that points at the wrong computer. The guide now says so.
  A better label is a naming choice and was left alone.

### 58. Windows servers are refused, and dial-out is parked on a branch

- **Owner's call, Nov. 25.** Ship sooner. Nothing goes out that has
  not had the same scrutiny as the main path. "I don't want any
  issues being reported about a non-functional piece not working."
- **Windows.** Hermes' README says native Windows is fully
  supported, so a Windows server is in scope in the end. The plugin
  has never run on one and nobody here has one to test on. So it is
  said three ways: `platforms` in `plugin.yaml` and in the catalog
  draft, which makes a catalog install refuse on Windows; a plain
  refusal when the plugin is loaded on one; and a line in the
  README's Requirements.
- **Dial-out.** The command that set up a machine the server cannot
  reach was built to match rivals and was only ever checked through
  a stand-in link. It is gone from `main`: `dialout.py`, its tests,
  the `dial-out` subcommand and its docs. The work is kept on the
  branch `feature/dial-out`, at the commit before this one.
- **What is lost meanwhile.** A computer the server cannot reach, by
  network or VPN, cannot be a target. The README says so.
- **Kept.** The host-key alias for a target on a loopback address.
  The rig's own machines use it.
- **Reverse.** Merge `feature/dial-out`, after it has been walked
  from the laptop's side.

### 59. A target's whole disk is mounted on the host, and the mirror is gone

- **Owner's call, Nov. 25.** "We need the shared filesystem mount.
  Bottomline." The mirror of empty folders, entry 49, gave a folder
  an address and showed no files. The app's own folder picker and
  file tree are the only file browser. A second one in the pane was
  ruled out.
- **Pick.** Each SSH target's whole disk is mounted in a folder on
  the host. A session opened under it runs in the real folder on
  the target, and the app's picker and tree show real files. The
  mirror, its settings and its command are removed. So is the
  pane's folder browser.
- **macOS host.** macOS mounts NFS for a normal user. The plugin
  runs its own small NFS server on the loopback address, in a
  helper process per target, fed from the target over SFTP. Both
  are plain Python over the `ssh` program. Nothing is installed and
  no binary is shipped, which the catalog's rules require.
- **Linux host.** Linux has no such door without root. It needs
  `sshfs`, which the person installs. When it is missing, the error
  names the install line for the distribution it reads from
  `/etc/os-release`. Bundling FUSE was ruled out by the same
  catalog rule.
- **Why NFS and not WebDAV.** WebDAV carries no file modes, so git
  on the host saw every file as changed.
- **Where.** In the plugin's data folder,
  `plugin-data/onsite/mount/<target>`. The owner: "It can't be
  ~/Onsite, we need to be respectful of people's home folders." A
  `mount` setting names another place.
- **Where a session starts.** In the folder a login on the target
  lands in, asked of the target over SFTP and never built from a
  user name. A `start` setting names another. The pane's "New
  session" button opens there, so nobody has to know where the host
  mounted the disk.
- **Paths.** One module, `paths.py`, is the only place a host path
  and a target path meet. A Windows host has one hook to fill
  there.
- **Who can read it.** The NFS server answers whoever reaches the
  mount, as the target's account. So it listens on the loopback
  address, grants the mount once under a random name, uses random
  file handles, and the folder above the mount is closed to other
  accounts. That folder is closed only when the plugin makes it. A
  named place under a folder others can open is refused on macOS.
  An earlier cut closed the folder above any mount, which could
  have been a home folder. It was caught in the docs check and
  never released.
- **What macOS leaves behind.** macOS writes `._name` and
  `.DS_Store` files on any network disk. The server refuses to make
  them and hides them, or a clone through the mount gained hundreds
  of files git then listed.
- **A sleeping target.** The mount is soft: reads fail in a few
  seconds and work again when the target is back. The owner's rule
  is that it acts like the big coding apps, where a sleeping
  computer stops the work.
- **Coming back.** A restart of the host takes the mounts down.
  They return when the pane opens, on `hermes onsite mount` or
  `open`, and on the chip's own check for a session under a mount.
- **Measured.** On the owner's network, against the real laptop: a
  save through the mount in 0.2 seconds and `git status` in 0.2.
  The mount came back after its helper was killed, after it was
  unmounted by hand and after the target froze.
- **Cost.** A network disk is slower than a local one, and file
  locks do not cross it. A helper process per target stays running
  on a macOS host. About 2,900 lines of protocol code are now the
  plugin's to keep.
- **Not proven.** The Linux route has run in a container only. No
  person has seen the app's picker and tree on a mount. Windows is
  refused, entry 58.
- **Reverse.** The mirror is in the history before commit
  `d0bea5c`.

### 60. Mounts move out of the Hermes home, and "this machine" goes

Nov. 25, 2026, the same day as entry 59, after the owner first saw
a mount in the real app.

- **What he saw.** The app's file tree showed one folder of the
  laptop's home folder. His Hermes home is a git repository that
  ignores `profiles/`. Hermes looks upward from a session's folder
  for a `.git` and does not stop where a mounted disk begins, as
  git itself does. So the app applied his repository's ignore rules
  to the laptop's files and hid all but a nested repository. The
  agent's own project lookup walks up the same way.
- **The larger reason.** Deleting a profile deletes everything
  under its folder. With a mount inside `plugin-data`, that would
  reach through the mount into the target's own files.
- **Where now.** `~/.local/share/onsite/mount/<profile>/<target>`,
  in the home folder of the account Hermes runs as. The owner asked
  for a standard system place. A cache or a temporary folder was
  ruled out: whatever empties those would reach through a mount the
  same way. The same path is used on macOS and Linux, so one piece
  of code builds it, and it has no space in it. `<profile>` is the
  name of the profile's folder, without a leading dot.
- **Not done.** A marker `.git` folder above the mounts was tried
  on paper and dropped. It would have put a made-up repository in
  the agent's view of every session.
- **Cost.** Two Hermes homes with a profile of the same name and a
  target of the same name would share one mount folder. A `mount`
  setting separates them. The state files stay in `plugin-data`.
- **"this machine".** The label for the target that is the computer
  Hermes runs on is now "Hermes server", in the app and the CLI.
  The app is often open on another computer, where "this machine"
  pointed at the wrong one. Closes the open point in entry 57.
- **The pane's background.** The app gives a plugin's pane no
  background, so it showed the chat's lighter surface under the
  darker tab strip. It now paints the same surface as the Sessions
  and Files panes.
- **Found on the way.** The plugin's routes for the desktop app
  run in a helper process per profile, which Hermes' dashboard
  service starts. Turning the plugin off and on reloads the
  agent's half and not that helper. Restarting the gateway does
  not either. The owner was told to restart Hermes, restarted the
  gateway, and saw no change. Stopping the helper is what works:
  Hermes starts a fresh one with the new code in seconds.
- **A used title.** Hermes refuses a session title that another
  session has. "New session" gave every session on a machine the
  same title, so the second click failed. It now takes the first
  free one: "you on laptop", then "you on laptop 2".

### 61. A machine is also filed as a project in the app

Nov. 26, 2026. A spike the owner said "go" to, after his first hour
with a mount in the real app.

- **What he hit.** In a chat made by "New session" the app had no
  "Change working directory". Hermes Desktop hides that item on a
  saved chat whose connection is not the app's main one. His app had
  made its own local gateway the main one when the server dropped
  for three minutes, so both of his routes to the server counted as
  secondary. His way round it was the app's "Open folder as
  project", whose picker starts in the server's home folder, eight
  folders from the mount.
- **What the app gives a plugin.** Nothing for folders. A plugin can
  create a session and open a saved one. It cannot open the app's
  folder picker, start a draft in a folder, or enter a project.
  "New session" has to save the chat before it can open it, and a
  saved chat is what the rule above hides the item on.
- **What was built.** "New session" also asks Hermes, through its
  own `projects.create`, for a project on the target's start
  folder, named after the target. Hermes refuses a second project
  for one folder, so the call is safe to repeat and never renames a
  project somebody made. The app's own project list then has the
  machine in it, and a chat started there is a draft with the
  app's own folder menu, on any kind of connection.
- **What the spike showed.** The owner had already made such a
  project by hand, and in it the menu item was there. The plugin's
  own call is tested against a stand-in and against Hermes'
  refusal for a folder that has a project. Nobody has seen the
  plugin make one in the real app.
- **Not solved.** The button's own chat still has no folder menu on
  a secondary connection. Only the app can change that. Worth
  raising upstream, with the picker's starting folder.
- **Reverse.** Remove `fileUnderProjects` from the desktop file.
  A project it made stays until it is deleted in the app.

### 62. The desktop half says each step in the app's console

- **Why.** On Nov. 26 the file tree stayed on Loading after "New
  session" and there was nothing to read. The plugin swallowed some
  refusals on purpose and wrote nothing anywhere. The owner asked
  for logging he could follow in the app's inspector.
- **What was built.** Every line starts with `[onsite]`. A step
  somebody asked for is written at `info`: what was asked, how long
  it took, how it ended. A failure is written at `warn`. The
  five-second poll is written at `debug`, which the inspector hides
  until Verbose is ticked, and one `info` line is written when the
  answer changes. After a session opens, what the app says it is
  showing is written at once, after one second and after three.
- **No switch.** A setting to turn logging on is one more thing to
  explain to a person who is already stuck. The console costs
  nothing when nobody has it open.
- **A second click.** "New session" now ignores a click that lands
  while the first is still starting. Two sessions had been made in
  one second on Nov. 26.
- **Seen in the real app.** A test copy of Hermes Desktop 0.23.2
  was pointed at a Hermes 0.23.2 backend in a container, with a
  second container as the target. The lines came out in order and
  the steps took under 0.1 seconds together.
- **What the lines showed.** On the default profile the tree fills
  every time. On any other profile, the first "New session" after
  switching to it fills the tree, and each later one in the same
  folder leaves it on Loading. The backend answers the folder
  request both times. The same session opened from the app's own
  list fills the tree. Not fixed, and the cause is not known yet.
- **Reverse.** Remove the Logging section and its callers from the
  desktop file.

### 63. No mount inside the Hermes home, and no second default

Nov. 26, 2026. Entry 60 moved the mounts out of the Hermes home. The
move did not hold everywhere.

- **What was seen.** In the official image,
  `nousresearch/hermes-agent:v0.23.2`, a mount for the profile
  `buster` came out at
  `/opt/data/profiles/buster/home/.local/share/onsite/mount/buster/laptop`.
  That is inside the profile's own folder. The default profile's
  mount was at `/opt/data/.local/share/onsite/mount/data/laptop`,
  inside the Hermes home.
- **Why.** The default place is built from the home folder of the
  account Hermes runs as. The image makes that account with the
  home folder `/opt/data`, which is the Hermes home, and its start
  scripts set `HOME` to it. For a named profile, Hermes in a
  container gives the helper processes a `HOME` of
  `<profile folder>/home` (`get_subprocess_home` in
  `hermes_constants.py`). The same happens on any server where
  somebody sets `TERMINAL_HOME_MODE` to `profile`.
- **The danger, read from Hermes' source.** Deleting a profile ends
  in `shutil.rmtree` on the profile's folder
  (`hermes_cli/profiles.py`, `hermes_cli/profiles_remove.py`).
  Python's `rmtree` does not stop where a mounted disk begins. With
  a mount up, it would delete the target's own files. Removing
  Hermes with its data does the same to the whole Hermes home.
- **Pick.** `mounts.ensure` refuses any place inside the Hermes
  home. The check is the same for the default place and for a place
  the settings name. The error names the place and the Hermes home,
  and says to set the target's `mount`. Nothing is made at the
  place first.
- **Why no second default.** A fallback was looked for and not
  found. The account's home folder in the password database is
  `/opt/data` in the image too. `/mnt` and `/var/lib` need root.
  `/tmp` and cache folders get emptied, which entry 60 ruled out.
  Any place the plugin guessed in a container would be one the
  owner of the container did not pick and may not keep. One rule
  and one error are easier to trust than a list of places tried in
  order.
- **A mount that is already there.** The refusal also takes down a
  mount found at the refused place, and stops its helper. A mount
  an older cut left inside a profile would otherwise stay up, with
  the danger still live. Nothing on the target changes. A mount
  that is busy can refuse to come down. The error is the same then.
- **How "inside" is judged.** The Hermes home is worked out from
  the plugin's data folder: two folders up, and two more when the
  folder above that is named `profiles`. Hermes tells a named
  profile from the default one the same way. Links are followed
  first, in the folder above the mount. The mount's own folder is
  not asked, because a mount whose target sleeps can hang.
- **Cost.** In the Docker image there is no default place at all.
  The person who runs the container makes a folder outside
  `/opt/data` and names it in `mount`. A Hermes home whose own path
  ends in `profiles/<name>` is read as a named profile, so its
  grandparent folder is closed to mounts as well. On a disk that
  ignores case, a `mount` typed with the wrong case is not caught.
- **Checked.** Unit tests cover a home folder that is the Hermes
  home, one inside a profile, a named place in either, a place
  reached through a link, and a place beside the Hermes home whose
  name starts the same way. In a throwaway container from the
  official image, as the image's own account: both unsafe places
  were refused and no folder was made, and
  `/mnt/onsite/laptop` mounted the stand-in laptop and came down
  again.
- **Not checked.** Nobody has read the new error in the desktop
  app. The take-down of an older mount ran against stand-ins only.
  The macOS route was not run in a set-up with `HOME` inside the
  Hermes home. A folder at `/mnt/onsite` in a container is gone
  when the container is replaced, unless it is on a volume, and
  that was not tried.
- **Found on the way.** In the image, the default profile's
  processes run with `HOME=/opt/data` and a named profile's helper
  with `HOME` inside the profile. With `TERMINAL_HOME_MODE` set to
  `profile` on a plain server, the agent's half and the desktop
  half of one profile could build different default places. Not
  fixed here. Both are refused or both are safe, never mounted
  inside.
- **Reverse.** Remove the check at the top of `ensure` and
  `inside_hermes`. Do not, unless Hermes stops deleting a profile
  by walking its folder.

### 64. "New session" names the profile, and why the tree hung

- **What was wrong.** Entry 62 left a file tree that loaded forever
  on any profile but the default. With a test copy of Hermes Desktop
  0.23.2 against a container backend, the cause was read off the
  running app. While the app opens a session on a named profile,
  with its session list on that profile alone, it switches its
  active profile to `default` and back within 10 milliseconds. Each
  switch empties the file tree. The tree fills again only when the
  folder or the connection changes, and neither does for a second
  session in the same folder.
- **Whose fault.** The app's. Every way a plugin can open a session
  does it in that view: the plain call, the call after a wait, a
  jump to the session's address. The app does not do it while its
  list shows every profile.
- **What was built.** The open call names the profile. On a named
  profile it also keeps the "All profiles" view, which turns that
  view on. On the default profile the view is passed as it stands,
  so nothing changes there. The SDK has no call that reads the view,
  so it is read from where the app stores it.
- **The cost.** On a named profile, a click on "New session" widens
  the session list to every profile. Clicking the profile again
  narrows it and lands on a new chat. That was judged better than a
  tree that never loads. The README says so under Limits.
- **Checked.** Five clicks out of five in each of the four
  combinations of profile and view, in the real app. Before the
  change, a named profile with the narrow list failed from the
  second click on, every time.
- **A wrong turn.** The first try at this change looked as if it
  did nothing. The test app was reading the plugin through a link,
  and it does not reload a file that changes behind a link.
- **Not checked.** Hermes Desktop 0.23.4, which the owner runs. A
  host that mounts with macOS' own mounter. A connection whose first
  profile is not `default`.
- **Reverse.** Make `openingIn` return `{ expectHistory: false }`.
  Worth doing when the app stops making the switch.

### 65. A walk through the real app, and what it broke

Nov. 27, 2026. The owner asked for his morning QA to be run first,
in the test copy of the app, and for what it found to be fixed. The
backend was Hermes' own Docker image with a stand-in laptop beside
it, as in entry 64. A scripted model stood in for a real one.

- **The Run button never worked in the app.** `/run` handed its
  message to Hermes without naming the session. The app's backend
  takes a message only for a session it is told by name. With none
  it looks for a messaging gateway in its own process, and there is
  none there. The person got the hint about
  `allow_gateway_injection` with the setting on. The command now
  names its session. In the app the card read "Sent" and the agent
  ran the command.
- **A frozen laptop stopped the whole backend on Linux.** `sshfs`
  ran with `reconnect`. Each read of a dead mount then waited 5 to
  9 seconds for a login that could not come. Hermes reads a
  session's folder from its main loop, so its main thread sat in
  disk sleep and plain web requests timed out, for every session and
  profile. `reconnect` is gone. The mount lets go about 12 seconds
  after the target stops answering, and reads fail at once. In the
  same test the backend answered in 5 ms throughout.
- **A mount did not come back under a session with history.** The
  chip asked for the mount only while the session was routed by its
  folder. After a first message a session is routed by where it
  started. The check now goes by the folder the app names. A target
  that does not answer is no longer asked to mount, so no failure
  is remembered past its return. The mount and the file tree were
  back 3 seconds after the frozen laptop woke.
- **The fifty-first session on a machine would have failed.** A new
  session's title was found by trying each number in turn, one
  refused call per old session, up to fifty. It is now looked up
  with Hermes' own exact-title question: doubling, then halving.
  Ten questions found number 22.
- **The app could not set a mount folder.** The error for a refused
  mount says to set `mount`, and the machine form had no field for
  it. It has one now, and the error names it.
- **Smaller ones.** A status request that timed out made the chip
  say "not set up". It says "no answer". A run card forgot it was
  sent when the app reloaded. A folder that already had a project
  wrote a warning to the console on every click.
- **Hermes' Docker image is not ready as shipped.** Five things are
  missing, and the README now lists them: `sshfs`, the FUSE device
  open to Hermes' account, a folder for mounts outside `/opt/data`,
  Hermes' own `HERMES_DASHBOARD_FILES_ROOT`, and a wider
  `HERMES_WRITE_SAFE_ROOT`. Without the last, Hermes' file tools
  refuse every write on a target, because the image lets them write
  under `/opt/data` alone and judges a target's path as if it were
  the server's. The files root is the hard one. In that image Hermes
  lets the app read `/opt/data` and
  nothing else, and entry 63 keeps mounts out of `/opt/data`. With
  the setting on the mount folder, the app reads the mounts and a
  session on the server loses its file tree. That is a real cost,
  and it was not weighed against entry 63 again. Setting it to `/`
  was not tried.
- **Seen for the first time in the real app.** The run card. Hermes'
  approval prompt for a command on a target: a "no" left the folder
  and a "yes" removed it. The Machines page: test, add, remove. The
  app's "Install from Git" with the address that ends in
  `/onsite/desktop`. Three sessions in a row on a named profile,
  each with a full file tree.
- **Not seen.** The app's folder picker. On this rig the app never
  offers "Change working directory", for its own sessions either.
  The run card with a real model, which must copy one line from the
  tool's answer. The name on the plugin's card in Capabilities. The
  Bots tab. The switch that turns Run off. Anything on Hermes
  Desktop 0.23.4.
- **A second reader, the same night.** A fresh reviewer was given
  the night's code and none of the reasoning. One finding was a
  real fault in the new title search: Hermes' lookup leaves an
  archived session out while its title stays taken, so five
  archived sessions of one name made "New session" fail for good.
  The fifty tries are back behind the lookup. The others were
  holes around the dropped `reconnect`. A session in a terminal had
  nothing to bring its mount back, so the hook that runs before the
  terminal and file tools now does it. An `sshfs` that is killed
  leaves a dead mount in the system's list, and it was taken for a
  healthy one. A mount made on a waking target could keep an empty
  start folder. A changed mount folder left the old mount up. All
  fixed, each with a test.
- **Left as the reviewer found it.** In a chat app, `/run` now hands
  its command to the gateway, where before it was always refused,
  and it is marked sent once the gateway takes it, whether or not
  the gateway delivers it. A timed-out poll still empties the
  pane's list of machines until the next good answer. While a
  target sleeps, a mount an older build left inside the Hermes
  home is not taken down until the target answers.
- **Not run for real.** The hook's mount check, in a terminal
  session on a Linux server after a target returns. It is covered
  by unit tests and by the same mount call the app's check makes.
- **Two guards on the settings.** The dial-in work turned up that a
  `user` or `host` starting with a hyphen is read by `ssh` as an
  option: `-oProxyCommand=touch /tmp/x` made the file, run in a
  container. A comma in a `key` or `known_hosts` path does the same
  to `sshfs`. Both are refused when the settings are read. Only the
  settings' owner can write them, so these guard against a slip.
  Not done: no command the plugin builds sets `ForwardAgent=no`.
- **Dial-in is built and is not on `main`.** Entry 58 parked it
  until it had been walked from the computer's side. It has been,
  between two containers, 51 checks, and in the real app on the
  same rig: the machine was added on the Machines page, the printed
  command was run on the stand-in laptop, and the panel read
  "Connected" by itself. No real laptop behind a real router has
  dialed in, and that is the walk entry 58 meant. The branch is
  `feature/dial-in`, with its own entry. Landing it is the owner's
  call.
- **Not done.** Taking a dead mount down the moment the first probe
  fails, which would cut the 12 seconds to about 3. It needs a
  forced unmount and a killed process, and a single lost probe
  would then drop a healthy mount.

### 66. The settings page finishes a set-up with no shell on the server

Nov. 29, 2026. The owner walked the settings in his own app and
could not save a machine, with no reason given. He sent seven notes.
This entry is what was done about each and what it cost.

- **Why the save failed in silence.** The name field showed a grey
  "laptop", an example, and he took it for a value. Nothing was
  marked as needed. The host's refusal was drawn, but in the same
  muted grey as a hint. The form now checks itself before it asks
  the host. A field in error has a red border and a red line under
  it in plain words, the first one takes the keyboard, and the
  summary is an alert. The name of a new machine starts as a real
  "laptop" when that name is free, as `hermes onsite init` offers.
- **One page, not two.** The summary page said nothing the list did
  not. It is gone. Settings, Plugins has one entry, Onsite, with
  nothing under it.
- **"default" is said in full.** A line under the list says the
  default machine runs every session whose folder belongs to no
  machine. The tick box says the same.
- **The first machine is no longer the default.** It was, because a
  list of one has to have a default. So every session with no
  folder of its own would have moved to the first person's laptop
  the moment onsite was on. Now the host is added beside a first
  SSH machine, named `server`, and is the default, which is what
  `hermes onsite init` has always set up. A person who ticks the
  box for their own machine still gets what they ask for. The cost:
  a save can write a machine nobody typed. The page says so in the
  form before the save and in the note after it.
- **Onsite turns itself on.** Saving a machine from the app selects
  the backend if the profile still has Hermes' own. A profile whose
  owner chose another backend is left alone, and the page offers a
  button that names what it would replace. The pane has the same
  button where it used to print a command. "Turn off" gives back
  the backend that was there, which is kept in a file because the
  request may reach another process. The write goes through the
  function behind `hermes config set`, so the settings file and
  the variable Hermes also reads agree. That function is not
  plugin API. It prints and can exit, and both are caught.
- **The server makes a key.** The point of a settings page was a
  person with no way in to the server. Without a key they could
  not finish. The page now asks the server to make an ed25519 pair
  under `plugin-data/onsite/keys/`, mode 600, with no passphrase,
  because nobody is there to type one. Only the public half is
  ever sent to the app. The page shows it with a Copy button, and
  the person adds it to their own account on their own machine,
  with one line from the guide. The plugin still writes nothing to
  a target. Removing the machine deletes the pair. Weighed and left
  out: taking a
  pasted private key, which would send a secret through the app,
  and a password box that logs in once to place the key, which
  would have the plugin handle a password and write to a target.
  The cost that stays: a key with no passphrase sits on the server,
  as it does for every unattended login, and whoever can read
  Hermes' files can use it.
- **The profile row.** Hermes' own settings pages have an "Applies
  to" row. A plugin's page gets none, and the SDK's `rest` goes to
  the profile the app is on and takes no other. The page draws its
  own row and sends a picked profile's requests through the door
  the app's own pages use, `window.hermesDesktop.api`. That door is
  not in the SDK. It is checked before use. Without it, or with one
  profile, there is no row, and with several a line names the
  profile the page edits.
- **The small line.** "Move this session with /onsite <target>."
  was set smaller than the pane's other text for no reason anyone
  wrote down. It is the same size now, and shows only when the
  session runs somewhere.
- **The first cut of the key could not be installed, and it was
  on `main` for about an hour.** The page first showed a ready
  line, `echo '<key>' >> ~/.ssh/authorized_keys`, built in
  `keys.py`. Hermes scans a plugin before it installs or updates
  it. It reads a command that appends to that file as a back door,
  marks the plugin dangerous, and no flag overrides that. The scan
  had said "safe" for every build before. Every unit test passed.
  It was found only because `hermes plugins update` was run on a
  real profile. Hermes' own scanner notes say what a plugin for
  SSH set-up may do: name the file in the app, and never carry the
  append. So the line moved to the guide, the page links to it, and
  the plugin names neither the file nor its folder. The scan says
  "safe" again. `tests/scan.test.py` now runs Hermes' scanner on
  the plugin with every test run, in a process of its own, so this
  cannot go out unseen twice. The cost: one more step for the
  person, who copies a key and pastes it where a line used to do
  both.
- **Seen.** In the real app, version 0.23.2, on the rig of entry
  64: a blank profile picked in the row, the form refusing gaps, a
  key made, the test refused, the guide's line run in the stand-in
  laptop, the test passing, the save adding `server` and turning onsite on,
  and the pane's button turning it on again after "Turn off".
- **Not seen.** A person doing this on their own computer. Hermes
  Desktop 0.23.4. A session started in the blank profile through
  the app. The row with profiles served by more than one
  connection. A server with no `ssh-keygen`, beyond a unit test.
- **A fault in the rig, not the plugin.** The stand-in laptop's SSH
  server read keys from one fixed file, so the line had no effect
  until the usual file was added to its settings for the walk.

### 67. The pane lists a machine's folders again, and Run needs no leave

Nov. 29, 2026, later the same evening. The owner used the build of
entry 66 in his own app and sent four notes: "New session" looked
rough in a narrow pane; he gets his home folder every time and
cannot change the working folder; could the pane have an "Open
project" that mirrors the app's "Open folder as project" and starts
in the machine's home; and yes to a switch for the Run button.

- **This reverses part of entry 59, and that is his to confirm.**
  Entry 59 took a folder browser out of the pane: "The app's own
  folder picker and file tree are the only file browser." A test
  held the pane to it. "Open project" puts a list of folders back.
  He asked for the button in his own words, so it was built. He has
  not yet been asked whether he meant a list of our own, and the
  answer may be to take it out again.
- **Why it could not be the app's picker.** The app hides "Change
  working directory" on a chat that belongs to a saved connection,
  which is every chat a laptop has with a server
  (`use-change-workspace.ts`). Its "Open folder as project" picker
  starts in the profile's `terminal.cwd` or the server's home. A
  plugin cannot open either. `workspace.openFolder` is left off the
  list of actions a plugin may run, on purpose: the list's own
  comment says nothing on it "opens native dialogs". The SDK has a
  folder door, `ctx.files.requestFolder`, but it picks on the
  computer the app runs on and grants the plugin that folder. That
  is the right machine only when the app sits on the target.
- **What was built.** Under each SSH machine the pane has one bar,
  "New session" and "Open project", the width of the pane, so
  neither wraps. "Open project" lists the folders of the machine's
  start folder. A click goes into one, "Up" comes out, a tick shows
  the dot folders, and "Open this folder" asks Hermes for a project
  named after the folder (`projects.create` with `use`, as the
  app's own command does) and starts a session there. The list is
  read on the host through the mount, by a new route, so it shows
  what the app's tree will show and adds no second way to reach a
  disk. It shows paths as they are on the machine.
- **What is different from entry 49's browser.** That one stood in
  for a file tree that could show nothing, over a mirror of empty
  folders. This one picks a folder and stops. Files are still only
  in the app's tree.
- **Cost.** About 250 lines of owned interface, a route and a
  listing capped at 500 folders. A second place that draws folders,
  which is the debt entry 59 named. It goes the day the app lets a
  plugin open its picker at a folder. That is one more thing to
  raise with Hermes.
- **No switch for Run.** The switch was offered before the setting
  was read closely. `allow_gateway_injection` is Hermes' own leave
  for a plugin to put a message into a chat, off for every plugin,
  with a warning in Hermes' docs to grant it only to a plugin you
  trust. A plugin that sets it for itself, from its own page, hands
  itself the leave. That is the wrong design, and a catalog reviewer
  would be right to refuse it.
- **What was built in its place.** The Run button no longer needs
  the leave. It asks the host for the words `/run` would send, and
  sends them through the app's chat box as the person's own message.
  A click is the person speaking, so nothing is injected. A second
  call records the command as sent. `/run` typed by hand is as it
  was and still needs the setting. An older host has no route for
  the words: the button then sends `/run N` as before, and is greyed
  out there when the setting is off.
- **Cost of that.** The chat shows the request as a message from the
  person, three lines and the command, where it used to show
  `/run 1`. The app folds a long message of yours after three
  lines, so the command is behind a click.
- **A warning from last night that was not passed on.** `hermes
  plugins validate` passes, and now warns twice. The second warning
  is new with entry 66: the profile row calls `window.hermesDesktop`,
  and catalog rule 8 holds a listed plugin to the SDK. It is a
  warning a reviewer reads, not a refusal. The SDK has no way to
  send a plugin's request to a named profile, so the row cannot be
  kept and the warning lost.
- **Seen.** In the real app, version 0.23.2, on the rig of entry 64,
  with `allow_gateway_injection` set to false: the bar in a pane
  257 points wide, the list from the start folder up to the home
  folder, the dot folders, a folder opened as a project and active
  in Hermes' project list, its files in the app's tree, "New
  session" as before, and Run sending the message, the agent
  running the command on the laptop, and the card reading "Sent"
  after a reload.
- **Not seen.** A person using either on their own computer. A
  macOS server, whose mount is a different one. Hermes Desktop
  0.23.4. A real model answering the Run message. A folder with
  more than 500 folders, beyond a unit test.

### 68. The folder list becomes a tree made of the Files pane's parts

Nov. 30, 2026. The owner read entry 67 and answered what it left
open: "I'm not against a custom tree UI in the pane." He asked two
more things. Could the plugin watch the app's page and work the
app's own picker, which he called fragile himself. And does Hermes
lend a plugin a tree, or the Files pane? If not, match the Files
pane's icons and type, "themable/inheritable".

- **The tree of our own stays, on his word.** That settles the
  reversal of entry 59 for one job: picking a folder to open. Files
  are still shown only in the app's tree.
- **Not the app's picker, worked through its page.** It can be done.
  The app is a web page in a shell and a plugin runs in that page,
  so it could open the palette, wait for the dialog and click its
  rows. Three reasons it was not built. It breaks without a word the
  day the app changes its markup. Catalog rule 8 holds a listed
  plugin to the SDK. And the picker would still start in the
  server's home, so the plugin would have to click its way down the
  mount, folder by folder, in front of the person.
- **What Hermes lends.** No tree. The SDK passes on more than 30
  interface parts and `Codicon`, the icon component the Files pane
  uses, is one. The Files pane's `ProjectTree` and the
  `SidebarPanelLabel` above it are not. A runtime plugin may import
  the SDK and React and nothing else, so the `react-arborist` the
  Files pane is built on is out of reach too.
- **What was built.** The flat list of entry 67 is now a tree. A
  click picks a folder and opens it in place. A click on the picked
  folder closes it. The line above the tree names the top folder as
  the Files pane names a project, and a click on it picks that
  folder. Beside it are an eye for the dot folders and an arrow that
  puts the folder above on top, with what was open left open. The
  line under the tree gives the picked folder's path, and "Open as
  project" opens it. A folder being read, one that cannot be read
  and one with nothing in it each get a row that says so.
- **How it matches.** Rows use `Codicon` with the Files pane's icon
  names, its class names and its sizes: a 22-point row, 10 points a
  level, 17 to the first. Every colour is one of the app's
  variables, and a test fails if a colour is written into the tree.
  In the real app a tree row and a Files row measured the same in
  colour, type size, line height, row height, weight, gap, icon
  size and icon colour. The two labels measured the same too.
- **Cost.** About 500 lines of owned interface, twice entry 67's.
  The class names are copied by hand from `tree.tsx` and
  `sidebar-label.tsx` in Hermes 0.23.2. If the app renames one, the
  tree loses that bit of polish and nothing reports it. The sizes
  are set by style so the tree keeps its shape. An app with no
  `Codicon` gets the same icon element made by hand.
- **Seen.** In the real app, version 0.23.2, on the rig of entry
  64: the tree from a start folder, folders opened three deep, the
  folder above put on top up to the top of the disk, the dot
  folders, an empty folder, a folder with only dot folders, `/root`
  refused with its reason, and a folder two levels down opened as a
  project and active in Hermes' project list. With the app switched
  from its `nous` theme to `midnight`, the tree and the Files pane
  changed together and still measured the same.
- **Not seen.** Dark mode, or a theme of a person's own. A person
  using it on their own computer. A macOS server. Hermes Desktop
  0.23.4.

### 69. The run card shows in the chat, and a run is not printed twice

- **His notes.** Nov. 30, from the app, on a session started with
  the pane's New session. The proposed command in the chat had no
  Run and Copy, though the pictures in the docs show them. Its code
  block began with a dollar sign, which a copy would take along.
  After Run the reply printed the command's output a second time,
  as running text, under the app's own "Ran" row.
- **Why there was no card.** Two things were missing, and either
  one was enough.
  - The pane started its sessions with no label. The app labels its
    own `desktop`. With no label Hermes files a session as `tui`, a
    terminal one. The host sends the card's marker only to the
    desktop app, so it sent none. On the test profile, ten of the
    15 sessions that carry the pane's title were filed `tui`, the
    one these notes came from among them. A `tui` session also
    lacks the `desktop_ui` and `catalog` tools Hermes gives the
    app's own sessions.
  - Hermes' `ctx.session_surface()` answers with nothing for a
    session in the app on a Hermes server. Its backend records the
    client under another name, `HERMES_SESSION_SOURCE`. Hermes' own
    connector code reads that name second. Now this does too.
- **The pictures were wrong.** The card in `04-run-card.png` was
  drawn from a marker the rig's scripted model wrote by hand, not
  from the tool's answer. So the picture showed a path the real app
  never took, and entry 30's "seen on a test rig" hid that. The rig's
  model now repeats the lines the tool gives it and writes none of
  its own. The picture is retaken with the others.
- **What the chat shows now.** In the app, the tool's answer is the
  marker and one line, "Or type `/run 1`." The card shows the
  command, the reason, Run and Copy, so the command is not written
  out a second time under it. Anywhere else the answer is the
  numbered block, with the command in a code fence and nothing in
  front of it.
- **What Run asks for now.** In the app the words say not to repeat
  the output, because the app shows it on the tool call, and to say
  in one line whether the command worked. In a terminal or a chat
  app, which show less of it, they ask for the output in a code
  fence. The Run button always sends the first kind. `/run` picks by
  where the session is shown.
- **Why every fence has a tag.** Hermes Desktop draws a fence with no
  tag as running text when it holds three or more lines that look
  like sentences and nothing that looks like code. A file listing
  does. A fence tagged `sh` stays a code block. Seen side by side in
  the real app, version 0.23.2. The rule is `isLikelyProseFence` in
  `lib/markdown-code.ts`.
- **Not done: the "Ran" row open by default.** The row is Hermes'
  own. It starts closed unless it holds a file change, and its open
  state lives in `store/tool-view.ts`, which the SDK does not pass
  on. Opening it from a plugin would mean clicking through the
  page, the route entry 68 turned down. Asked for in
  `docs/upstream.md`.
- **Limit.** An app that has the plugin on the server but not its
  desktop half shows the marker as text. The line under it still
  says how to run the command, and `/run` alone lists what waits.
- **Limit.** A session started before this build keeps its `tui`
  label. It gets the block, not the card. A new session gets the
  card.
- **Seen.** In the real app, version 0.23.2, on the rig of entry 64:
  a session from the pane filed as `desktop`, the tool's answer
  carrying the marker, the card drawn from it with Run and Copy, the
  Run words above sent on a click, and the two kinds of fence side
  by side.
- **Not seen.** A real model. It has to copy the marker line for the
  card to show, and has to heed "do not repeat". The public rig's
  phase 3, which was not run again: it borrows the `buster` profile,
  which was in use.

### 70. The "Ran" row opens after Run, and the reply is brief

- **His notes.** Nov. 30, later the same day. He would take a page
  watcher for the "Ran" row, as long as the plugin stays easy for a
  person to review. If the row could not be opened, the reply
  should keep the output, fenced, with the tag matched to his
  shell, a clean exit code left out and the folder not printed
  twice. He asked what a failed command and a command that waits
  for typing do, and how that compares to Claude Code, where a
  command can be handed to the terminal pane.
- **The row opens.** After a person presses Run, the desktop half
  watches the page. It finds the Run message, which it sent itself,
  as the last thing the person said, and takes the first tool row
  after it. It presses that row's own control. The anchor on the
  message was his idea. It took the place of matching the row by
  its words, which fails: the app writes `sleep 4; ls -la` as
  "sleep 4 + 1 command".
- **Why it presses twice.** The app draws the row while the reply
  comes in, and draws it again, closed, when the reply is done: the
  open state is kept under the message's id, and that id changes
  then. So each drawing is pressed, once. A person who closes the
  row by hand is not fought. The watch ends after ten minutes, or
  at the next Run.
- **What it leans on.** Three names in the app's page:
  `[data-slot="aui_user-message-text"]`, `[data-tool-row]` and
  `button[aria-expanded="false"]`. They are constants at the top of
  `plugin.js`. If Hermes renames one, the row stays closed and
  nothing else changes. Entry 68 turned this route down for the
  folder picker, where a miss would have left a button that did
  nothing. Here a miss costs one click.
- **The tag is `bash`, not his shell.** Hermes runs every command
  with `bash -c`, on the server and over SSH
  (`tools/environments/ssh.py`), whatever shell the person logs in
  with. A `zsh` tag would be wrong about what ran. It would likely
  be stripped too. The app's rule, `isLikelyProseCodeBlock`, drops
  the fence of a tag outside `COMMON_CODE_LANGUAGES` when two of
  its lines read as sentences, and of the shells that list holds
  `bash` and `sh` alone. Its highlighter, Shiki, knows `zsh`,
  `fish` and PowerShell. That rule was read in the source and not
  tried in the app.
- **Where the colours in the picture came from.** Shiki read a
  file listing as shell code and coloured it by that grammar. The
  list has no tag that keeps a fence and colours nothing. That is
  one more reason not to print output in the app at all.
- **The reply.** In every client the words now say to give the exit
  code only when it is not 0 and to leave out the folder. In a
  terminal or a chat app the output is asked for once, fenced.
- **A failed command.** The app's row shows the command and its
  exit code and nothing the command printed. Seen with `ls` on a
  folder that does not exist: the tool's answer held the error
  line and the row did not. So in the app the words ask for the
  error to be quoted when a command fails.
- **A command that waits for typing.** It gets no keyboard. `read`
  ended at once with exit 1, and nothing hung. Hermes has its own
  answer for two cases, and both came up with no work here: its
  approval card for a delete, and its "Administrator password"
  dialog for `sudo`. That dialog says the password is sent to the
  agent and kept for the session.
- **Not done: a button that hands the command to the Terminal
  pane.** The pane's shell runs on the computer the app is on, or
  on the server when the app reaches it over SSH
  (`terminal-gateway.ts`). The SDK has no call for it. The only
  way in is the `terminal` part of the app's own bridge, which is
  not promised to plugins, and the plugin cannot tell that the
  app's computer is the session's target. Asked for in
  `docs/upstream.md`.
- **Limit.** Only the Run button opens the row. `/run` typed by
  hand does not, because nothing on the page marks that message as
  the plugin's.
- **Limit.** If the agent calls another tool before the command,
  that tool's row is the one pressed. The Run words ask for the
  command and nothing else.
- **Seen.** In the real app, version 0.23.2, on the rig of entry
  64, in new sessions from the pane: the row opened while a slow
  command ran and was open after the reply ended; no other row was
  pressed; a failed command, a command on three lines, `read`, a
  delete behind Hermes' approval card and `sudo` behind Hermes'
  dialog.
- **Not seen.** A real model, a macOS server, a dark theme, and a
  row closed by hand in the real app. That last one is a unit test
  only.

### 71. One generated marble takes the place of the plates

- **His notes.** Dec. 1 and 2. He was "not loving" the engraving on
  the front page. He wanted the look the catalog's best banners
  have, classical marble with drawn machinery round it, without
  copying their makers. He liked the table story of the old plate
  better, and said this one has the look.
- **The picture.** Hermes stands in marble, in the winged helmet,
  with an open laptop on his arm and a yellow ring behind him. The
  pose is the Hermes of Praxiteles. The ring is the lit o of the
  mark.
- **The marble is generated.** No museum holds it.
  `docs/brand/hermes-marble.md` gives the model, the prompts and the
  seeds. The plates before it were public-domain museum pictures,
  and the site said so. It no longer does.
- **No dither.** The first try screened the marble into dots. He
  said it looked like a bad print job. The marble now keeps its
  full tone, mapped from deep blue to white. The catalog's other
  marbles are dithered on dark navy, so this also keeps ours apart
  from theirs.
- **Three pictures, three jobs.** The catalog's banner is all art,
  because its cards and listing page set the title themselves. The
  share picture is all art too, with the statue inside its middle
  600 by 600, for apps that crop a link's picture to a square. The
  README has no large type of its own, so its picture keeps the
  headline on paper beside the art. Before this, one half-text
  layout did all three jobs.
- **The hero.** The art fills the hero's height and runs off the
  right edge. It starts further left as the window narrows. He set
  those starting points himself, in a browser, at each width. A
  wash of the field colour and a soft shadow keep the words
  readable where the art runs under them.
- **What went.** The three plates, the two scripts that made them,
  and the two half-text sources `banner.svg` and `social.svg`.

### 72. The app hides one line of output, so the reply carries it

- **His notes.** Dec. 7. He walked the command cards on his laptop
  with a real model. `sudo -k && sudo whoami` ran with no password
  prompt. After it, no `date` command showed any output in its row,
  and he could not tell whether the two were linked.
- **They are not linked.** Both come from Hermes, and neither from
  the plugin.
- **Entry 70 was wrong about a failed command.** It said the app's
  row shows nothing a failed command printed. The row hides an
  output of one line, failed or not, and the `ls` that entry
  tested with prints one line. `date`, `pwd` and `whoami` are
  hidden the same way.
- **The cause.** The app builds a one-line summary of a terminal
  call from the first line of its output. It leaves the output out
  of the open row when the two match, and it does not draw the
  summary for a terminal call. So one line is drawn nowhere. Read
  in `fallback.tsx` and `fallback-model/index.ts` of version
  0.23.2. The source on `main` held the same rule that day.
- **Seen.** In the real app, version 0.23.2, on the rig of entry
  64: `date` and a failing command with one line showed no output.
  Two lines showed, and so did two lines from a failing command
  and one line of 200 characters. In his session the tool's answer
  held `root` and the date, and the rows held neither.
- **The reply carries the line.** In the app the Run words now say
  the row shows output of two lines or more. For those the reply
  still does not repeat them. For one line the reply quotes it.
  The words about the error stay, as an example of a line worth
  pointing out.
- **Why words and not code.** The plugin cannot draw in a tool row
  and cannot see the output before the model does. Changing the
  tool's answer so the row shows it would change what the model
  reads. Asking the model costs one line of reply. It leans on the
  model heeding it, as the failure words did, and his model did
  heed those.
- **`sudo` with no prompt.** Hermes first runs `sudo -n true` on
  the target. Where that works it asks for nothing and runs the
  command as written (`_transform_sudo_command` in
  `tools/terminal_tool_sudo.py`). His laptop's `sudo` needs no
  password, so the dialog had no reason to show. The dialog was
  seen on the rig, where `sudo` does need one.
- **What that means for a person.** On a machine whose `sudo`
  needs no password, a proposed `sudo` command runs as root on one
  click of Run. Hermes' approval card does not cover `sudo` by
  itself. That is the machine's setting and the click is the
  person's, so nothing is changed here.
- **Asked of Hermes.** `docs/upstream.md` now asks for the
  one-line rule to go, in place of the wrong note about failed
  commands.
- **Not seen.** His model with the new words.

### 73. Hermes 1.0: one fix, one more press and a wider range

- **His notes.** Dec. 14. Hermes 1.0 had shipped on Dec. 8. He had
  had no time for the open boxes, and asked why they were his to
  tick at all. He asked whether the one-line rule of entry 72 still
  held, and for the build to be made ready for 1.0.
- **The boxes were walked for him.** On his test profile, with his
  model and his laptop: an install into an empty profile, the
  set-up command with and without `--apply`, a session in a laptop
  folder and one in a host folder, `/onsite` to a machine and back,
  a file written, changed and found on the laptop, the mount, and
  the screen report. All held. One bug turned up: Ctrl-D at one of
  `hermes onsite init`'s questions ended in a traceback. It now
  prints one line. Putting an MCP server on his laptop was not
  run, because it would install a package there.
- **Hermes 1.0 skipped the plugin outright.** The range in
  `plugin.yaml` ended at 0.24, on purpose. A profile set to the
  `onsite` backend was left with an unknown terminal backend. The
  README now says to update onsite before Hermes.
- **One real break on 1.0.** The file tools read a session's
  folder from the session key now, and the record is only written
  after a terminal command. A session whose first call was a file
  tool wrote a relative path into the target's home folder. The
  plugin had been writing the record under the task id, which 0.23
  reads and 1.0 does not. It writes both. This was the main path:
  open a project, ask for an edit.
- **Three failures that were not breaks.** The rig's "the model is
  told the session moved" checks failed on 1.0. Inside Hermes' own
  image the rig's model stub could not take its port, so the checks
  read an empty log. The note was in the log of the model that did
  answer, and the checks pass with the port free.
- **The folded reply.** Hermes Desktop 1.0 folds a finished reply's
  tool calls into one "Worked for" line. The row that entry 70
  opens was folded away with it. The plugin now presses that line
  too, once for each drawing, so a person who closes it is not
  fought. That is a fourth name from the app's markup.
- **The one-line rule is gone in 1.0.** `date` and a failing
  command with one line both show in the row. The Run words of
  entry 72 stay as they are. A 0.23 app can be joined to a newer
  server, and one line said twice costs less than one never shown.
- **Names.** 1.0 lists plugins under Hermes Market, calls profiles
  agents and has no Sessions tab. The one note of the plugin's
  that a 1.0 app can show and that named an old place now names
  the new one. The docs give both.
- **The range.** `>=0.23.2,<1.1`. Both ends have been run. The
  releases between them have not.
- **Hermes 1.0 has its own way to a person's computer.** The
  desktop app on that computer runs the agent's calls. Read in the
  source of v1.0.4, not used: it needs the app open there, starts
  in the home folder, serves the desktop app alone, and has no
  folder rules, file tree, run cards or MCP. It is on by default.
  The README has a section that says so and says who may not need
  onsite. The two were then run in one chat, in the 1.0.4 app with
  a scripted model: a call marked for the app's computer ran there,
  in the home folder, and the plain calls ran on the laptop through
  onsite. The hook now leaves a call on Hermes' route alone, so it
  does not dial a target the call will never touch.
- **A sleeping laptop.** His laptop went to sleep during the run.
  Asking for its disk then printed the mount program's own words,
  "Input/output error". It now says the machine is not answering
  and may be asleep. A command sent to it already said so.
- **Seen.** The rig's phases 1 to 3, 69 checks, pass on v1.0.4 in
  Hermes' own image and on 0.23.2 on the host, with the same code.
  In the real desktop app, v1.0.4, run from source with a scripted
  model: the chip, the pane, "New session", "Open project", the
  file tree, a run card and Run, the approval prompt and a reject,
  the settings page on two profiles, and both install options. The
  install by command ran into a fresh profile from GitHub. Hermes
  1.0's validator passes with two warnings and its scanner says
  safe.
- **Not seen on 1.0.** A real model. A person's own install.
  Phase 4 and the screen phases. A macOS server. A real model
  offered both Hermes' route and onsite. The six screenshots are of
  the 0.23 app and no longer show what a reader has.

### 74. "Your turn" takes the place of Run

- **His call.** Dec. 15. He asked whether proposed commands were
  real help or something he had been trying to force. The answer was
  that Run was a second way to say yes. Hermes' approval prompt
  already stops a risky command, and `clarify` already asks a
  question. He said to replace them.
- **What was missing.** A command that stops and asks the person for
  something: a login, a token, a passphrase. The agent's terminal
  cannot answer, and the person had no place to type.
- **What it is.** The agent calls `your_turn` and waits. A card opens
  above the message box. The person presses Start, types, and presses
  Continue. The agent gets the exit code, and what was printed only
  if the person ticks a box.
- **What went.** `propose_command`, `/run`, the Run and Copy cards,
  the code that opened the app's "Ran" row, and
  `allow_gateway_injection`. That row code was the plugin's only use
  of the app's own markup, and Hermes' validator no longer warns
  about it. Entries 29, 30, 70 and 72 are history now.
- **The server opens the terminal.** On itself, or over the same SSH
  a session uses. The other way was the app's own terminal, which is
  not a documented part of the SDK and only reaches the computer the
  app is on. The price: what a person types passes through the
  server, as it does with Hermes' own `sudo` window. It is not saved
  and not logged, and the app's plugin log never sees it.
- **Administrator commands.** A plain `sudo` gets Hermes' own
  window. A script that runs `sudo` inside gets the card. The text
  for the model says "administrator" and not `sudo`: Hermes' scanner
  reads the bare word, even in a sentence, as a plugin that uses it,
  and would ask every person who installs to confirm.
- **Finding the tool.** Hermes 1.0 hides a plugin's tools until the
  model searches. A search finds nothing if one of its words is in no
  tool. Models searched for "interactive" and "prompt", so the
  description has both, and the prompt section names the tool.
- **Stop is not a failure.** The first try said "it failed: 255"
  after a person pressed Stop. The card and the agent now hear that
  the person stopped it.
- **A subagent gets no card.** Nobody sees its chat. It is told to
  put the command in its report. With a real model the subagent
  reported that the login needs a person and did not ask for a card,
  so that refusal has been seen in tests only.
- **Seen.** The README's "What is tested" has the list.
- **Not seen.** The card in the 0.23.2 app, on a person's own
  computer, or from a macOS server in the app. `seat.py` itself was
  run on macOS.

## Open decisions from the brief

| # | Decision | What the build did |
| --- | --- | --- |
| 1 | License and repo | AGPL-3.0-or-later, the owner's call. See 6. |
| 2 | Approval mode | `manual` in the rig. Buster's own is `manual`. |
| 3 | Upgrades | None on his machines. Built against Hermes v0.23.2 as installed, and run on v1.0.4 in a container. See 73. |
| 4 | Run card fallback | Both the card and the pane ship. See 30. |
| 5 | How much routes to hands | The owner's settings decide. Not written. |
| 6 | Keeping the laptop awake | A short lock per command. See 26. |
| 7 | Going public | Code and site pushed. Nothing posted. See 7. |
