/**
 * onsite: the Hermes Desktop half.
 *
 * Five features, each in its own labeled section so one can be
 * dropped without touching the others:
 *
 *   1. STATUS CHIP     where this session's tools run, and whether that
 *                      machine answers right now
 *   2. PANE            the machines, and the commands you were handed
 *   3. YOUR TURN       a command the agent hands you, as a card above
 *                      the message box: start it, type what it asks
 *                      for, and hand it back
 *   4. NEW SESSION     start a session on a machine, in the folder
 *                      where its disk is mounted, from the pane
 *   5. SETTINGS PAGE   turn onsite on, and add, edit, test and remove
 *                      machines, for the profile picked on the page
 *
 * The desktop loader takes one plain ESM file. Only three imports
 * resolve, there is no build step, and UI is jsx() calls.
 *
 * Everything from the SDK is read off the namespace import below and
 * checked before use. A named import of something an older app does
 * not export would stop the whole file from loading.
 *
 * Install: copy this file to
 *   <hermes home>/desktop-plugins/onsite/plugin.js
 * on the machine that runs Hermes Desktop. The folder name must stay
 * `onsite`, because the app uses it to reach the plugin's
 * routes on the host.
 */

import * as sdk from '@hermes/plugin-sdk'
import { useEffect, useRef, useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

/* ------------------------------------------------------------------ */
/* Constants                                                           */
/* ------------------------------------------------------------------ */

const ID = 'onsite'
// The name on the app's own Plugins page. The agent plugin's card
// there reads "onsite" and the screen backend's "onsite-screen", so
// this one says which part it is.
const NAME = 'onsite-desktop'

// The label the app puts on every session it starts. A session
// started with no label is filed as a terminal session. It then
// lacks the tools Hermes gives the app's own sessions, and the host
// shows no card in the chat, because a terminal cannot
// draw one. Seen in Hermes 0.23.2.
const SESSION_SOURCE = 'desktop'

// The host's words for where a command it handed you stands. The same
// as the STATUS names in turns.py.
const TURN_WAITING = 'waiting'
const TURN_RUNNING = 'running'
const TURN_ENDED = 'ended'
const TURN_DONE = 'done'
const TURNS_OPEN = [TURN_WAITING, TURN_RUNNING, TURN_ENDED]

const TURN_WORDS = {
  [TURN_WAITING]: 'waiting for you',
  [TURN_RUNNING]: 'running',
  [TURN_ENDED]: 'ended',
  skipped: 'skipped'
}

// How often the host is asked for new cards, and how often a running
// command is asked what it shows. Both read what the host already has
// and log in to no machine.
const TURNS_POLL_MS = 2000
const LOOK_POLL_MS = 400

// How many past commands the pane lists.
const TURNS_LISTED = 8

const PANE_ID = 'pane'

const POLL_MS = 5000
const REQUEST_TIMEOUT_MS = 8000
const COPIED_MS = 1500

// A request for a profile the app is not on may have to start that
// profile's server first.
const SCOPED_TIMEOUT_MS = 30000

// Hermes refuses a title that another session already has. A second
// session on the same machine gets a number after its title. The
// refusal has no code of its own, so it is known by its words.
//
// The number is looked up first, and the tries after it are the
// safety net. They are many on purpose. Hermes' lookup does not see a
// session that was archived, yet its title is still taken, so the
// lookup can say "free" for a run of titles that are all refused.
const TITLE_TRIES = 50
const TITLE_SEARCH_LIMIT = 65536
const TITLE_TAKEN = /already in use/i

// Hermes' words when a folder is filed under Projects a second time.
const PROJECT_EXISTS = /already belongs to project/i

// Where the app keeps its "show every profile's sessions" switch.
// The plugin SDK has no call that reads it.
const ALL_PROFILES_KEY = 'hermes.desktop.showAllProfiles'

// The name Hermes gives the profile that has no name of its own.
const DEFAULT_PROFILE = 'default'

// Where the app lists its plugins. Hermes Desktop 1.0 moved the list
// and renamed it. Its plugin kit gained `gatewayProfile` in the same
// release, which is how the two apps are told apart.
const PLUGIN_LIST_OLD = 'Capabilities, Plugins'
const PLUGIN_LIST = 'Hermes Market, Plugins'
const ATOM_NEW_IN_ONE = 'gatewayProfile'

// How the app reports a route that the host does not have.
// The status code alone, not the same digits inside a longer number
// such as a session's id.
const NOT_FOUND = /(^|\D)404(\D|$)/

const AREA_CHIP = 'statusBar.right'
const AREA_PANES = 'panes'
// The strip above the message box. The SDK names it, and the plain
// name is kept for an app whose SDK does not.
const AREA_CARD = sdk.COMPOSER_AREAS?.top ?? 'composer.top'

const CHIP_ORDER = 120

// Settings, Plugins: one entry named for the plugin, and one page.
const SETTINGS_PAGE_ID = 'onsite'
const SETTINGS_PAGE_TITLE = 'Onsite'
const SETTINGS_PAGE_ICON = 'remote'

// Where the app's router finds that page.
const SETTINGS_ROUTE = `/settings?tab=plugins&plugin=${ID}`

// What the host says about the profile as a whole. The same words as
// the STATE_ names in api.py. An older host says none of them.
const STATE_OFF = 'off'
const STATE_EMPTY = 'empty'
const STATE_BROKEN = 'broken'

// Hermes' own terminal backend, the one a profile has when it names
// none. The same as PLAIN_BACKEND in runtime.py.
const PLAIN_BACKEND = 'local'

const KIND_SSH = 'ssh'
const KIND_LOCAL = 'local'

// The same words as LOCAL_LABEL in config.py. Never "this machine":
// the app is often open on a different computer than Hermes.
const LOCAL_LABEL = 'Hermes server'

// How a machine's screen is reached. `auto` is what the host assumes
// when the setting is absent, so it is saved as an empty value.
const SCREEN_AUTO = 'auto'
const SCREEN_ROUTES = [
  [SCREEN_AUTO, "Hermes' driver if it is installed there, else screen sharing"],
  ['driver', "Hermes' driver, installed on that machine"],
  ['sharing', "The machine's own screen sharing"]
]
// The host's settings for a screen. A machine Hermes runs on keeps
// Hermes' own, so these are dropped for it.
const SCREEN_KEYS = ['screen', 'screen_port']

// The host's error for a mount it refuses says to set this. A server
// in Hermes' own container image has no usual place at all, so the
// form must offer it.
const MOUNT_LABEL =
  'Folder on the server for its files (leave empty for the usual place)'
const MOUNT_EXAMPLE = '/mnt/onsite/laptop'

const INPUT_CLASS =
  'w-full rounded border border-(--ui-border) bg-transparent px-2 py-1 ' +
  'text-[0.8125rem]'

// The app's own class for words that say something is wrong. A class
// the app does not use itself has no styles here: this file is loaded
// as it is, with no build step. So a field in error gets its border
// from a style, not from a class.
const ERROR_TEXT_CLASS = 'text-destructive'
const ERROR_COLOR = 'var(--color-destructive, #f85149)'
const GOOD_COLOR = 'var(--ui-success, #3fb950)'

const TONE_ERROR = 'error'
const TONE_GOOD = 'good'
const TONE_PLAIN = 'plain'

// The same rule as TARGET_NAME_RE and RESERVED_TARGET_NAMES in
// config.py. The form says it in plain words before the host has to.
const NAME_RULE = /^[a-z][a-z0-9-]{0,31}$/
const RESERVED_NAMES = ['auto']
const FIRST_NAME = 'laptop'

const PORT_MIN = 1
const PORT_MAX = 65535

// The order the form shows its fields in. The first one in error
// takes the keyboard.
const FIELD_ORDER = ['name', 'host', 'user', 'port', 'key', 'mount']

const REQUIRED_MARK = ' *'
const REQUIRED_NOTE = 'A field marked * is needed.'

const EMPTY_MACHINE = {
  name: '',
  kind: KIND_SSH,
  host: '',
  user: '',
  port: '',
  key: '',
  prefixes: '',
  mount: '',
  screen: SCREEN_AUTO,
  isDefault: false,
  wasDefault: false,
  isNew: true,
  madeKey: '',
  keyCard: null
}

// The app's own chip for its "Applies to" row in Settings, class for
// class, so the row on this page looks like the one on the app's.
const CHIP_CLASS =
  'rounded-full border px-3 py-1 ' +
  'text-[length:var(--conversation-caption-font-size)] transition'
const CHIP_ON_CLASS =
  'border-(--ui-stroke-secondary) bg-(--ui-bg-tertiary) ' +
  'text-(--ui-text-primary)'
const CHIP_OFF_CLASS =
  'border-(--ui-stroke-tertiary) bg-(--ui-bg-quinary) ' +
  'text-(--ui-text-tertiary) hover:bg-(--chrome-action-hover)'

const DEFAULT_MEANING =
  'The default machine runs every session whose folder belongs to ' +
  'no machine.'

// The two parts of the plugin are installed apart and can be of
// different ages. A page that loaded its list from a host that then
// has no route for a button is talking to an older host.
const OLDER_HOST =
  'The onsite on the Hermes server is older than this part of it ' +
  'and cannot do that yet. Update it on the server: hermes plugins ' +
  'update onsite'

// What `ssh` says when the machine would not take the key.
const KEY_REFUSED = /permission denied/i
const KEY_NOT_LET_IN =
  ' The machine has not let the key in yet. Add the key shown under ' +
  'the key file to it, then test again.'

// Where the guide says how a person adds a key to their own account.
// The steps are there and not here on purpose. Hermes will not
// install a plugin that carries a command which adds a key to an
// account, and it is right not to. See keys.py.
const KEY_GUIDE_URL =
  'https://saxby-tools.github.io/hermes-onsite/docs/guide/' +
  '#give-the-server-a-key'
const PANE_WIDTH = '280px'

// The two buttons under a machine, joined into one bar. The shape is
// set by style and not by class: a class the app does not use itself
// has no styles here, and a bar that fell apart would be two buttons
// of odd sizes.
const GROUP_STYLE = { display: 'grid', gridTemplateColumns: '1fr 1fr' }
const GROUP_FIRST_STYLE = {
  borderTopRightRadius: 0,
  borderBottomRightRadius: 0
}
const GROUP_LAST_STYLE = {
  borderTopLeftRadius: 0,
  borderBottomLeftRadius: 0,
  borderLeftWidth: 0
}

// A dot on the text's baseline reads as low. This lifts it to the
// middle of the small letters.
const DOT_NUDGE_STYLE = { transform: 'translateY(-1px)' }

const DEFAULT_TAG_CLASS = 'shrink-0 whitespace-nowrap'

// A folder whose name starts with this is hidden until asked for, as
// in a file manager.
const HIDDEN_MARK = '.'

// The folder tree is drawn with the parts of the app's own Files
// pane: its icon component, its class names and its colours. The app
// gives a plugin no tree to embed, so these are copied from
//   apps/desktop/src/app/right-sidebar/files/tree.tsx
//   apps/desktop/src/app/shell/sidebar-label.tsx
// in Hermes 0.23.2. Every colour is one of the app's own variables,
// so a theme changes the tree as it changes the Files pane. If the
// app renames a class, the tree loses that bit of polish and still
// works: the sizes that must hold are set by style below.
const TREE_ROW_CLASS =
  'row-hover flex w-full shrink-0 select-none items-center gap-1 ' +
  'border border-transparent px-3 text-left text-xs font-normal ' +
  'leading-(--file-tree-row-height) text-(--ui-text-secondary) ' +
  'hover:text-foreground'
const TREE_ROW_PICKED_CLASS =
  'bg-(--ui-row-active-background) text-foreground'
const TREE_NOTE_CLASS =
  'flex w-full shrink-0 select-none items-center gap-1 border ' +
  'border-transparent px-3 text-xs font-normal italic ' +
  'leading-(--file-tree-row-height) text-muted-foreground/70'
const TREE_ICON_CLASS =
  'flex w-3.5 shrink-0 items-center justify-center ' +
  'text-(--ui-text-tertiary)'
const TREE_NAME_CLASS = 'min-w-0 flex-1 truncate'

const TREE_HEAD_CLASS = 'flex h-7 shrink-0 items-center gap-0.5 px-2.5'
const TREE_LABEL_CLASS =
  'flex min-w-0 flex-1 items-center gap-2 pl-2 text-left ' +
  'text-[0.64rem] font-semibold uppercase tracking-[0.16em] ' +
  'text-(--theme-primary)'
const TREE_LABEL_DOT_CLASS =
  'dither inline-block size-2 shrink-0 rounded-[1px]'
const TREE_LABEL_TEXT_CLASS = 'min-w-0 truncate leading-none'
const TREE_ACTION_CLASS =
  'inline-flex size-6 shrink-0 items-center justify-center ' +
  'rounded-[4px] text-(--ui-text-secondary) ' +
  'hover:bg-(--chrome-action-hover) hover:text-(--ui-text-primary) ' +
  'disabled:pointer-events-none disabled:opacity-40'
const TREE_ACTION_ON_CLASS = 'text-(--ui-text-primary)'
const TREE_PATH_CLASS = 'min-w-0 break-all text-xs text-muted-foreground'

// The Files pane's own sizes: a row's height, how far a level steps
// in, and where the first level starts.
const TREE_ROW_HEIGHT = 'var(--file-tree-row-height, 1.375rem)'
const TREE_INDENT_PX = 10
const TREE_INSET_PX = 17
const TREE_ICON_SIZE = '0.875rem'
const TREE_NOTE_ICON_SIZE = '0.75rem'
const TREE_ACTION_ICON_SIZE = '0.8125rem'

// The pane has a margin of its own (the p-3 in PANE_CLASS). The tree
// runs through it to both edges, as the Files pane's rows do.
const TREE_BLEED_STYLE = { marginLeft: '-0.75rem', marginRight: '-0.75rem' }
// A long tree scrolls inside half the window's height, so the buttons
// under it stay in reach.
const TREE_SCROLL_STYLE = { maxHeight: '50vh', overflowY: 'auto' }

const ICON_FOLDER = 'folder'
const ICON_FOLDER_OPEN = 'folder-opened'
const ICON_LOADING = 'loading'
const ICON_PROBLEM = 'warning'
const ICON_UP = 'arrow-up'
const ICON_HIDDEN_SHOWN = 'eye'
const ICON_HIDDEN_KEPT = 'eye-closed'

const NOTE_LOADING = 'Loading…'
const NOTE_UNREADABLE = 'Could not be read'
const NOTE_EMPTY = 'No folders in here.'
const NOTE_ONLY_HIDDEN = 'Only hidden folders in here.'
const NOTE_MORE =
  'This folder holds more than are listed. Open a folder that is ' +
  'not here by its path, in the command palette.'
const BROWSE_FAILED = 'That folder could not be read.'

const TONE_UP = 'up'
const TONE_DOWN = 'down'
const TONE_UNKNOWN = 'unknown'

const TONE_COLORS = {
  [TONE_UP]: 'var(--ui-success, #3fb950)',
  [TONE_DOWN]: 'var(--ui-danger, #f85149)',
  [TONE_UNKNOWN]: 'var(--ui-text-tertiary, #8b949e)'
}

const REASONS = {
  override: 'set with /onsite',
  pinned: 'this session started there',
  prefix: 'the folder is under one of its prefixes',
  path_map: 'the folder is in its path map',
  mount: 'the folder is on its disk',
  default: 'no folder rule matched'
}

const EVENTS_THAT_CHANGE_STATE = ['tool.complete', 'session.info', 'gateway.ready']

const SESSION_ATOMS = ['focusedStoredSessionId', 'focusedSessionId', 'activeSessionId']

// Every line the plugin writes to the app's console starts with this,
// so the inspector's filter box can show them alone.
const LOG_TAG = '[onsite]'
const LOG_STEP = 'info'
const LOG_QUIET = 'debug'
const LOG_PROBLEM = 'warn'

// After a session is opened, what the app says it is showing is
// written at once and again after each of these waits. A file tree
// that never fills shows up here as a folder that never changes.
const AFTER_OPEN_MS = [0, 1000, 3000]

// What of the host's answer says where a session runs. The chip asks
// every few seconds, and only a change in these is worth a line.
const STATUS_KEYS = ['ok', 'target', 'connected', 'cwd', 'reason', 'error']

const TEXT_SMALL = 'text-[0.6875rem]'
const TEXT_MUTED = 'text-(--ui-text-tertiary)'

// The pane paints the same surface as the Sessions and Files panes.
// The app gives a pane no background of its own, so without this it
// shows the lighter chat surface under the darker tab strip.
const PANE_CLASS =
  'flex h-full flex-col gap-3 overflow-y-auto p-3 text-[0.8125rem] ' +
  'bg-(--ui-sidebar-surface-background)'

const BUTTON_CLASS =
  'rounded border border-(--ui-border) px-2 py-0.5 text-[0.75rem] ' +
  'hover:bg-(--chrome-action-hover) disabled:opacity-50'

const CODE_CLASS =
  'block overflow-x-auto whitespace-pre rounded bg-(--ui-surface-sunken) ' +
  'px-2 py-1 font-mono text-[0.75rem]'

// The card's command and what it prints. Both wrap, so the end of a
// long command cannot hide past the edge.
const CARD_TEXT_CLASS =
  'block overflow-auto whitespace-pre-wrap break-words rounded ' +
  'bg-(--ui-surface-sunken) px-2 py-1 font-mono text-[0.75rem]'

/* ------------------------------------------------------------------ */
/* Shared state                                                        */
/* ------------------------------------------------------------------ */

// A tiny store instead of the SDK's atom, so the file does not lean
// on one more export that an older app might lack.
function createStore(initial) {
  let value = initial
  const listeners = new Set()

  return {
    get: () => value,
    set: next => {
      value = next
      listeners.forEach(listener => listener(value))
    },
    subscribe: listener => {
      listeners.add(listener)

      return () => listeners.delete(listener)
    }
  }
}

function useStore(store) {
  const [value, setValue] = useState(store.get())

  useEffect(() => store.subscribe(setValue), [store])

  return value
}

const statusStore = createStore(null)

// How many copies of the pane are on screen now.
let openPanes = 0

// The machines a session is being started on right now. A second
// click that lands before the button greys out must not start a
// second session.
const starting = new Set()

// Set in register(). The components need the plugin context to call
// the host, and they are created outside it.
let plugin = null

/* ------------------------------------------------------------------ */
/* Logging                                                             */
/* ------------------------------------------------------------------ */

// The plugin says what it does in the app's console, so a person can
// follow a click from the button to the host and back. Open the
// inspector and type "[onsite]" in the console's filter box.
//
// Three levels. A step somebody asked for is "info". A failure is
// "warn". The poll that feeds the chip is "debug", which the inspector
// hides until its level menu has Verbose ticked.
function logLine(level, step, detail) {
  const write = globalThis.console?.[level]

  if (typeof write !== 'function') {
    return
  }

  if (detail === undefined) {
    write.call(globalThis.console, LOG_TAG, step)

    return
  }

  write.call(globalThis.console, LOG_TAG, step, detail)
}

function logStep(step, detail) {
  logLine(LOG_STEP, step, detail)
}

function logQuiet(step, detail) {
  logLine(LOG_QUIET, step, detail)
}

function logProblem(step, error) {
  logLine(LOG_PROBLEM, step, String(error?.message ?? error))
}

// Runs one call and writes what was asked, how long it took and how
// it ended. The error is passed on untouched.
async function logged(level, step, asked, call) {
  const started = Date.now()

  logLine(level, `${step}: asking`, asked)

  try {
    const answer = await call()

    logLine(level, `${step}: answered in ${Date.now() - started} ms`, answer)

    return answer
  } catch (error) {
    logProblem(`${step}: failed after ${Date.now() - started} ms`, error)

    throw error
  }
}

/* ------------------------------------------------------------------ */
/* Talking to the host                                                 */
/* ------------------------------------------------------------------ */

function joinClasses(...parts) {
  if (typeof sdk.cn === 'function') {
    return sdk.cn(...parts)
  }

  return parts.filter(Boolean).join(' ')
}

function readAtom(atom) {
  if (!atom) {
    return undefined
  }

  if (typeof atom.get !== 'function') {
    return undefined
  }

  return atom.get()
}

function hostState() {
  return sdk.host?.state ?? {}
}

// The app knows a session by more than one id. Which one matches the
// id Hermes uses differs by app version, so all of them are sent.
function sessionIds() {
  const state = hostState()
  const ids = SESSION_ATOMS.map(name => readAtom(state[name]))

  return ids.filter(id => typeof id === 'string' && id.length > 0)
}

function requestBody() {
  return {
    cwd: readAtom(hostState().cwd) ?? '',
    session_ids: sessionIds()
  }
}

// One gateway can serve several profiles, and each has its own
// plugins. The app sends a plugin's requests to whichever profile is
// active, which is not always the one the person thinks they are in.
function activeProfile() {
  const name = readAtom(hostState().profile)

  if (typeof name !== 'string') {
    return ''
  }

  return name.trim()
}

// The profile that owns the chat in view. The app's Bots tab can show
// one profile's chat while its requests still go to another.
function focusedProfile() {
  const name = readAtom(hostState().focusedSessionProfile)

  if (typeof name !== 'string') {
    return ''
  }

  return name.trim()
}

function describeMissingPlugin() {
  const profile = activeProfile()
  const focused = focusedProfile()

  if (profile === '') {
    return 'The host has no onsite plugin enabled.'
  }

  const asked =
    `The app asked the "${profile}" profile, ` +
    'which has no onsite plugin enabled.'

  if (focused === '') {
    return asked
  }

  if (focused === profile) {
    return asked
  }

  return (
    `This chat belongs to the "${focused}" profile. ${asked} ` +
    `Pick "${focused}" in the Sessions tab to see where this chat runs.`
  )
}

function errorText(error) {
  return String(error?.message ?? error ?? 'unknown error')
}

// The host answered, and has no onsite to ask. Anything else that
// goes wrong with a request is no answer at all: a server that is
// busy or restarting must not read as a plugin that is not set up.
function isMissingPlugin(error) {
  return NOT_FOUND.test(errorText(error))
}

function describeError(error) {
  if (isMissingPlugin(error)) {
    return describeMissingPlugin()
  }

  return errorText(error)
}

async function post(path, extra = {}) {
  const body = { ...requestBody(), ...extra }

  return logged(LOG_QUIET, `host ${path}`, body, () =>
    plugin.rest(path, {
      method: 'POST',
      body,
      timeoutMs: REQUEST_TIMEOUT_MS
    })
  )
}

// The same without a line in the console. What a person types into a
// command may be a password, and the console keeps every body it is
// shown. It is also used for the polls that ask several times a
// second.
function postQuietly(path, body, timeoutMs = REQUEST_TIMEOUT_MS) {
  return plugin.rest(path, { method: 'POST', body, timeoutMs })
}

function paneIsOpen() {
  return openPanes > 0
}

// An answer asked for before the pane opened has no list of machines.
// The pane keeps the list it has until the next answer brings one.
function keepRows(answer) {
  if (!answer?.ok) {
    return answer
  }

  if (Array.isArray(answer.rows)) {
    return answer
  }

  if (!paneIsOpen()) {
    return answer
  }

  return { ...answer, rows: statusStore.get()?.rows }
}

function statusSummary(status) {
  const summary = {}

  STATUS_KEYS.forEach(key => {
    summary[key] = status?.[key]
  })

  return summary
}

// The chip asks every few seconds. One line is written when the
// answer differs from the last one, not one line per poll.
function setStatus(next) {
  const before = JSON.stringify(statusSummary(statusStore.get()))
  const after = statusSummary(next)

  statusStore.set(next)

  if (JSON.stringify(after) === before) {
    return
  }

  logStep('status changed', after)
}

async function refresh() {
  if (!plugin) {
    return
  }

  try {
    // The list of machines costs the host one login to each. Only
    // the pane shows it, so it is only asked for while the pane is
    // open.
    const answer = await post('/status', { rows: paneIsOpen() })

    setStatus(keepRows(answer))
  } catch (error) {
    setStatus({
      ok: false,
      silent: !isMissingPlugin(error),
      error: describeError(error)
    })
  }
}

function windowIsHidden() {
  return globalThis.document?.visibilityState === 'hidden'
}

function refreshIfSeen() {
  if (windowIsHidden()) {
    return
  }

  refresh()
}

function notify(kind, message) {
  sdk.host?.notify?.({ kind, message })
}

async function copyText(text) {
  if (typeof plugin?.os?.writeClipboard === 'function') {
    await plugin.os.writeClipboard(text)

    return true
  }

  if (globalThis.navigator?.clipboard?.writeText) {
    await globalThis.navigator.clipboard.writeText(text)

    return true
  }

  return false
}

/* ------------------------------------------------------------------ */
/* Small shared pieces                                                 */
/* ------------------------------------------------------------------ */

function toneOf(status) {
  if (!status) {
    return TONE_UNKNOWN
  }

  if (!status.ok) {
    return TONE_DOWN
  }

  if (!status.connected) {
    return TONE_DOWN
  }

  return TONE_UP
}

function shortFolder(folder) {
  if (typeof folder !== 'string') {
    return ''
  }

  const parts = folder.split('/').filter(Boolean)

  if (parts.length <= 2) {
    return folder
  }

  return `…/${parts.slice(-2).join('/')}`
}

function stateText(status) {
  if (!status) {
    return 'checking…'
  }

  if (!status.ok) {
    return 'not set up'
  }

  if (!status.connected) {
    return `not reachable (${status.detail || 'no answer'})`
  }

  if (status.kind === 'local') {
    return 'ready'
  }

  return `connected (${status.latency_ms} ms)`
}

function Dot({ tone }) {
  return jsx('span', {
    'aria-hidden': true,
    'data-tone': tone,
    style: {
      background: TONE_COLORS[tone],
      borderRadius: '50%',
      display: 'inline-block',
      height: '0.5rem',
      width: '0.5rem'
    }
  })
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false)

  const onClick = async () => {
    const done = await copyText(text)

    if (!done) {
      notify('error', 'Could not copy. Select the text instead.')

      return
    }

    setCopied(true)
    globalThis.setTimeout(() => setCopied(false), COPIED_MS)
  }

  return jsx('button', {
    className: BUTTON_CLASS,
    'data-action': 'copy',
    onClick,
    type: 'button',
    children: copied ? 'Copied' : 'Copy'
  })
}

