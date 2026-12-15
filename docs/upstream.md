# Upstream drafts

Drafts only. Nothing here has been posted. Each one is written so the
owner can paste it, edit it or drop it.

All findings are from Hermes v0.23.2, commit `ae2a81ccc0`, read from
source and then measured on a running install. Each was read again
against Hermes v1.0.4 on Dec. 14, 2026 only where a section says so.

## Draft comment for issue #104163

*Workspace bindings for provider plugins.*

> I built a terminal backend plugin that routes each session to a
> named machine by the session's folder. Notes on what the seam gave
> me and what it did not, in case they help scope this.
>
> **What worked.** `hermes_cli.plugin_session.session_cwd()` is
> readable inside `create_environment()`, and the environment is
> cached per session key. Those two facts are enough to bind a
> session to a target once and keep it there.
>
> **What the `cwd` argument is.** For a gateway-owned CLI or TUI
> session it was a placeholder (`~` from `default_cwd`), not the
> folder the client was opened in. Desktop explicit picks and the ACP
> adapter do pass the real folder. A plugin cannot tell the two cases
> apart from the argument alone.
>
> **Gaps I hit:**
>
> 1. **Slash commands get no folder.** `_hm_run_plugin_handler` binds
>    `HERMES_SESSION_*` but not the session policy, so
>    `session_cwd()` is empty in a plugin command for a local
>    session. A `/where` style command has to remember the folder
>    from an earlier tool call. Passing `cwd` alongside `session_id`
>    and `session_key` would close it.
> 2. **`on_session_open` fires without the folder in scope.**
>    `_deliver` holds `policy.cwd` but passes only `session_id`,
>    `platform` and `reason`.
> 3. **The prompt-time probe is cached per backend, not per
>    session.** The cache key is `(home, env_type, TERMINAL_CWD)`. A
>    backend with more than one machine behind it gets one OS line
>    reused across sessions. I declined the probe and added a prompt
>    section instead. A per-session key, or a provider flag to skip
>    the probe, would be cleaner.
> 4. **`is_remote` is per backend.** With some targets remote and one
>    local, the prompt's "not on the machine where Hermes itself
>    runs" is wrong for the local target.

## Draft comment for issue #1855

*Multi-backend terminal.*

> A data point from building one backend that serves several
> machines itself, because `terminal.backend` is one setting.
>
> It works, but three things in core key on the backend *name*
> `local` rather than on what the environment is, so a plugin
> backend that returns a `LocalEnvironment` does not get them:
>
> - `self_repo_block` and `locked_skill_block` in
>   `_pre_exec_block` (`env_type == "local"`).
> - `execute_code` treats any backend other than `local` as remote.
> - `terminal_uses_host_cwd` in `gateway/session_policy.py` is true
>   only for `local` and mounted docker, so a launch folder is not
>   registered as the terminal's folder.
>
> `env_uses_host_filesystem(env)` already asks the environment
> instead of the name. The same question for those three would let a
> routing backend keep the host guards for its host target.

## Possible new issues

### ACP edit approval resolves paths on the host with no task id

`acp_adapter/edit_approval.py`, `_required_path`:

```python
from tools.file_tools_paths import _resolve_path_for_task
return str(_resolve_path_for_task(path))
```

Two effects with any remote backend, the built-in `ssh` included:

- The task id defaults to `default`, so a relative path is anchored
  on a folder record that the session never wrote. With an SSH
  environment live it resolves against `~`. The approval title then
  shows the wrong path, for example `~/note.txt` for a file the tool
  goes on to write in the session folder.
- `_read_text_if_exists` reads the file from the host filesystem. For
  `patch`, a file that only the remote has is "Failed to read file",
  and the edit is denied before the user is asked.

Seen as: `patch failed: Edit approval denied: could not prepare diff
(Failed to read file: /home/dev/rig-note.txt)`, with the file present
on the target at `/home/dev/Development/sample/rig-note.txt`.

A fix would pass the session's task id and read through the
environment when it does not use the host filesystem.

### The terminal and the file tools key the folder record differently

The terminal tool records a session's folder under the approval
session key (`record_session_cwd(session_key, ...)` in
`terminal_tool_result.py`). The file tools look it up under the task
id (`_ssh_remote_anchor(task_id)` and
`_authoritative_workspace_root(task_id)`).

In a gateway session the two differ: the task id is the session id
and the session key is the route key. So after `cd project` in the
terminal, `write_file("note.txt")` on an SSH backend lands in `~`.

Seen as: `write_file` reporting `/home/dev/rig-note.txt` right after
a terminal call reported `cwd: /home/dev/Development/sample`.