// The commands the agent handed over in one chat, asked for again and
// again while something on screen shows them. The host also takes the
// asking as proof that this app can draw a card.
function useTurns(ids) {
  const [turns, setTurns] = useState([])
  const names = ids.join('\n')

  const load = async () => {
    try {
      const answer = await postQuietly('/turns', { session_ids: ids })

      setTurns(Array.isArray(answer?.items) ? answer.items : [])
    } catch {
      // The chip already shows that the host is unreachable. The list
      // keeps what it had, so a blip does not take a card away.
    }
  }

  useEffect(() => {
    setTurns([])
    load()

    const timer = globalThis.setInterval(load, TURNS_POLL_MS)

    return () => globalThis.clearInterval(timer)
  }, [names])

  return [turns, load]
}

function turnWords(turn) {
  if (turn.status !== TURN_DONE) {
    return TURN_WORDS[turn.status] ?? turn.status
  }

  if (turn.stopped) {
    return 'stopped'
  }

  return turn.code === 0 ? 'done' : `failed (${turn.code})`
}

function PastTurns({ turns }) {
  if (turns.length === 0) {
    return jsx('div', {
      className: TEXT_MUTED,
      children:
        'A command that needs you to type something shows up above ' +
        'the message box, and is listed here.'
    })
  }

  return jsx('div', {
    className: 'flex flex-col gap-1',
    'data-onsite-turns': true,
    children: turns
      .slice(-TURNS_LISTED)
      .reverse()
      .map(turn =>
        jsxs('div', {
          className: 'flex items-center justify-between gap-2',
          children: [
            jsx('code', {
              className: 'min-w-0 truncate text-[0.75rem]',
              title: turn.command,
              children: turn.command
            }),
            jsx('span', {
              className: joinClasses('shrink-0', TEXT_SMALL, TEXT_MUTED),
              children: turnWords(turn)
            })
          ]
        }, turn.number)
      )
  })
}

/* ------------------------------------------------------------------ */
/* 1. STATUS CHIP                                                      */
/* ------------------------------------------------------------------ */

function chipLabel(status) {
  if (!status) {
    return 'onsite'
  }

  if (status.silent) {
    return 'onsite: no answer'
  }

  if (status.state === STATE_OFF) {
    return 'onsite: off'
  }

  if (!status.ok) {
    return 'onsite: not set up'
  }

  return `onsite: ${status.target}`
}

// What to say when there is no good answer to show. A server that
// did not reply is told apart from one that has no onsite set up.
function statusProblem(status) {
  if (status.silent) {
    return `The Hermes server did not answer onsite: ${status.error}`
  }

  return status.error || 'onsite is not set up on the host.'
}

function chipTip(status) {
  if (!status) {
    return 'onsite: checking where this session runs'
  }

  if (!status.ok) {
    return statusProblem(status)
  }

  const lines = [
    `Tools run on ${status.label}`,
    `State: ${stateText(status)}`,
    `Folder: ${status.cwd}`,
    `Why: ${REASONS[status.reason] ?? status.reason}`
  ]

  // The session's folder is on a disk the host could not mount, so
  // the app's file tree has nothing to show. The reason has the fix.
  if (status.mount_error) {
    lines.push(`Files: ${status.mount_error}`)
  }

  return lines.join('\n')
}

function OnsiteChip() {
  const status = useStore(statusStore)
  const tone = toneOf(status)

  const button = jsxs('button', {
    className: joinClasses(
      'inline-flex h-full items-center gap-1.5 px-1.5 transition-colors',
      TEXT_SMALL,
      TEXT_MUTED,
      'hover:bg-(--chrome-action-hover) hover:text-foreground'
    ),
    'data-onsite-chip': tone,
    onClick: () => {
      sdk.host?.revealPane?.(`${ID}:${PANE_ID}`)
      refresh()
    },
    title: chipTip(status),
    type: 'button',
    children: [
      jsx(Dot, { tone }),
      jsx('span', { children: chipLabel(status) }),
      status?.ok ? jsx('span', { children: shortFolder(status.cwd) }) : null
    ]
  })

  if (typeof sdk.Tip !== 'function') {
    return button
  }

  return jsx(sdk.Tip, { label: chipTip(status), children: button })
}

/* ------------------------------------------------------------------ */
/* 2. PANE                                                             */
/* ------------------------------------------------------------------ */

function openSettings() {
  const go = sdk.host?.navigate

  if (typeof go !== 'function') {
    notify('info', 'Open Settings, then Plugins, then Onsite.')

    return
  }

  go(SETTINGS_ROUTE)
}

async function turnOnFromPane() {
  try {
    const answer = await send('/use', { on: true })

    if (!answer?.ok) {
      notify('error', answer?.error || 'Onsite could not be turned on.')

      return
    }

    notify('success', 'Onsite is on. It applies to sessions started from now.')
  } catch (error) {
    notify('error', describeError(error))
  }

  refresh()
}

// What the pane says when it has no machine to name, in plain words,
// with the one next step as a button.
function problemWords(status) {
  if (status.state === STATE_OFF) {
    return (
      'Onsite is off for this profile, so every command runs on the ' +
      'Hermes server.'
    )
  }

  if (status.state === STATE_EMPTY) {
    return 'No machine is set up yet.'
  }

  return statusProblem(status)
}

function PaneButton({ label, action, onClick }) {
  return jsx('button', {
    type: 'button',
    className: joinClasses(BUTTON_CLASS, 'self-start'),
    'data-onsite-pane-action': action,
    onClick,
    children: label
  })
}

function PaneProblem({ status }) {
  const [busy, setBusy] = useState(false)
  const canTurnOn = status.state === STATE_OFF && status.can_turn_on
  // An older host names no state, and its words already say what to do.
  const canSetUp = Boolean(status.state) && !canTurnOn

  const turnOn = async () => {
    setBusy(true)
    await turnOnFromPane()
    setBusy(false)
  }

  return jsxs('div', {
    className: 'flex flex-col gap-2',
    'data-onsite-problem': status.state || 'unknown',
    children: [
      jsx('div', {
        className: 'whitespace-pre-wrap',
        children: problemWords(status)
      }),
      canTurnOn
        ? jsx(PaneButton, {
            label: busy ? 'Turning on…' : 'Turn onsite on',
            action: 'turn-on',
            onClick: busy ? undefined : turnOn
          })
        : null,
      canSetUp
        ? jsx(PaneButton, {
            label: 'Open the Onsite settings',
            action: 'settings',
            onClick: openSettings
          })
        : null
    ]
  })
}

function StatusLines({ status }) {
  if (!status) {
    return jsx('div', { className: TEXT_MUTED, children: 'Checking…' })
  }

  if (!status.ok) {
    return jsx(PaneProblem, { status })
  }

  const rows = [
    ['Runs on', status.label],
    ['State', stateText(status)],
    ['Folder', status.cwd],
    ['Why', REASONS[status.reason] ?? status.reason]
  ]

  return jsx('dl', {
    className: 'grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5',
    children: rows.flatMap(([term, text]) => [
      jsx('dt', { className: TEXT_MUTED, children: term }, `${term}-t`),
      jsx('dd', { className: 'break-all', children: text }, `${term}-d`)
    ])
  })
}

/* ------------------------------------------------------------------ */
/* 4. MACHINES                                                         */
/* ------------------------------------------------------------------ */

async function send(path, body) {
  return logged(LOG_STEP, `host ${path}`, body, () =>
    plugin.rest(path, {
      method: 'POST',
      body,
      timeoutMs: REQUEST_TIMEOUT_MS
    })
  )
}

// One request to Hermes itself, through the app.
async function ask(method, params) {
  return logged(LOG_STEP, `hermes ${method}`, params, () =>
    sdk.host.request(method, params)
  )
}

// What the app says it is showing: the folder, the session and the
// profile. Read from the same places the chip reads them.
function appView() {
  return {
    cwd: readAtom(hostState().cwd) ?? '',
    session_ids: sessionIds(),
    profile: activeProfile(),
    focused_profile: focusedProfile()
  }
}

function logAppView(step) {
  logStep(step, appView())
}

// Writes what the app shows now and after each wait, so it can be
// seen whether the app moved to the new session's folder.
function logAppViewAfterOpen() {
  AFTER_OPEN_MS.forEach(wait => {
    globalThis.setTimeout(
      () => logAppView(`the app shows, ${wait} ms after opening`),
      wait
    )
  })
}

function folderName(path) {
  const parts = String(path).split('/').filter(Boolean)

  if (parts.length === 0) {
    return '/'
  }

  return parts[parts.length - 1]
}

function canStartSessions() {
  if (typeof sdk.host?.request !== 'function') {
    return false
  }

  return typeof sdk.host?.openSession === 'function'
}

// Files a machine's start folder under the app's own Projects, named
// after the machine. The app hides its "Change working directory" item
// on a saved chat that lives on a secondary connection, and its folder
// picker starts in the server's home, many folders from the mount. A
// project is the app's own way round both: pick the machine in the
// project list and a new chat starts in its folder, with the app's
// own folder menu.
//
// Hermes refuses a second project for a folder that already has one,
// so asking every time is safe: the first project keeps its name. A
// project is a convenience. An older Hermes has none, and a refusal
// here must not stop the session from opening, so it is not reported.
//
// `use` makes a new project the one the app is in, as the app's own
// "Open folder as project" does.
async function fileUnderProjects(name, cwd, use = false) {
  if (typeof sdk.host?.request !== 'function') {
    return
  }

  const scope = {}
  const profile = activeProfile()

  if (profile !== '') {
    scope.profile = profile
  }

  const asked = { ...scope, name, folders: [cwd], primary_path: cwd }

  if (use) {
    asked.use = true
  }

  const started = Date.now()

  logStep('hermes projects.create: asking', asked)

  try {
    const answer = await sdk.host.request('projects.create', asked)
    const took = Date.now() - started

    logStep(`hermes projects.create: answered in ${took} ms`, answer)
  } catch (error) {
    // See above: the session opens without a project.
    if (PROJECT_EXISTS.test(errorText(error))) {
      // Every click after the first gets this. It is not a fault, so
      // it is not written as one.
      logStep('hermes projects.create: the folder already has a project')

      return
    }

    const took = Date.now() - started

    logProblem(`hermes projects.create: failed after ${took} ms`, error)
  }
}

function numberedTitle(title, attempt) {
  if (attempt === 1) {
    return title
  }

  return `${title} ${attempt}`
}