Hermes 1.0 fixed the mismatch: both now read the session key
(`tool_session_cwd` in `tools/terminal_tool.py`). One gap is left in
v1.0.4. The record is written after a terminal command, so a session
whose first call is a file tool has none, and
`_ssh_remote_anchor` falls back to `~` even though the live
environment's `cwd` is the session's folder. Seen as: a session
opened in `/home/you/Development/api` whose first call was
`write_file("rig-note.txt")` wrote `/home/you/rig-note.txt`. The
plugin writes the record itself before each file tool, on both
versions.

Asked for, on 1.0: fall back to the live environment's `cwd` before
`~` when the session has no record yet.

### File-path rules are chosen from the environment's class name

`_terminal_env_type_for_task` in `tools/file_tools_paths.py` picks
`ssh`, `local`, `docker` and so on by substring match on the class
name, before it looks at the stamped backend name.

This is the only per-environment switch for path rules, and a plugin
can only reach it by naming its class to match. A declared attribute
on the environment, in the spirit of `uses_host_filesystem`, would
make it a contract. On a macOS host the difference is not cosmetic:
host rules call `Path.resolve()`, and `/home` is a symlink there, so
every `/home/...` path is rewritten before it is sent to a Linux
target.

### The plugin docs give the wrong result key

`website/docs/developer-guide/terminal-environment-plugin.md` says
`execute` returns `{"output", "exit_code"}`. Core reads `returncode`
(`terminal_tool_result.py`, `file_operations.py`). An environment
written to the docs reports every command as exit 0.

### A plugin's test rig can make the plugin uninstallable

`plugin_guard` scans every file in a plugin's tree, and the pattern
for the per-user SSH key file is `critical`, which `--force` does not
override. A test container's entrypoint that writes that file blocks
`hermes plugins install` for the whole plugin. `tests/` trees are
stepped down one level, but a rig outside `tests/` is not. Either
documenting which folders are exempt, or stepping down any path a
manifest lists as test-only, would help plugin authors.

### A plugin installed from a subfolder is listed as "provenance: drift"

`hermes_cli/plugins_provenance.py` sorts an installed plugin by two
facts: whether Hermes has an install record for it, and whether its
folder holds a `.git`. A record with no `.git` is called drift, "flagged
with a reinstall remedy".

An install from one folder of a repository
(`hermes plugins install owner/repo/subdir`, or a catalog entry with
`subdir`) publishes only that folder, so it never has a `.git`. Every
such plugin is listed as drift from the moment it is installed.

Seen as: `provenance: drift` under the plugin in `hermes plugins
list`, right after a clean `hermes plugins install
saxby-tools/hermes-onsite/onsite` into an empty home. To a new user
it reads as tampering.

The record already holds the source with its `#subdir` and the exact
revision. Treating a record whose source names a subfolder as a git
install would fix the label.

### A plugin cannot open the app's folder picker

The desktop app has a picker for a folder on the backend, behind
"Open folder as project" and "Change working directory"
(`right-sidebar/files/remote-picker.tsx`). A plugin cannot open it.
`workspace.openFolder` is not in `PLUGIN_APP_ACTIONS`, and the SDK's
own `ctx.files.requestFolder` picks on the computer the app runs on,
not on the backend, and grants the plugin the folder.

A plugin that starts a session in a folder the backend can see has
to draw a folder tree of its own, a second one beside the app's. It
cannot borrow the app's either. The SDK lends more than 30 parts,
`Codicon`, `Button` and `Tip` among them, but not the Files pane's
`ProjectTree` and not the `SidebarPanelLabel` above it. A runtime
plugin may import only the SDK and React, so `react-arborist` is out
of reach too. The tree ends up as the Files pane's class names
copied by hand, which holds until one is renamed.

Asked for: an SDK call that opens the app's backend picker at a
folder the plugin names and returns the path picked, with no grant.
Or `workspace.openFolder` with a start folder, so the app's own
"Open folder as project" can begin somewhere useful. Failing both, a
folder tree in the SDK that takes its rows from the plugin.

### `ctx.session_surface()` is empty in the desktop app on a server

Its docstring promises `desktop` for a session in the app. On a
backend the app reaches over the network it answers with an empty
string. `tui_gateway/server.py`, `_set_session_context`, sets the
session's `source` and no `platform`, and `session_surface()` reads
the launch policy or `HERMES_SESSION_PLATFORM`, neither of which is
there. `tools/connectors/gateway/config.py` already reads
`HERMES_SESSION_SOURCE` second. A plugin has to do the same to know
it may write a transcript directive. Seen in 0.23.2.

Asked for: `session_surface()` falls back to the session's source,
as the connector code does.

### A session a plugin creates is filed as a terminal session