// Whether a saved session has this exact title. One question that
// changes nothing. Said at the quiet level: a search asks several.
async function titleTaken(title, profile) {
  const request = { title }

  if (profile !== '') {
    request.profile = profile
  }

  const found = await logged(LOG_QUIET, 'hermes session.list', request, () =>
    sdk.host.request('session.list', request)
  )

  return (found?.sessions ?? []).length > 0
}

// A number no session of this name has yet.
//
// Sessions are numbered as they are made, so the numbers in use
// mostly run from 1 with no gap. Doubling finds a free one in a few
// questions, and halving the gap finds the first free one when there
// is no gap, or some free one when there is. Trying each title in
// turn cost one refused call for every old session, on a link that
// may be slow.
async function freeNumber(title, profile) {
  let taken = 0
  let free = 1

  while (await titleTaken(numberedTitle(title, free), profile)) {
    taken = free
    free *= 2

    if (free > TITLE_SEARCH_LIMIT) {
      throw new Error(`too many sessions are named ${title}`)
    }
  }

  while (free - taken > 1) {
    const middle = Math.floor((taken + free) / 2)
    const used = await titleTaken(numberedTitle(title, middle), profile)

    if (used) {
      taken = middle
    }

    if (!used) {
      free = middle
    }
  }

  return free
}

// Where the numbering starts. A Hermes that cannot be asked about
// titles is tried from the first one, as before.
async function firstNumber(title, profile) {
  try {
    return await freeNumber(title, profile)
  } catch (error) {
    logProblem('could not look for a free title', error)

    return 1
  }
}

// Gives a new session a title that is free: "you on laptop", then
// "you on laptop 2", and so on. Without a title the session has no
// saved row, and the app cannot open it. The number is looked up
// first. The tries after it are for a title the lookup could not
// see, or one somebody else took in between.
async function titleSession(sessionId, title, profile) {
  const first = await firstNumber(title, profile)
  let refusal = null

  for (let attempt = first; attempt < first + TITLE_TRIES; attempt += 1) {
    try {
      await ask('session.title', {
        session_id: sessionId,
        title: numberedTitle(title, attempt)
      })

      return
    } catch (error) {
      if (!TITLE_TAKEN.test(describeError(error))) {
        throw error
      }

      refusal = error
    }
  }

  throw refusal
}

// Whether the app's session list shows every profile. Off unless the
// person turned it on, which is also what the app assumes.
function showsAllProfiles() {
  try {
    return globalThis.localStorage?.getItem(ALL_PROFILES_KEY) === 'true'
  } catch {
    return false
  }
}

// How the app is asked to open a session the plugin just made.
//
// Seen in Hermes Desktop 0.23.2. On a profile other than the default,
// with the session list showing that profile alone, the app switches
// to the default profile and back while it opens a session. Each
// switch empties the file tree, and the tree only fills again when
// the folder or the connection changes. A second session in the same
// folder was left with a tree that loaded forever.
//
// The app does not make that switch while its list shows every
// profile, and naming the profile here with `keepAllProfilesScope`
// turns that view on. So on a named profile the view is turned on,
// which is the one thing that keeps the tree working. Everywhere
// else the view is left as the person had it.
function openingIn(profile) {
  const how = { expectHistory: false }

  if (profile === '') {
    return how
  }

  how.profile = profile
  how.keepAllProfilesScope = true

  if (profile === DEFAULT_PROFILE) {
    how.keepAllProfilesScope = showsAllProfiles()
  }

  return how
}

// Starts a new session in a folder on the host, the way Hermes' own
// chat plugin does. The folder is where the machine's disk is mounted
// on the host, so the session runs in the real folder on the machine,
// and the app's own folder picker and file tree open on its files.
async function openSessionAt(cwd, title) {
  if (!canStartSessions()) {
    await copyText(cwd)
    notify('info', `Open this folder to work there. It is copied: ${cwd}`)

    return false
  }

  const request = { cwd, cwd_explicit: true, source: SESSION_SOURCE }
  const profile = activeProfile()

  if (profile !== '') {
    request.profile = profile
  }

  const made = await ask('session.create', request)

  await titleSession(made.session_id, title, profile)

  const how = openingIn(profile)

  const asked = { session: made.stored_session_id, ...how }

  await logged(LOG_STEP, 'app openSession', asked, () =>
    sdk.host.openSession(made.stored_session_id, how)
  )

  logAppViewAfterOpen()

  return true
}

function isHidden(folder) {
  return String(folder?.name ?? '').startsWith(HIDDEN_MARK)
}

// What a folder list could not do, in plain words. The pane lists a
// machine only on a host that has the plugin, so a route it lacks is
// one the host is too old for.
function describeBrowseError(error) {
  if (isMissingPlugin(error)) {
    return OLDER_HOST
  }

  return describeError(error)
}

// One folder's answer from the host, or why there is none. It never
// throws, so the tree can keep a failure beside the folder it is
// about.
async function readFolder(target, path) {
  try {
    const answer = await send('/browse', { target, path })

    if (answer?.ok) {
      return { place: answer }
    }

    return { error: answer?.error || BROWSE_FAILED }
  } catch (error) {
    return { error: describeBrowseError(error) }
  }
}

// A row of the tree that is not a folder: it says a folder is being
// read, could not be read, or has nothing to show.
function noteRow(key, depth, text, icon = '') {
  return { key, depth, text, icon, note: true }
}

// Lays the open part of the tree out as flat rows, top to bottom.
//
// `view` is what the tree holds: each folder's answer by its path,
// which folders are open, and whether hidden ones show. `out` takes
// the rows, the count of folders kept hidden, and whether any list
// was cut short.
function addFolderRows(path, depth, view, out) {
  const node = view.nodes[path]

  if (!node || node.loading) {
    out.rows.push(
      noteRow(`${path}:loading`, depth, NOTE_LOADING, ICON_LOADING)
    )

    return
  }

  if (node.error) {
    out.rows.push(
      noteRow(`${path}:error`, depth, NOTE_UNREADABLE, ICON_PROBLEM)
    )

    return
  }

  const folders = Array.isArray(node.folders) ? node.folders : []
  const shown = view.showHidden
    ? folders
    : folders.filter(folder => !isHidden(folder))

  out.hidden += folders.length - shown.length

  if (node.more) {
    out.more = true
  }

  if (folders.length === 0) {
    out.rows.push(noteRow(`${path}:empty`, depth, NOTE_EMPTY))

    return
  }

  if (shown.length === 0) {
    out.rows.push(noteRow(`${path}:empty`, depth, NOTE_ONLY_HIDDEN))

    return
  }

  for (const folder of shown) {
    const isOpen = Boolean(view.open[folder.path])

    out.rows.push({ key: folder.path, depth, folder, isOpen })

    if (isOpen) {
      addFolderRows(folder.path, depth + 1, view, out)
    }
  }
}

// One of the app's own icons. The app's component is used when it
// has one. An app without it gets the same element by hand, which
// the app's icon font still draws.
function Icon({ name, size, spinning = false }) {
  if (typeof sdk.Codicon === 'function') {
    return jsx(sdk.Codicon, { name, size, spinning })
  }

  return jsx('i', {
    'aria-hidden': true,
    className: joinClasses(
      'codicon',
      `codicon-${name}`,
      spinning && 'codicon-modifier-spin'
    ),
    style: { fontSize: size }
  })
}

function rowStyle(depth) {
  return {
    height: TREE_ROW_HEIGHT,
    paddingLeft: `${TREE_INSET_PX + depth * TREE_INDENT_PX}px`
  }
}

// The icon column is kept when a note has no icon, so its words line
// up with the folder names around it.
function TreeNote({ item }) {
  return jsxs('div', {
    className: TREE_NOTE_CLASS,
    style: rowStyle(item.depth),
    'data-onsite-folder-note': true,
    children: [
      jsx('span', {
        className: TREE_ICON_CLASS,
        'aria-hidden': true,
        children: item.icon
          ? jsx(Icon, {
              name: item.icon,
              size: TREE_NOTE_ICON_SIZE,
              spinning: item.icon === ICON_LOADING
            })
          : null
      }),
      jsx('span', { className: TREE_NAME_CLASS, children: item.text })
    ]
  })
}

// As in the Files pane there is no arrow beside a folder: the open
// or closed folder icon says which it is.
function TreeFolder({ item, picked, busy, onPick }) {
  const { folder, depth, isOpen } = item
  const isPicked = folder.path === picked

  return jsxs('button', {
    type: 'button',
    className: joinClasses(
      TREE_ROW_CLASS,
      isPicked && TREE_ROW_PICKED_CLASS
    ),
    style: rowStyle(depth),
    'data-onsite-folder': folder.path,
    'aria-expanded': isOpen,
    'aria-current': isPicked ? 'true' : undefined,
    disabled: busy,
    title: folder.path,
    onClick: () => onPick(folder.path),
    children: [
      jsx('span', {
        className: TREE_ICON_CLASS,
        'aria-hidden': true,
        children: jsx(Icon, {
          name: isOpen ? ICON_FOLDER_OPEN : ICON_FOLDER,
          size: TREE_ICON_SIZE
        })
      }),
      jsx('span', { className: TREE_NAME_CLASS, children: folder.name })
    ]
  })
}

// A small button with only an icon, as in the Files pane's header.
// Its words are its tooltip and its name for a screen reader.
function TreeAction({ icon, label, mark, pressed, disabled, onClick }) {
  return jsx('button', {
    type: 'button',
    className: joinClasses(
      TREE_ACTION_CLASS,
      pressed && TREE_ACTION_ON_CLASS
    ),
    title: label,
    'aria-label': label,
    'aria-pressed': pressed,
    [mark]: true,
    disabled,
    onClick,
    children: jsx(Icon, { name: icon, size: TREE_ACTION_ICON_SIZE })
  })
}

function hiddenLabel(count, showHidden) {
  if (showHidden) {
    return 'Hide hidden folders'
  }

  if (count === 0) {
    return 'Show hidden folders'
  }

  return `Show hidden folders (${count})`
}

// The line above the tree, drawn as the Files pane draws its own: the
// name of the folder at the top, then the buttons. A click on the
// name picks that folder itself.
function TreeHead({
  place,
  hidden,
  showHidden,
  stuck,
  onPickTop,
  onShowHidden,
  onUp
}) {
  return jsxs('div', {
    className: TREE_HEAD_CLASS,
    children: [
      jsxs('button', {
        type: 'button',
        className: TREE_LABEL_CLASS,
        'data-onsite-chooser-top': true,
        disabled: stuck || !place,
        title: place ? `Pick ${place.path}` : undefined,
        onClick: onPickTop,
        children: [
          jsx('span', {
            className: TREE_LABEL_DOT_CLASS,
            'aria-hidden': true
          }),
          jsx('span', {
            className: TREE_LABEL_TEXT_CLASS,
            children: place ? folderName(place.path) : NOTE_LOADING
          })
        ]
      }),
      jsx(TreeAction, {
        icon: showHidden ? ICON_HIDDEN_SHOWN : ICON_HIDDEN_KEPT,
        label: hiddenLabel(hidden, showHidden),
        mark: 'data-onsite-folders-hidden',
        pressed: showHidden,
        disabled: !place,
        onClick: () => onShowHidden(!showHidden)
      }),
      jsx(TreeAction, {
        icon: ICON_UP,
        label: place?.parent ? `Up to ${place.parent}` : 'Up',
        mark: 'data-onsite-chooser-up',
        disabled: stuck || !place?.parent,
        onClick: onUp
      })
    ]
  })
}

function TreeRows({ rows, picked, busy, onPick }) {
  return jsx('div', {
    className: 'flex flex-col',
    style: TREE_SCROLL_STYLE,
    'data-onsite-folders': true,
    children: rows.map(item => {
      if (item.note) {
        return jsx(TreeNote, { item }, item.key)
      }

      return jsx(TreeFolder, { item, picked, busy, onPick }, item.key)
    })
  })
}

// Picks a folder on a machine to open as a project.
//
// The app has a picker of its own, behind "Open folder as project".
// A plugin cannot open it: the app keeps that action off the list a
// plugin may run, and its picker starts in the server's home folder,
// many folders from the machine's disk. The app's Files pane is not
// one of the parts it lends a plugin either. So this is a tree of our
// own, read on the host through the same mount the Files pane reads,
// and drawn with the Files pane's parts. It shows the paths as they
// are on the machine, not as the server mounted them. It picks a
// folder and does nothing else.
function FolderChooser({ row, busy, onOpen, onClose }) {
  const [nodes, setNodes] = useState({})
  const [open, setOpen] = useState({})
  const [top, setTop] = useState('')
  const [picked, setPicked] = useState('')
  const [reading, setReading] = useState(true)
  const [message, setMessage] = useState('')
  const [showHidden, setShowHidden] = useState(false)

  const keep = (path, node) => {
    setNodes(before => ({ ...before, [path]: node }))
  }

  // Puts a folder at the top of the tree: the start folder at first,
  // and the folder above it on Up. The folder picked stays picked.
  const showTop = async path => {
    setReading(true)
    setMessage('')

    const { place, error } = await readFolder(row.name, path)

    if (place) {
      keep(place.path, place)
      setTop(place.path)
      setPicked(before => before || place.path)
    } else {
      setMessage(error)
    }

    setReading(false)
  }

  const readInto = async path => {
    keep(path, { loading: true })

    const { place, error } = await readFolder(row.name, path)

    keep(path, place || { error })
  }

  // A first click on a folder picks it and opens it. A click on the
  // folder already picked closes it, or opens it again.
  const pick = path => {
    const willOpen = path === picked ? !open[path] : true

    setPicked(path)
    setOpen(before => ({ ...before, [path]: willOpen }))

    if (!willOpen) {
      return
    }

    if (nodes[path]?.loading) {
      return
    }

    if (nodes[path]?.folders) {
      return
    }

    readInto(path)
  }

  // The folder that was at the top stays open under the one above.
  const goUp = () => {
    setOpen(before => ({ ...before, [top]: true }))
    showTop(nodes[top].parent)
  }

  useEffect(() => {
    showTop('')
  }, [row.name])

  const out = { rows: [], hidden: 0, more: false }

  if (top) {
    addFolderRows(top, 0, { nodes, open, showHidden }, out)
  }

  if (!top && reading) {
    out.rows.push(noteRow('first', 0, NOTE_LOADING, ICON_LOADING))
  }

  const place = top ? nodes[top] : null
  const choice = nodes[picked]
  const stuck = busy || reading
  const problem = message || choice?.error || ''

  return jsxs('div', {
    className: 'flex flex-col gap-1.5',
    'data-onsite-chooser': row.name,
    children: [
      jsxs('div', {
        style: TREE_BLEED_STYLE,
        children: [
          jsx(TreeHead, {
            place,
            hidden: out.hidden,
            showHidden,
            stuck,
            onPickTop: () => setPicked(top),
            onShowHidden: setShowHidden,
            onUp: goUp
          }),
          jsx(TreeRows, { rows: out.rows, picked, busy: stuck, onPick: pick })
        ]
      }),
      out.more
        ? jsx('div', {
            className: joinClasses(TEXT_SMALL, TEXT_MUTED),
            children: NOTE_MORE
          })
        : null,
      problem
        ? jsx('div', {
            className: 'whitespace-pre-wrap',
            style: { color: ERROR_COLOR },
            role: 'alert',
            children: problem
          })
        : null,
      picked
        ? jsx('div', {
            className: TREE_PATH_CLASS,
            'data-onsite-chooser-path': true,
            title: 'The folder that will be opened',
            children: picked
          })
        : null,
      jsxs('div', {
        className: 'flex gap-1.5',
        children: [
          jsx('button', {
            type: 'button',
            className: BUTTON_CLASS,
            'data-onsite-chooser-open': true,
            disabled: stuck || !choice?.cwd,
            onClick: () => onOpen(choice),
            children: busy ? 'Opening…' : 'Open as project'
          }),
          jsx('button', {
            type: 'button',
            className: BUTTON_CLASS,
            'data-onsite-chooser-cancel': true,
            disabled: busy,
            onClick: onClose,
            children: 'Cancel'
          })
        ]
      })
    ]
  })
}

// The two things a machine's row can start, as one bar the width of
// the pane. Side by side with the machine's name they were squeezed
// into two lines each in a narrow pane.
function MachineButtons({ row, busy, choosing, onStart, onChoose }) {
  return jsxs('div', {
    style: GROUP_STYLE,
    'data-onsite-machine-buttons': row.name,
    children: [
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        style: GROUP_FIRST_STYLE,
        'data-onsite-new-session': row.name,
        disabled: busy,
        title: 'Start a session in the folder a login lands in',
        onClick: onStart,
        children: 'New session'
      }),
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        style: GROUP_LAST_STYLE,
        'data-onsite-open-project': row.name,
        'aria-expanded': choosing,
        disabled: busy,
        title: 'Pick a folder on this machine and open it as a project',
        onClick: onChoose,
        children: 'Open project'
      })
    ]
  })
}

// One machine in the pane. A machine reached over SSH gets a bar of
// two buttons. One opens a session in its start folder. The other
// picks a folder on it and opens that as a project. The app's own
// file tree then starts there, so nobody has to know where the host
// mounted it.
function PaneMachine({ row }) {
  const [busy, setBusy] = useState(false)
  const [choosing, setChoosing] = useState(false)
  const [message, setMessage] = useState('')

  // One start at a time for a machine, whichever button asked. `open`
  // does the work and says whether it went through.
  const begin = async (what, open) => {
    if (starting.has(row.name)) {
      logStep(`${what}: already starting, click ignored`, row.name)

      return
    }

    starting.add(row.name)
    setBusy(true)
    setMessage('')
    logStep(`${what}: clicked`, row.name)
    logAppView('the app shows, before the click')

    try {
      await open()
    } catch (error) {
      logProblem(`${what}: stopped`, error)
      setMessage(describeError(error))
    }

    starting.delete(row.name)
    setBusy(false)
    logStep(`${what}: finished`, row.name)
  }

  const startAtHome = async () => {
    const answer = await send('/open', { target: row.name })

    if (!answer?.ok) {
      setMessage(answer?.error || 'That machine could not be opened.')

      return
    }

    const title = `${folderName(answer.path)} on ${row.name}`

    await fileUnderProjects(row.name, answer.cwd)
    await openSessionAt(answer.cwd, title)
  }

  // The app's own "Open folder as project", for a folder on this
  // machine: a project named after the folder, and a session in it.
  const openProject = async place => {
    const name = folderName(place.path)

    await fileUnderProjects(name, place.cwd, true)
    await openSessionAt(place.cwd, `${name} on ${row.name}`)
    setChoosing(false)
  }

  const problem = message || row.mount_error || ''
  const overSsh = row.kind === KIND_SSH

  return jsxs('li', {
    className: 'flex flex-col gap-1',
    'data-onsite-machine-row': row.name,
    children: [
      jsxs('div', {
        className: 'flex items-baseline gap-1.5',
        children: [
          // The dot sits beside the first line of a name that wraps.
          jsx('span', {
            className: 'shrink-0',
            style: DOT_NUDGE_STYLE,
            children: jsx(Dot, { tone: row.connected ? TONE_UP : TONE_DOWN })
          }),
          jsx('span', {
            className: 'min-w-0 break-words',
            children: row.label
          }),
          row.default
            ? jsx('span', {
                className: joinClasses(TEXT_MUTED, DEFAULT_TAG_CLASS),
                title: DEFAULT_MEANING,
                children: '· default'
              })
            : null
        ]
      }),
      overSsh
        ? jsx(MachineButtons, {
            row,
            busy,
            choosing,
            onStart: () => begin('New session', startAtHome),
            onChoose: () => setChoosing(!choosing)
          })
        : null,
      overSsh && choosing
        ? jsx(FolderChooser, {
            row,
            busy,
            onOpen: place => begin('Open project', () => openProject(place)),
            onClose: () => setChoosing(false)
          })
        : null,
      problem
        ? jsx('div', {
            className: joinClasses(TEXT_SMALL, TEXT_MUTED, 'whitespace-pre-wrap'),
            role: 'alert',
            children: problem
          })
        : null
    ]
  })
}

function PaneMachines({ rows }) {
  if (!Array.isArray(rows) || rows.length === 0) {
    return null
  }

  return jsx('ul', {
    className: 'flex flex-col gap-2',
    children: rows.map(row => jsx(PaneMachine, { row }, row.name))
  })
}

function OnsitePane() {
  const status = useStore(statusStore)
  const [turns] = useTurns(sessionIds())

  useEffect(() => {
    openPanes += 1
    refresh()

    return () => {
      openPanes -= 1
    }
  }, [])

  return jsxs('div', {
    className: PANE_CLASS,
    'data-onsite-pane': true,
    children: [
      jsx('div', { className: 'font-medium', children: 'Onsite' }),
      jsx(StatusLines, { status }),
      jsx(PaneMachines, { rows: status?.rows }),
      // Only a session that runs somewhere can be moved. The line is
      // the same size as the rest of the pane, and quieter.
      status?.ok
        ? jsx('div', {
            className: TEXT_MUTED,
            'data-onsite-move-hint': true,
            children: 'Move this session with /onsite <target>.'
          })
        : null,
      jsx('div', { className: 'font-medium', children: 'Your turns' }),
      jsx(PastTurns, { turns })
    ]
  })
}

/* ------------------------------------------------------------------ */
/* 3. YOUR TURN                                                        */
/* ------------------------------------------------------------------ */

// The strip above the message box is inside the app's own form. A
// button there with no type also presses Send, or Stop.
function CardButton({ action, quiet = false, ...props }) {
  if (sdk.Button) {
    return jsx(sdk.Button, {
      'data-action': action,
      size: 'sm',
      type: 'button',
      variant: quiet ? 'ghost' : undefined,
      ...props
    })
  }

  return jsx('button', {
    className: BUTTON_CLASS,
    'data-action': action,
    type: 'button',
    ...props
  })
}

// Which chat this message box belongs to. From 1.0 the app says so,
// and two chats can be side by side. Before that the chat in view is
// the only one there is.
function useCardChat() {
  const own = sdk.useComposerSession?.()

  if (!own) {
    const ids = sessionIds()

    return { ids, sessionId: ids[0] ?? null }
  }

  const ids = [own.storedSessionId, own.sessionId].filter(Boolean)

  return { ids: [...new Set(ids)], sessionId: own.sessionId ?? null }
}

function YourTurns() {
  const { ids, sessionId } = useCardChat()
  const [turns, reload] = useTurns(ids)
  const turn = turns.find(item => TURNS_OPEN.includes(item.status))

  if (!turn) {
    return null
  }

  return jsx(YourTurn, { ids, reload, sessionId, turn }, turn.number)
}

// What the command shows and waits for, asked for while it runs. A
// command that is over is asked about once.
function useLook(turn, ask) {
  const [look, setLook] = useState(null)

  useEffect(() => {
    if (turn.status === TURN_WAITING) {
      return undefined
    }

    let gone = false
    let timer = null

    const load = async () => {
      let answer = null

      try {
        answer = await ask('/turns/look')
      } catch {
        // Asked again below.
      }

      if (gone) {
        return
      }

      if (answer?.ok) {
        setLook(answer)
      }

      if (answer?.ok && answer.status !== TURN_RUNNING) {
        return
      }

      timer = globalThis.setTimeout(load, LOOK_POLL_MS)
    }

    load()

    return () => {
      gone = true
      globalThis.clearTimeout(timer)
    }
  }, [turn.status])

  return look
}

// One line for the command. It stays hidden from the first letter to
// Return, even if the command prints something in between.
function AnswerBox({ hidden, onSend }) {
  const [typed, setTyped] = useState('')
  const [mask, setMask] = useState(true)
  const box = useRef(null)

  // It is only drawn after the person pressed Start, so the caret is
  // theirs to have.
  useEffect(() => {
    box.current?.focus()
  }, [])

  const onChange = event => {
    if (typed === '') {
      setMask(hidden)
    }

    setTyped(event.target.value)
  }

  const onKeyDown = async event => {
    // The app reads keys too, and Return there sends the message.
    event.stopPropagation()

    if (event.key !== 'Enter' || event.nativeEvent?.isComposing) {
      return
    }

    event.preventDefault()

    if (await onSend(typed)) {
      setTyped('')
    }
  }

  return jsx('input', {
    'aria-label': 'Your answer to the command',
    autoComplete: 'off',
    className: INPUT_CLASS,
    'data-onsite-answer': true,
    onChange,
    onKeyDown,
    placeholder: 'Type your answer and press Return',
    ref: box,
    spellCheck: false,
    type: (typed === '' ? hidden : mask) ? 'password' : 'text',
    value: typed
  })
}