`session.create` with no `source` is filed under the backend's own
default, `tui`, on a backend with no `HERMES_DESKTOP` set. The app
sends `source: 'desktop'` on its own requests
(`session-create-request.ts`). A plugin that calls `session.create`
through the SDK has to know to add it. Without it the session lacks
the app's own toolsets and is never told it is in the app.

Asked for: the SDK adds the app's label to a `session.create` that
names none. Or the plugin docs say to send it.

### A plain code fence of command output is drawn as running text

`isLikelyProseFence` in `lib/markdown-code.ts` strips the fence from
a block with no language tag, or `text`, when it has three or more
lines that read as sentences and no code tokens. The output of `ls
-la` meets that. The lines lose their fixed-width type and their
columns. The veto for structured text does not catch it: no line is
indented, and a line that ends in ` .` counts as a sentence end. A
fence tagged `bash` is left alone, so a plugin has to ask the model
for that tag on output that is not shell.

Asked for: lines that start with a file mode (`drwxr-xr-x`,
`-rw-r--r--`) or `total N` count as structured text. Or a fence the
model wrote is never unwrapped once it holds more than a few lines.

### A plugin cannot open a tool row

A tool row in the transcript starts closed unless it holds a file
change (`components/assistant-ui/tool/fallback.tsx`, `defaultOpen`).
Its open state is in `store/tool-view.ts`, and the SDK does not
export `setToolDisclosureOpen`. A plugin whose button asks the agent
to run a command cannot show that command's output without asking
the model to print it again.

The plugin now watches the page and presses the row's own control,
which leans on three names in the app's markup. The state is kept
under the message's id, and that id changes when the reply ends, so
a row opened while the reply comes in closes again and has to be
pressed a second time.

Hermes Desktop 1.0 adds a second closed door. When a reply ends,
its tool calls fold into one "Worked for" line
(`components/assistant-ui/thread/turn-work-fold.tsx`), and the row
is not on the page until that line is opened. The plugin presses
that line's control too, which is a fourth name in the app's markup:
`[data-slot="aui_turn-work-summary"]`. Seen in v1.0.4.

Asked for: a way for a tool call a person asked for by a click to
start open. Or `setToolDisclosureOpen` in the SDK. And an open row
that stays open, and unfolded, when the reply ends.

### A terminal row hides an output of one line

An open terminal row shows the command, the exit code and the
output. When the output is one line of 160 characters or fewer, it
shows the command and the code alone. `date`, `pwd`, `whoami` and
most one-line errors all land there, so a person has to ask the
agent what the command said, or the plugin has to ask the model to
quote it.

Seen in Hermes Desktop 0.23.2: `date` and `echo only >&2; exit 3`
showed no output. `echo one; echo two`, the same with `exit 3`, and
one line of 200 characters all showed theirs. The exit code plays
no part. The source on `main` held the same rule on Dec. 7, 2026.

The cause, read in
`apps/desktop/src/components/assistant-ui/tool/fallback.tsx`:
`showDetail` is false when `looksRedundant(view.subtitle,
view.detail)` is true. For a terminal call the subtitle is the
first line of the output (`toolSubtitle` in
`fallback-model/index.ts`), so a one-line output always matches it.
The row's header does not draw that subtitle for a terminal call,
so the line is drawn nowhere.

Asked for: leave the subtitle out of that check for a terminal
row, or draw the subtitle.

Fixed in Hermes Desktop 1.0. In v1.0.4 the check matches the detail
against the title alone, and the comment beside it names this case.
Seen there on Dec. 14, 2026: `date` and `echo only >&2; exit 3` both
showed their one line. Nothing to send. The plugin still asks the
model to quote a one-line output, because a 0.23 app can be joined
to a newer server, and the plugin does not yet tell the two apart.
On 1.0 that costs one repeated line.

### A plugin cannot hand a command to the Terminal pane

A command that waits for typing cannot run through the terminal
tool: it gets no keyboard and ends at once. The app has a Terminal
pane with a real shell, but the SDK has no call that opens a tab
there or puts a command in it. The app's own bridge has a
`terminal` part, and catalog rule 8 warns about the raw bridge.

Asked for: an SDK call that opens a Terminal tab with a command
typed in and not yet run, so the person presses Enter.

### A plugin's REST call cannot name a profile

`ctx.rest` sends a request to the profile the app is on
(`api/plugins.ts`, `profileScoped()`). The app's own settings pages
have an "Applies to" row and name the profile on each request. A
plugin's settings page cannot do the same inside the SDK: the only
door that takes a profile is the raw `window.hermesDesktop.api`,
which catalog rule 8 warns about.

Asked for: a `profile` option on `ctx.rest`, limited to the
plugin's own namespace as the call already is.