function Screen({ text }) {
  const box = useRef(null)

  useEffect(() => {
    if (box.current) {
      box.current.scrollTop = box.current.scrollHeight
    }
  }, [text])

  return jsx('pre', {
    className: joinClasses(CARD_TEXT_CLASS, 'max-h-60'),
    'data-onsite-output': true,
    ref: box,
    children: text || 'Starting…'
  })
}

function handBackWords(code, stopped) {
  if (stopped) {
    return 'Continue (you stopped it)'
  }

  return code === 0 ? 'Continue' : `Continue (it failed: ${code})`
}

function HandBack({ busy, code, onFinish, stopped }) {
  const [share, setShare] = useState(false)

  return jsxs('div', {
    className: 'flex flex-wrap items-center justify-between gap-2',
    children: [
      jsxs('label', {
        className: joinClasses('flex items-center gap-1.5', TEXT_SMALL),
        children: [
          jsx('input', {
            checked: share,
            onChange: event => setShare(event.target.checked),
            type: 'checkbox'
          }),
          'Show the agent what it printed'
        ]
      }),
      jsx(CardButton, {
        action: 'finish',
        disabled: busy,
        onClick: () => onFinish(share),
        children: handBackWords(code, stopped)
      })
    ]
  })
}

function YourTurn({ ids, reload, sessionId, turn }) {
  const [busy, setBusy] = useState(false)
  const { number, status } = turn
  const request = { number, session_ids: ids }
  const ask = (path, extra) => postQuietly(path, { ...request, ...extra })
  const look = useLook(turn, ask)
  const ended = (look?.status ?? status) === TURN_ENDED
  const lost = look?.lost === true
  const waiting = status === TURN_WAITING
  const running = status === TURN_RUNNING && !lost && !ended

  // Says why when the host refuses. The answer comes back either way.
  const act = async (path, extra, timeoutMs) => {
    setBusy(true)

    let answer = null

    try {
      answer = await postQuietly(path, { ...request, ...extra }, timeoutMs)
    } catch (error) {
      answer = { ok: false, error: describeError(error) }
    }

    if (!answer?.ok) {
      notify('error', answer?.error || 'The host did not answer.')
    }

    setBusy(false)

    return answer
  }

  const start = async () => {
    await act('/turns/start', {}, SCOPED_TIMEOUT_MS)
    reload()
  }

  const skip = async () => {
    await act('/turns/skip')
    reload()
  }

  const send = async text => (await act('/turns/type', { text }))?.ok === true

  // `say` is there when the agent stopped waiting. It goes out as the
  // person's own message, because the press is theirs.
  const finish = async share => {
    const answer = await act('/turns/finish', { share })

    reload()

    if (!answer?.say) {
      return
    }

    if (!sdk.host?.composer?.submit?.(sessionId, answer.say)) {
      notify('error', 'The chat took no message. Tell the agent it is done.')
    }
  }

  return jsxs('div', {
    className:
      'flex flex-col gap-2 rounded-lg border border-(--ui-border) p-3 ' +
      'text-[0.8125rem]',
    'data-onsite-turn': number,
    children: [
      jsxs('div', {
        className: 'flex items-start justify-between gap-2',
        children: [
          jsx('span', { children: turn.why || 'This command needs you.' }),
          jsxs('span', {
            className: 'flex shrink-0 gap-1',
            children: [
              waiting || lost
                ? jsx(CardButton, {
                    action: 'skip',
                    disabled: busy,
                    onClick: skip,
                    quiet: true,
                    children: 'Skip'
                  })
                : null,
              waiting
                ? jsx(CardButton, {
                    action: 'start',
                    disabled: busy,
                    onClick: start,
                    children: busy ? 'Starting…' : 'Start'
                  })
                : null,
              running
                ? jsx(CardButton, {
                    action: 'stop',
                    onClick: () => act('/turns/stop'),
                    quiet: true,
                    children: 'Stop'
                  })
                : null
            ]
          })
        ]
      }),
      jsx('code', {
        className: joinClasses(CARD_TEXT_CLASS, 'max-h-40'),
        children: turn.command
      }),
      waiting || lost
        ? null
        : jsx(Screen, { text: look?.text ?? '' }),
      look?.ready && !ended
        ? jsx(AnswerBox, { hidden: look.hidden, onSend: send })
        : null,
      ended
        ? jsx(HandBack, {
            busy,
            code: look?.code ?? turn.code,
            onFinish: finish,
            stopped: look?.stopped ?? turn.stopped
          })
        : null,
      jsx('div', {
        className: joinClasses(TEXT_SMALL, TEXT_MUTED),
        children: lost
          ? 'This was cut off when Hermes restarted. Skip it, and ask the ' +
            'agent again if you still want it.'
          : `Runs on ${turn.label} in ${turn.cwd}. The agent sees none of ` +
            'this unless you show it.'
      })
    ]
  })
}

/* ------------------------------------------------------------------ */
/* 5. SETTINGS PAGE                                                    */
/* ------------------------------------------------------------------ */

// The app's own door to the Hermes server. The SDK's `rest` goes to
// the profile the app is on and takes no other. The app's own pages
// name the profile on each request, through this, and a row of
// profiles on this page can only work the same way. It is not part of
// the SDK, so it is checked before use, and without it the page edits
// the app's own profile and says so.
function appBridge() {
  const bridge = globalThis.window?.hermesDesktop

  if (typeof bridge?.api !== 'function') {
    return null
  }

  return bridge
}

// The app's name for a profile that has none of its own.
function profileKey(name) {
  const text = typeof name === 'string' ? name.trim() : ''

  return text === '' ? DEFAULT_PROFILE : text
}

function isAppProfile(profile) {
  if (profile === '') {
    return true
  }

  return profileKey(profile) === profileKey(activeProfile())
}

async function listProfiles() {
  const list = sdk.host?.profiles?.list

  if (typeof list !== 'function') {
    return []
  }

  try {
    const answer = await list()

    return Array.isArray(answer?.profiles) ? answer.profiles : []
  } catch (error) {
    logProblem('profiles', error)

    return []
  }
}

function scopedRequest(profile, path, body) {
  const request = {
    path: `/api/plugins/${ID}${path}`,
    method: 'POST',
    body,
    timeoutMs: SCOPED_TIMEOUT_MS,
    profile,
    // Somebody picked this profile and is waiting, so its server may
    // start ahead of the app's background work.
    priority: 'foreground'
  }
  const connection = readAtom(hostState().connectionId)

  if (typeof connection === 'string' && connection !== '') {
    request.connectionId = connection
  }

  return request
}

// One request to the plugin's routes, for the profile the page is
// set to. '' is the profile the app is on.
async function sendFor(profile, path, body) {
  const bridge = appBridge()

  if (isAppProfile(profile) || !bridge) {
    return send(path, body)
  }

  return logged(LOG_STEP, `host ${path} for ${profile}`, body, () =>
    bridge.api(scopedRequest(profile, path, body))
  )
}

function pluginListPlace() {
  if (hostState()[ATOM_NEW_IN_ONE] === undefined) {
    return PLUGIN_LIST_OLD
  }

  return PLUGIN_LIST
}

function describeErrorFor(profile, error) {
  if (isAppProfile(profile)) {
    return describeError(error)
  }

  if (!isMissingPlugin(error)) {
    return errorText(error)
  }

  return (
    `The "${profile}" profile has no onsite plugin enabled. Enable ` +
    `it under ${pluginListPlace()}, with that profile picked. Or ` +
    'pick another profile here.'
  )
}

function profileLabel(profile) {
  const label = String(profile?.display_name ?? '').trim()

  return label || profile?.name || DEFAULT_PROFILE
}

function ProfileChip({ profile, active, disabled, onPick }) {
  return jsx('button', {
    type: 'button',
    className: joinClasses(CHIP_CLASS, active ? CHIP_ON_CLASS : CHIP_OFF_CLASS),
    'data-onsite-profile': profile.name,
    'aria-pressed': active,
    disabled,
    onClick: onPick,
    children: profileLabel(profile)
  })
}

// The same row the app's own settings pages have. With one profile
// there is nothing to pick, and the row is not drawn.
function ProfileRow({ profiles, picked, busy, onPick }) {
  const shown = profileKey(picked === '' ? activeProfile() : picked)

  if (profiles.length < 2) {
    return null
  }

  if (!appBridge()) {
    return jsx('div', {
      className: TEXT_MUTED,
      'data-onsite-profile-note': true,
      children:
        `Changes on this page apply to the "${shown}" profile, the ` +
        'one picked in the Sessions tab.'
    })
  }

  return jsxs('div', {
    className: 'grid gap-2',
    'data-onsite-profiles': true,
    children: [
      jsx('div', {
        className: joinClasses(TEXT_SMALL, 'font-medium'),
        children: 'Applies to'
      }),
      jsx('div', {
        className: 'flex flex-wrap gap-1.5',
        children: profiles.map(profile =>
          jsx(
            ProfileChip,
            {
              profile,
              active: profileKey(profile.name) === shown,
              disabled: busy,
              onPick: () => onPick(profile.name)
            },
            profile.name
          )
        )
      })
    ]
  })
}

function newMachine(names) {
  return {
    ...EMPTY_MACHINE,
    // A real name, not a grey example that reads as one.
    name: names.includes(FIRST_NAME) ? '' : FIRST_NAME
  }
}

function machineToForm(name, block, isDefault, keyCard) {
  return {
    name,
    kind: block?.kind === KIND_LOCAL ? KIND_LOCAL : KIND_SSH,
    host: block?.host ?? '',
    user: block?.user ?? '',
    port: block?.port === undefined ? '' : String(block.port),
    key: block?.key ?? '',
    prefixes: (block?.prefixes ?? []).join('\n'),
    mount: block?.mount ?? '',
    screen: block?.screen ?? SCREEN_AUTO,
    isDefault,
    wasDefault: isDefault,
    isNew: false,
    madeKey: keyCard ? block?.key ?? '' : '',
    keyCard: keyCard ?? null,
    // Settings this form does not show are kept as they were.
    kept: block ?? {}
  }
}

function formToTarget(form) {
  const prefixes = form.prefixes
    .split('\n')
    .map(line => line.trim())
    .filter(Boolean)
  const target = { ...(form.kept ?? {}), kind: form.kind, prefixes }

  if (form.kind === KIND_LOCAL) {
    delete target.host
    delete target.user
    delete target.port
    delete target.key
    delete target.mount

    for (const key of SCREEN_KEYS) {
      delete target[key]
    }

    return target
  }

  target.host = form.host.trim()
  target.user = form.user.trim()
  target.key = form.key.trim()
  target.mount = form.mount.trim()
  target.port = form.port.trim() === '' ? '' : Number(form.port)
  target.screen = form.screen === SCREEN_AUTO ? '' : form.screen

  return target
}

function describeMachine(block) {
  if (block?.kind === KIND_LOCAL) {
    return LOCAL_LABEL
  }

  return `${block?.user ?? '?'}@${block?.host ?? '?'}`
}

/* What is wrong with a field, in words, or nothing. ------------------ */

function checkName(form, names) {
  const name = form.name.trim()

  if (name === '') {
    return 'Give the machine a name, such as laptop.'
  }

  if (RESERVED_NAMES.includes(name)) {
    return `"${name}" is a word onsite keeps for itself. Pick another.`
  }

  if (!NAME_RULE.test(name)) {
    return (
      'Use small letters, digits and hyphens, and start with a ' +
      'letter. For example: laptop.'
    )
  }

  if (form.isNew && names.includes(name)) {
    return `There is already a machine named "${name}".`
  }

  return ''
}

function checkLogin(value, missing) {
  const text = value.trim()

  if (text === '') {
    return missing
  }

  if (text.startsWith('-')) {
    return 'It cannot start with a hyphen.'
  }

  return ''
}

function checkPort(value) {
  const text = value.trim()

  if (text === '') {
    return ''
  }

  const wrong = `A port is a number from ${PORT_MIN} to ${PORT_MAX}.`

  if (!/^[0-9]+$/.test(text)) {
    return wrong
  }

  if (Number(text) < PORT_MIN) {
    return wrong
  }

  if (Number(text) > PORT_MAX) {
    return wrong
  }

  return ''
}

function checkKey(value) {
  if (value.includes(',')) {
    return 'The path to a key cannot have a comma in it.'
  }

  return ''
}

function checkMount(value) {
  const text = value.trim()

  if (text === '') {
    return ''
  }

  if (!text.startsWith('/')) {
    return 'Give the whole path, starting with a slash.'
  }

  if (text.replace(/\/+$/, '') === '') {
    return 'It cannot be the top folder of the server.'
  }

  return ''
}

// Every field that is wrong, by name. A test of the connection needs
// no name: nothing is saved under it.
function checkForm(form, names, forTest) {
  const found = {
    name: forTest && form.name.trim() === '' ? '' : checkName(form, names)
  }

  if (form.kind === KIND_SSH) {
    found.host = checkLogin(
      form.host,
      'Give its address, such as laptop.example or 192.168.1.20.'
    )
    found.user = checkLogin(
      form.user,
      'Give the account to log in as, such as your user name there.'
    )
    found.port = checkPort(form.port)
    found.key = checkKey(form.key)
    found.mount = checkMount(form.mount)
  }

  const errors = {}

  for (const field of FIELD_ORDER) {
    if (found[field]) {
      errors[field] = found[field]
    }
  }

  return errors
}

function focusFirstError(errors) {
  const first = FIELD_ORDER.find(field => errors[field])

  if (!first) {
    return
  }

  globalThis.document
    ?.querySelector(`[data-onsite-field="${first}"]`)
    ?.focus()
}

/* The pieces of the page. -------------------------------------------- */

function Note({ note }) {
  if (!note?.text) {
    return null
  }

  if (note.tone === TONE_ERROR) {
    return jsx('div', {
      className: joinClasses(ERROR_TEXT_CLASS, 'whitespace-pre-wrap'),
      style: { color: ERROR_COLOR },
      role: 'alert',
      'data-onsite-note': TONE_ERROR,
      children: note.text
    })
  }

  return jsx('div', {
    className: note.tone === TONE_GOOD ? '' : TEXT_MUTED,
    style: note.tone === TONE_GOOD ? { color: GOOD_COLOR } : undefined,
    role: 'status',
    'data-onsite-note': note.tone,
    children: note.text
  })
}

function FieldLabel({ label, required }) {
  return jsxs('span', {
    className: joinClasses(TEXT_SMALL, TEXT_MUTED),
    children: [
      label,
      required
        ? jsx('span', {
            'aria-hidden': true,
            style: { color: ERROR_COLOR },
            children: REQUIRED_MARK
          })
        : null
    ]
  })
}

function FieldError({ name, error }) {
  if (!error) {
    return null
  }

  return jsx('span', {
    className: joinClasses(TEXT_SMALL, ERROR_TEXT_CLASS),
    style: { color: ERROR_COLOR },
    role: 'alert',
    'data-onsite-error': name,
    children: error
  })
}

function Field({
  label, name, value, onChange, placeholder, disabled, required, error, hint
}) {
  return jsxs('label', {
    className: 'flex flex-col gap-1',
    children: [
      jsx(FieldLabel, { label, required }),
      jsx('input', {
        className: INPUT_CLASS,
        style: error ? { borderColor: ERROR_COLOR } : undefined,
        'data-onsite-field': name,
        'aria-invalid': error ? true : undefined,
        'aria-required': required ? true : undefined,
        value,
        placeholder,
        disabled,
        onChange: event => onChange(name, event.target.value)
      }),
      jsx(FieldError, { name, error }),
      hint && !error
        ? jsx('span', {
            className: joinClasses(TEXT_SMALL, TEXT_MUTED),
            children: hint
          })
        : null
    ]
  })
}

// Whether the form still names the key the server made for it. A
// person may type another key's path over it.
function usesMadeKey(form) {
  if (!form.keyCard) {
    return false
  }

  return form.key.trim() === form.madeKey
}

function openKeyGuide() {
  const open = plugin?.os?.openExternal

  if (typeof open === 'function') {
    open(KEY_GUIDE_URL)

    return
  }

  notify('info', `The steps are at ${KEY_GUIDE_URL}`)
}

// The public half of a key the server made. The person adds it to
// their own account on their own machine, by hand. A copy ends in a
// new line, so pasted into a file it is a whole line.
function KeyCard({ form }) {
  const card = form.keyCard
  const who = form.user.trim() || 'the account above'
  const where = form.name.trim() || 'that machine'

  if (!usesMadeKey(form)) {
    return null
  }

  return jsxs('div', {
    className: 'flex flex-col gap-1 rounded border border-(--ui-border) p-2',
    'data-onsite-key-card': true,
    children: [
      jsx('div', {
        children:
          'The Hermes server has a key for this machine. The private ' +
          'half stays on the server. This is the public half:'
      }),
      jsx('code', { className: CODE_CLASS, children: card.public }),
      jsx('div', {
        children:
          `On ${where}, logged in as ${who}, add it to the keys that ` +
          'account accepts. It is one line in a terminal there, and ' +
          'the guide has it.'
      }),
      jsxs('div', {
        className: 'flex items-center gap-2',
        children: [
          jsx(CopyButton, { text: `${card.public}\n` }),
          jsx('button', {
            type: 'button',
            className: BUTTON_CLASS,
            'data-onsite-key-guide': true,
            onClick: openKeyGuide,
            children: 'Show me the steps'
          }),
          jsx('span', {
            className: joinClasses(TEXT_SMALL, TEXT_MUTED),
            children: 'Then press Test connection.'
          })
        ]
      })
    ]
  })
}

function KeyFields({ form, errors, busy, onChange, onMakeKey }) {
  const hasCard = usesMadeKey(form)

  return jsxs('div', {
    className: 'flex flex-col gap-2',
    children: [
      jsx(Field, {
        label: 'Key file on the Hermes server',
        name: 'key',
        value: form.key,
        placeholder: '',
        error: errors.key,
        hint:
          'Leave it empty to use the SSH setup the server already ' +
          'has. With no way in to the server, let it make a key.',
        onChange
      }),
      hasCard
        ? null
        : jsx('button', {
            type: 'button',
            className: joinClasses(BUTTON_CLASS, 'self-start'),
            'data-onsite-make-key': true,
            disabled: busy,
            onClick: onMakeKey,
            children: 'Make a key on the server'
          }),
      jsx(KeyCard, { form })
    ]
  })
}

function Select({ label, name, value, options, onChange }) {
  return jsxs('label', {
    className: 'flex flex-col gap-1',
    children: [
      jsx(FieldLabel, { label }),
      jsx('select', {
        className: INPUT_CLASS,
        'data-onsite-field': name,
        value,
        onChange: event => onChange(name, event.target.value),
        children: options.map(([key, words]) =>
          jsx('option', { value: key, children: words }, key)
        )
      })
    ]
  })
}

function DefaultBox({ form, isFirst, onChange }) {
  const overSsh = form.kind === KIND_SSH
  let hint = ''

  if (form.wasDefault) {
    hint = 'It is the default now. To change that, make another machine the default.'
  }

  if (isFirst && overSsh && !form.isDefault) {
    hint =
      'Left unticked, the Hermes server is added as the default, so ' +
      'sessions in other folders keep running there.'
  }

  return jsxs('div', {
    className: 'flex flex-col gap-1',
    children: [
      jsxs('label', {
        className: 'flex items-center gap-2',
        children: [
          jsx('input', {
            type: 'checkbox',
            'data-onsite-field': 'isDefault',
            checked: form.isDefault,
            disabled: form.wasDefault,
            onChange: event => onChange('isDefault', event.target.checked)
          }),
          jsx('span', {
            children:
              'Make it the default: it runs every session whose ' +
              'folder belongs to no machine'
          })
        ]
      }),
      hint
        ? jsx('span', {
            className: joinClasses(TEXT_SMALL, TEXT_MUTED),
            'data-onsite-default-hint': true,
            children: hint
          })
        : null
    ]
  })
}

function FormButtons({ overSsh, busy, onSave, onTest, onCancel }) {
  return jsxs('div', {
    className: 'flex items-center gap-2',
    children: [
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        'data-onsite-save': true,
        disabled: busy,
        onClick: onSave,
        children: 'Save'
      }),
      overSsh
        ? jsx('button', {
            type: 'button',
            className: BUTTON_CLASS,
            'data-onsite-test': true,
            disabled: busy,
            onClick: onTest,
            children: 'Test connection'
          })
        : null,
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        disabled: busy,
        onClick: onCancel,
        children: 'Cancel'
      })
    ]
  })
}

function SshFields({ form, errors, busy, onChange, onMakeKey }) {
  return [
    jsx(
      Field,
      {
        label: 'Address',
        name: 'host',
        value: form.host,
        placeholder: 'For example: laptop.example',
        required: true,
        error: errors.host,
        onChange
      },
      'host'
    ),
    jsx(
      Field,
      {
        label: 'Log in as',
        name: 'user',
        value: form.user,
        placeholder: 'For example: you',
        required: true,
        error: errors.user,
        onChange
      },
      'user'
    ),
    jsx(
      Field,
      {
        label: 'Port',
        name: 'port',
        value: form.port,
        placeholder: '22',
        error: errors.port,
        hint: 'Leave it empty for 22.',
        onChange
      },
      'port'
    ),
    jsx(KeyFields, { form, errors, busy, onChange, onMakeKey }, 'key'),
    jsx(
      Field,
      {
        label: MOUNT_LABEL,
        name: 'mount',
        value: form.mount,
        placeholder: `For example: ${MOUNT_EXAMPLE}`,
        error: errors.mount,
        onChange
      },
      'mount'
    ),
    jsx(
      Select,
      {
        label: 'Its screen is reached by',
        name: 'screen',
        value: form.screen,
        options: SCREEN_ROUTES,
        onChange
      },
      'screen'
    )
  ]
}

function MachineForm({
  form, errors, note, busy, isFirst, onChange, onSave, onTest, onMakeKey,
  onCancel
}) {
  const overSsh = form.kind === KIND_SSH

  return jsxs('div', {
    className: 'flex flex-col gap-2 rounded border border-(--ui-border) p-3',
    'data-onsite-form': true,
    children: [
      jsx(Field, {
        label: 'Name',
        name: 'name',
        value: form.name,
        placeholder: 'For example: laptop',
        disabled: !form.isNew,
        required: true,
        error: errors.name,
        hint: form.isNew ? 'It is how you and the agent call this machine.' : '',
        onChange
      }),
      jsx(Select, {
        label: 'Where it is',
        name: 'kind',
        value: form.kind,
        options: [
          [KIND_SSH, 'Another machine, over SSH'],
          [KIND_LOCAL, 'The machine Hermes runs on']
        ],
        onChange
      }),
      overSsh
        ? jsx(SshFields, { form, errors, busy, onChange, onMakeKey })
        : null,
      jsxs('label', {
        className: 'flex flex-col gap-1',
        children: [
          jsx(FieldLabel, { label: 'Folders that belong to it, one a line' }),
          jsx('textarea', {
            className: INPUT_CLASS,
            'data-onsite-field': 'prefixes',
            rows: 2,
            value: form.prefixes,
            placeholder: 'For example: /home/you/',
            onChange: event => onChange('prefixes', event.target.value)
          })
        ]
      }),
      jsx(DefaultBox, { form, isFirst, onChange }),
      jsx('div', {
        className: joinClasses(TEXT_SMALL, TEXT_MUTED),
        children: REQUIRED_NOTE
      }),
      jsx(Note, { note }),
      jsx(FormButtons, { overSsh, busy, onSave, onTest, onCancel })
    ]
  })
}

function MachineRow({ name, block, isDefault, busy, onEdit, onRemove }) {
  return jsxs('div', {
    className: 'flex items-center gap-2',
    'data-onsite-machine': name,
    children: [
      jsxs('div', {
        className: 'min-w-0 flex-1',
        children: [
          jsx('span', { className: 'font-medium', children: name }),
          jsx('span', {
            className: TEXT_MUTED,
            children: `  ${describeMachine(block)}`
          }),
          isDefault
            ? jsx('span', {
                className: TEXT_MUTED,
                title: DEFAULT_MEANING,
                'data-onsite-default': name,
                children: '  · default'
              })
            : null
        ]
      }),
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        'data-onsite-edit': name,
        disabled: busy,
        onClick: onEdit,
        children: 'Edit'
      }),
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        'data-onsite-remove': name,
        disabled: busy || isDefault,
        title: isDefault ? 'Make another machine the default first.' : '',
        onClick: onRemove,
        children: 'Remove'
      })
    ]
  })
}

function describeTest(answer, form) {
  if (!answer?.ok) {
    return {
      tone: TONE_ERROR,
      text: answer?.error || 'It could not be tested.'
    }
  }

  if (answer.connected) {
    return {
      tone: TONE_GOOD,
      text: `Connected in ${answer.latency_ms} ms.`
    }
  }

  const detail = answer.detail || 'no answer'
  const refused = usesMadeKey(form) && KEY_REFUSED.test(detail)

  return {
    tone: TONE_ERROR,
    text: `No connection: ${detail}${refused ? KEY_NOT_LET_IN : ''}`
  }
}

// What a save did, all of it. The host may have added the Hermes
// server beside a first machine, and may have turned onsite on.
function describeSave(answer) {
  const parts = [`Saved "${answer.saved}".`]

  if (answer.added) {
    parts.push(
      `"${answer.added}", the machine Hermes runs on, was added as ` +
        'the default, so sessions in other folders still run there.'
    )
  }

  if (answer.turned_on) {
    parts.push(
      'Onsite is now on for this profile. It applies to sessions ' +
        'started from now.'
    )
  }

  return { tone: TONE_GOOD, text: parts.join(' ') }
}

function describeRemoval(answer) {
  const parts = [`Removed "${answer.removed}".`]

  if (answer.key_removed) {
    parts.push(
      'Its key was deleted from the Hermes server. On that machine, ' +
        `the key that ends in onsite-${answer.removed} can be taken ` +
        'out of your account too. The guide says where it is kept.'
    )
  }

  return { tone: TONE_PLAIN, text: parts.join(' ') }
}

function powerWords(settings) {
  if (settings.in_use) {
    return 'Onsite is on for this profile. Sessions started from now use it.'
  }

  const backend = settings.backend || PLAIN_BACKEND

  if (backend === PLAIN_BACKEND) {
    return (
      'Onsite is off for this profile. Every command runs on the ' +
      'Hermes server.'
    )
  }

  return (
    `Onsite is off for this profile, which uses the "${backend}" ` +
    'terminal backend. Turning onsite on takes its place.'
  )
}

// The switch. An older host does not say whether onsite is in use,
// and then there is no switch to draw.
function PowerRow({ settings, busy, onSwitch }) {
  const hasMachines = Object.keys(settings?.targets ?? {}).length > 0

  if (typeof settings?.in_use !== 'boolean') {
    return null
  }

  if (!hasMachines) {
    return null
  }

  return jsxs('div', {
    className:
      'flex items-center gap-2 rounded border border-(--ui-border) p-2',
    'data-onsite-power': settings.in_use ? 'on' : 'off',
    children: [
      jsx(Dot, { tone: settings.in_use ? TONE_UP : TONE_UNKNOWN }),
      jsx('span', {
        className: 'min-w-0 flex-1',
        children: powerWords(settings)
      }),
      jsx('button', {
        type: 'button',
        className: BUTTON_CLASS,
        'data-onsite-switch': settings.in_use ? 'off' : 'on',
        disabled: busy || Boolean(settings.problem),
        onClick: () => onSwitch(!settings.in_use),
        children: settings.in_use ? 'Turn off' : 'Turn on'
      })
    ]
  })
}

function MachineList({ settings, busy, onEdit, onRemove }) {
  const names = Object.keys(settings?.targets ?? {})

  if (!settings) {
    return null
  }

  if (names.length === 0) {
    return jsx('div', {
      className: TEXT_MUTED,
      'data-onsite-empty': true,
      children:
        'No machines yet. Add the computer you sit at, and sessions ' +
        'opened in its folders run there.'
    })
  }

  return jsxs('div', {
    className: 'flex flex-col gap-2',
    children: [
      names.map(name =>
        jsx(
          MachineRow,
          {
            name,
            block: settings.targets[name],
            isDefault: settings.default === name,
            busy,
            onEdit: () => onEdit(name),
            onRemove: () => onRemove(name)
          },
          name
        )
      ),
      jsx('div', {
        className: joinClasses(TEXT_SMALL, TEXT_MUTED),
        'data-onsite-default-meaning': true,
        children: DEFAULT_MEANING
      })
    ]
  })
}

function SettingsPage() {
  const [profile, setProfile] = useState('')
  const [profiles, setProfiles] = useState([])
  const [settings, setSettings] = useState(null)
  const [form, setForm] = useState(null)
  const [errors, setErrors] = useState({})
  const [note, setNote] = useState(null)
  const [busy, setBusy] = useState(false)

  const names = Object.keys(settings?.targets ?? {})

  // The list is the first thing asked for. A host that answered it
  // has the plugin, so a route it then lacks is one it is too old for.
  const describeAskError = (path, error) => {
    if (settings && path !== '/targets' && isMissingPlugin(error)) {
      return OLDER_HOST
    }

    return describeErrorFor(profile, error)
  }

  // One request at a time. Each answer to a save is the whole list
  // again, so the page always shows what the settings file holds.
  const ask = async (path, body, done) => {
    setBusy(true)

    try {
      done(await sendFor(profile, path, body))
    } catch (error) {
      setNote({ tone: TONE_ERROR, text: describeAskError(path, error) })
    }

    setBusy(false)
  }

  const failed = (answer, fallback) => {
    if (answer?.ok) {
      return false
    }

    setNote({ tone: TONE_ERROR, text: answer?.error || fallback })

    return true
  }

  const showList = answer => {
    if (failed(answer, 'The settings could not be read.')) {
      return
    }

    setSettings(answer)
    setForm(null)
    setErrors({})
    setNote(answer.problem ? { tone: TONE_ERROR, text: answer.problem } : null)
  }

  useEffect(() => {
    listProfiles().then(setProfiles)
  }, [])

  useEffect(() => {
    setSettings(null)
    ask('/targets', {}, showList)
  }, [profile])

  // A change to a field takes its own error away, and no other.
  const change = (name, value) => {
    setForm({ ...form, [name]: value })
    setErrors({ ...errors, [name]: '' })
  }

  // True when the form may go to the host. If not, the fields say
  // why and the first of them takes the keyboard.
  const formIsSound = forTest => {
    const found = checkForm(form, names, forTest)

    setErrors(found)

    if (Object.keys(found).length === 0) {
      return true
    }

    setNote({
      tone: TONE_ERROR,
      text: 'Not saved yet. Fix the fields marked above.'
    })
    focusFirstError(found)

    return false
  }

  const save = () => {
    if (!formIsSound(false)) {
      return
    }

    ask(
      '/targets/save',
      {
        name: form.name.trim(),
        target: formToTarget(form),
        default: form.isDefault
      },
      answer => {
        if (failed(answer, 'The machine could not be saved.')) {
          return
        }

        showList(answer)
        setNote(answer.saved ? describeSave(answer) : null)
        refresh()
      }
    )
  }

  const test = () => {
    if (!formIsSound(true)) {
      return
    }

    ask(
      '/targets/test',
      { name: form.name.trim(), target: formToTarget(form) },
      answer => setNote(describeTest(answer, form))
    )
  }

  const makeKey = () => {
    const wrong = checkName(form, names)

    if (wrong) {
      setErrors({ ...errors, name: wrong })
      setNote({
        tone: TONE_ERROR,
        text: 'A key is made for a machine by its name. Fix the name first.'
      })
      focusFirstError({ name: wrong })

      return
    }

    ask('/keys/make', { name: form.name.trim() }, answer => {
      if (failed(answer, 'The key could not be made.')) {
        return
      }

      setForm({
        ...form,
        key: answer.key,
        madeKey: answer.key,
        keyCard: { public: answer.public }
      })
      setNote(null)
    })
  }

  const remove = name =>
    ask('/targets/remove', { name }, answer => {
      if (failed(answer, 'The machine could not be removed.')) {
        return
      }

      showList(answer)
      setNote(answer.removed ? describeRemoval(answer) : null)
      refresh()
    })

  const flip = on =>
    ask('/use', { on }, answer => {
      if (failed(answer, 'Onsite could not be switched.')) {
        return
      }

      setSettings({
        ...settings,
        in_use: answer.in_use,
        backend: answer.backend
      })
      setNote({
        tone: on ? TONE_GOOD : TONE_PLAIN,
        text: on
          ? 'Onsite is on. It applies to sessions started from now.'
          : 'Onsite is off. It applies to sessions started from now.'
      })
      refresh()
    })

  const edit = name => {
    setNote(null)
    setErrors({})
    setForm(
      machineToForm(
        name,
        settings.targets[name],
        settings.default === name,
        settings.keys?.[name]
      )
    )
  }

  const pick = name => {
    setForm(null)
    setErrors({})
    setNote(null)
    setProfile(isAppProfile(name) ? '' : name)
  }

  return jsxs('div', {
    className: 'flex max-w-xl flex-col gap-3 text-[0.8125rem]',
    'data-onsite-settings': true,
    children: [
      jsx('div', {
        children:
          'Onsite runs a session\'s commands and file edits on the ' +
          'machine its folder lives on. A session picks its machine ' +
          'from the folder it is opened in.'
      }),
      jsx(ProfileRow, { profiles, picked: profile, busy, onPick: pick }),
      jsx(PowerRow, { settings, busy, onSwitch: flip }),
      jsx('div', { className: 'font-medium', children: 'Machines' }),
      jsx(MachineList, { settings, busy, onEdit: edit, onRemove: remove }),
      form
        ? jsx(MachineForm, {
            form,
            errors,
            note,
            busy,
            isFirst: names.length === 0,
            onChange: change,
            onSave: save,
            onTest: test,
            onMakeKey: makeKey,
            onCancel: () => {
              setForm(null)
              setErrors({})
              setNote(null)
            }
          })
        : jsx('button', {
            type: 'button',
            className: joinClasses(BUTTON_CLASS, 'self-start'),
            'data-onsite-add': true,
            disabled: busy || !settings,
            onClick: () => {
              setNote(null)
              setErrors({})
              setForm(newMachine(names))
            },
            children: 'Add a machine'
          }),
      form ? null : jsx(Note, { note })
    ]
  })
}

/* ------------------------------------------------------------------ */
/* Registration                                                        */
/* ------------------------------------------------------------------ */

export default {
  id: ID,
  name: NAME,
  description:
    'Shows where a session runs, opens folders on your machines and ' +
    'gives you a place to type what a command asks for.',
  register(ctx) {
    plugin = ctx

    // Says which calls this app has. An older app lacks some, and
    // the plugin then leaves the feature out without a word.
    logStep('loaded', {
      can_ask_hermes: typeof sdk.host?.request === 'function',
      can_open_sessions: typeof sdk.host?.openSession === 'function',
      has_settings_pages: typeof ctx.registerSettingsPage === 'function',
      has_events: typeof ctx.onEvent === 'function'
    })

    ctx.onDispose?.(() => {
      logStep('unloaded')
      plugin = null
    })

    // 1. STATUS CHIP
    ctx.register({
      id: 'chip',
      area: AREA_CHIP,
      order: CHIP_ORDER,
      render: () => jsx(OnsiteChip, {})
    })

    // 2. PANE
    ctx.register({
      id: PANE_ID,
      area: AREA_PANES,
      title: 'Onsite',
      data: { placement: 'right', width: PANE_WIDTH },
      render: () => jsx(OnsitePane, {})
    })

    // 3. YOUR TURN
    ctx.register({
      id: 'your-turn',
      area: AREA_CARD,
      render: () => jsx(YourTurns, {})
    })

    // 5. SETTINGS. One entry, Onsite, and one page. Older apps have
    // no settings pages; the machines can still be set up with
    // `hermes onsite init`.
    ctx.registerSettingsPage?.({
      id: SETTINGS_PAGE_ID,
      title: SETTINGS_PAGE_TITLE,
      icon: SETTINGS_PAGE_ICON,
      render: () => jsx(SettingsPage, {})
    })

    // Status comes from a live probe on the host each time. Nothing
    // here is cached between polls. A window nobody can see does not
    // ask, so a machine is not logged in to for a chip out of sight.
    ctx.setInterval(refreshIfSeen, POLL_MS)

    EVENTS_THAT_CHANGE_STATE.forEach(type => {
      ctx.onEvent?.(type, () => {
        logQuiet(`app event ${type}`)
        refreshIfSeen()
      })
    })

    refresh()
  }
}
