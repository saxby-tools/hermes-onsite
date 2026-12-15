/**
 * Tests for desktop/plugin.js, run with `node --test`.
 *
 * The file is loaded the way Hermes Desktop loads it: as plain ESM
 * whose three allowed imports are rewritten to stand-ins. React is
 * the real one and the page is a real DOM (jsdom). The SDK and the
 * host are fakes, so this shows the plugin's own logic is right. It
 * does not show the plugin inside the real app.
 *
 * React, react-dom and jsdom are borrowed from a Hermes checkout so
 * the repo needs no node_modules. Set HERMES_SRC to point at one.
 * Without it the tests are skipped, not failed.
 */

import assert from 'node:assert/strict'
import fs from 'node:fs'
import { createRequire } from 'node:module'
import os from 'node:os'
import path from 'node:path'
import { test } from 'node:test'
import { fileURLToPath, pathToFileURL } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const PLUGIN_PATH = path.join(HERE, '..', 'onsite', 'desktop', 'plugin.js')

const DEFAULT_HERMES_SRC = path.join(os.homedir(), '.hermes', 'hermes-agent')
const HERMES_SRC = process.env.HERMES_SRC || DEFAULT_HERMES_SRC
const PNPM_DIR = path.join(HERMES_SRC, 'node_modules', '.pnpm')

const COPIED_RESET_MS = 1600

// What the plugin starts each of its console lines with, and the
// console levels it writes them at.
const LOG_TAG = '[onsite]'
const LOG_LEVELS = ['info', 'debug', 'warn']

const ALLOWED_IMPORTS = ['@hermes/plugin-sdk', 'react', 'react/jsx-runtime']
const IMPORT_RE = /(from\s*)(['"])([^'"]+)\2/g

const UP = {
  ok: true,
  target: 'laptop',
  kind: 'ssh',
  label: 'laptop (dev@laptop.example)',
  connected: true,
  detail: '',
  latency_ms: 41,
  cwd: '/home/dev/Development/app',
  reason: 'path_map',
  rows: [
    { name: 'laptop', label: 'laptop (dev@laptop.example)', connected: true },
    { name: 'mac', label: 'mac (Hermes server)', connected: true, default: true }
  ]
}

const DOWN = { ...UP, connected: false, detail: 'connection refused' }

const PROPOSAL = {
  number: 1,
  command: 'echo hi > note.txt',
  why: 'Leaves a note.',
  status: 'pending'
}

function findPackage(prefix, name) {
  if (!fs.existsSync(PNPM_DIR)) {
    return null
  }

  const folder = fs.readdirSync(PNPM_DIR).find(entry => entry.startsWith(prefix))

  if (!folder) {
    return null
  }

  return path.join(PNPM_DIR, folder, 'node_modules', name)
}

const REACT_DOM = findPackage('react-dom@', 'react-dom')
const JSDOM = findPackage('jsdom@', 'jsdom')
const MISSING = !REACT_DOM || !JSDOM
const SKIP = MISSING ? `no Hermes checkout with React and jsdom at ${HERMES_SRC}` : false

function installDom(require) {
  const { JSDOM: Dom } = require(JSDOM)
  const dom = new Dom('<!doctype html><html><body></body></html>', {
    pretendToBeVisual: true
  })

  globalThis.window = dom.window
  globalThis.document = dom.window.document
  globalThis.IS_REACT_ACT_ENVIRONMENT = true

  Object.defineProperty(globalThis, 'navigator', {
    configurable: true,
    value: dom.window.navigator
  })

  return dom
}

// Keeps the plugin's console lines out of the test report and hands
// them to the test instead. Any other line is written as before.
function catchLogs() {
  const logs = []

  for (const level of LOG_LEVELS) {
    const write = console[level].wrappedByOnsiteTests ?? console[level]

    console[level] = (...parts) => {
      if (parts[0] !== LOG_TAG) {
        write.apply(console, parts)

        return
      }

      logs.push([level, ...parts.slice(1)])
    }

    console[level].wrappedByOnsiteTests = write
  }

  return logs
}

function atom(initial) {
  let value = initial

  return {
    get: () => value,
    set: next => {
      value = next
    }
  }
}

function createHost() {
  const calls = { submit: [], notify: [], reveal: [], rpc: [], opened: [] }

  const host = {
    state: {
      cwd: atom('/Users/dev/Development/app'),
      focusedStoredSessionId: atom('stored-1'),
      focusedSessionId: atom('runtime-1'),
      activeSessionId: atom('')
    },
    composer: {
      submit: (sessionId, text) => {
        calls.submit.push([sessionId, text])

        return true
      }
    },
    notify: message => calls.notify.push(message),
    revealPane: id => calls.reveal.push(id),
    request: async (method, params) => {
      calls.rpc.push([method, params])

      return { session_id: 'runtime-new', stored_session_id: 'stored-new' }
    },
    openSession: async (id, options) => {
      calls.opened.push([id, options])
    }
  }

  return { host, calls }
}

// Writes the plugin beside its stand-ins and imports it from there,
// which is what the real loader does with blob URLs.
async function loadPlugin(require, host) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'onsite-desktop-'))
  const reactPath = require.resolve('react')
  const jsxPath = require.resolve('react/jsx-runtime')

  globalThis.__ONSITE_TEST_HOST__ = host

  const shims = {
    '@hermes/plugin-sdk': [
      'export const host = globalThis.__ONSITE_TEST_HOST__',
      "export const cn = (...parts) => parts.filter(Boolean).join(' ')",
      'export const Codicon = globalThis.__ONSITE_TEST_CODICON__',
      ''
    ].join('\n'),
    react: [
      `import React from ${JSON.stringify(pathToFileURL(reactPath).href)}`,
      'export const { useEffect, useState } = React',
      'export default React',
      ''
    ].join('\n'),
    'react/jsx-runtime': [
      `import runtime from ${JSON.stringify(pathToFileURL(jsxPath).href)}`,
      'export const { jsx, jsxs } = runtime',
      ''
    ].join('\n')
  }

  const urls = {}

  for (const [index, name] of ALLOWED_IMPORTS.entries()) {
    const file = path.join(folder, `shim-${index}.mjs`)

    fs.writeFileSync(file, shims[name])
    urls[name] = pathToFileURL(file).href
  }

  const source = fs.readFileSync(PLUGIN_PATH, 'utf8')
  const rewritten = source.replace(IMPORT_RE, (whole, pre, quote, spec) => {
    if (!urls[spec]) {
      return whole
    }

    return `${pre}${quote}${urls[spec]}${quote}`
  })

  const target = path.join(folder, 'plugin.mjs')

  fs.writeFileSync(target, rewritten)

  return (await import(pathToFileURL(target).href)).default
}

function createContext(backend) {
  const made = {
    contributions: {}, intervals: [], events: {}, copied: [], requests: [],
    pages: []
  }

  const ctx = {
    register: item => {
      made.contributions[item.id] = item
    },
    rest: async (route, options) => {
      made.requests.push([route, options])

      if (backend.fail) {
        throw new Error(backend.fail)
      }

      if (route === '/status') {
        return backend.status
      }

      if (backend.routes[route]) {
        return backend.routes[route](options?.body)
      }

      if (route === '/proposals') {
        return { items: backend.proposals }
      }

      // A route this stand-in host was not given is one it does not
      // have, which is how an older host answers a newer app.
      throw new Error(`404 Not Found: ${route}`)
    },
    registerSettingsPage: page => {
      made.pages.push(page)
    },
    setInterval: fn => {
      made.intervals.push(fn)

      return () => {}
    },
    onEvent: (type, listener) => {
      made.events[type] = listener

      return () => {}
    },
    onDispose: () => {},
    os: {
      writeClipboard: async text => {
        made.copied.push(text)

        return true
      }
    }
  }

  return { ctx, made }
}

async function setup() {
  const require = createRequire(path.join(REACT_DOM, 'package.json'))

  installDom(require)

  const logs = catchLogs()
  const React = require('react')
  const { createRoot } = require('react-dom/client')
  const { host, calls } = createHost()
  const plugin = await loadPlugin(require, host)
  const backend = { status: UP, proposals: [], fail: '', routes: {} }
  const { ctx, made } = createContext(backend)

  const mount = async node => {
    const box = document.createElement('div')

    document.body.appendChild(box)

    await React.act(async () => {
      createRoot(box).render(node)
    })

    return box
  }

  const settle = async work => {
    await React.act(async () => {
      await work?.()
      await new Promise(resolve => setTimeout(resolve, 0))
    })
  }

  const click = async element => {
    await React.act(async () => {
      element.dispatchEvent(new window.MouseEvent('click', { bubbles: true }))
      await new Promise(resolve => setTimeout(resolve, 0))
    })
  }

  // React reads a field's value through its own setter, so the
  // element's native one is used and a real event is sent after it.
  const choose = async (element, value) => {
    const owner = Object.getPrototypeOf(element)
    const setValue = Object.getOwnPropertyDescriptor(owner, 'value').set

    await React.act(async () => {
      setValue.call(element, value)
      element.dispatchEvent(new window.Event('change', { bubbles: true }))
      await new Promise(resolve => setTimeout(resolve, 0))
    })
  }

  await settle(() => plugin.register(ctx))

  return {
    React, backend, calls, choose, click, ctx, host, logs, made, mount,
    plugin, settle
  }
}

test('the file imports only what the desktop loader allows', () => {
  const source = fs.readFileSync(PLUGIN_PATH, 'utf8')
  const imports = [...source.matchAll(/^import .* from '([^']+)'$/gm)].map(m => m[1])

  assert.deepEqual(imports.sort(), [...ALLOWED_IMPORTS].sort())
  assert.equal(/\bimport\s*\(/.test(source.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')), false)
  assert.equal(/<[A-Z][A-Za-z]*[\s/>]/.test(source), false, 'no JSX syntax')
})

test('it registers a chip, a pane and a run card', { skip: SKIP }, async () => {
  const { made, plugin } = await setup()

  assert.equal(plugin.id, 'onsite')
  assert.equal(made.contributions.chip.area, 'statusBar.right')
  assert.equal(made.contributions.pane.area, 'panes')
  assert.equal(made.contributions['run-card'].area, 'transcript.directives')
  assert.equal(made.contributions['run-card'].data.name, 'onsite-run')
  assert.equal(made.intervals.length, 1)
})

test('it asks the host with a POST body, not a query string', { skip: SKIP }, async () => {
  const { made } = await setup()
  const [route, options] = made.requests[0]

  assert.equal(route, '/status')
  assert.equal(options.method, 'POST')
  assert.equal(options.body.cwd, '/Users/dev/Development/app')
  assert.deepEqual(options.body.session_ids, ['stored-1', 'runtime-1'])
})

test('the chip changes state when the target goes down and comes back', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())
  const chip = () => box.querySelector('[data-onsite-chip]')

  assert.equal(chip().getAttribute('data-onsite-chip'), 'up')
  assert.match(chip().textContent, /onsite: laptop/)
  assert.match(chip().textContent, /Development\/app/)
  assert.match(chip().getAttribute('title'), /connected \(41 ms\)/)

  backend.status = DOWN
  await settle(made.intervals[0])

  assert.equal(chip().getAttribute('data-onsite-chip'), 'down')
  assert.match(chip().getAttribute('title'), /not reachable \(connection refused\)/)

  backend.status = UP
  await settle(made.intervals[0])

  assert.equal(chip().getAttribute('data-onsite-chip'), 'up')
})

test('the chip says why a session\'s files cannot be shown', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())
  const chip = () => box.querySelector('[data-onsite-chip]')

  assert.doesNotMatch(chip().getAttribute('title'), /Files:/)

  backend.status = { ...UP, mount_error: 'this server has no `sshfs`.' }
  await settle(made.intervals[0])

  assert.match(chip().getAttribute('title'), /Files: this server has no `sshfs`\./)
})

test('the chip says so when the host has no plugin', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())

  backend.fail = 'HTTP 404'
  await settle(made.intervals[0])

  const chip = box.querySelector('[data-onsite-chip]')

  assert.equal(chip.getAttribute('data-onsite-chip'), 'down')
  assert.match(chip.textContent, /not set up/)
  assert.match(chip.getAttribute('title'), /no onsite plugin enabled/)
})

test('a server that does not answer is not called "not set up"', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())

  backend.fail = 'timed out after 8000 ms'
  await settle(made.intervals[0])

  const chip = box.querySelector('[data-onsite-chip]')

  assert.match(chip.textContent, /no answer/)
  assert.doesNotMatch(chip.textContent, /not set up/)
  assert.match(chip.title, /did not answer onsite: timed out/)
})

test('the chip names the profile that has no plugin', { skip: SKIP }, async () => {
  const { backend, host, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())

  // A gateway that serves several profiles: the app is still on the
  // default one, which does not have the plugin.
  host.state.profile = atom('default')
  backend.fail = 'HTTP 404'
  await settle(made.intervals[0])

  const title = box.querySelector('[data-onsite-chip]').getAttribute('title')

  assert.match(title, /asked the "default" profile/)
  assert.match(title, /no onsite plugin enabled/)
})

test('the chip says when the chat in view is another profile\'s', { skip: SKIP }, async () => {
  const { backend, host, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())

  // The Bots tab: the chat is the test profile's, but the app's
  // requests still go to the default one.
  host.state.profile = atom('default')
  host.state.focusedSessionProfile = atom('buster')
  backend.fail = 'HTTP 404'
  await settle(made.intervals[0])

  const title = box.querySelector('[data-onsite-chip]').getAttribute('title')

  assert.match(title, /This chat belongs to the "buster" profile/)
  assert.match(title, /asked the "default" profile/)
  assert.match(title, /Pick "buster" in the Sessions tab/)
})

test('clicking the chip opens the pane', { skip: SKIP }, async () => {
  const { calls, click, made, mount } = await setup()
  const box = await mount(made.contributions.chip.render())

  await click(box.querySelector('[data-onsite-chip]'))

  assert.deepEqual(calls.reveal, ['onsite:pane'])
})

test('the machine list is asked for only while the pane is open', { skip: SKIP }, async () => {
  const { made, mount, settle } = await setup()
  const asked = () => made.requests.filter(([route]) => route === '/status')

  assert.equal(asked()[0][1].body.rows, false)

  await mount(made.contributions.pane.render())
  await settle()

  assert.equal(asked()[asked().length - 1][1].body.rows, true)
})

test('the pane keeps its machine list when an answer comes without one', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.pane.render())

  await settle()

  const { rows, ...bare } = UP

  backend.status = bare
  await settle(made.intervals[0])

  assert.equal(rows.length, 2)
  assert.match(box.textContent, /mac \(Hermes server\)/)
})

test('the pane paints the same surface as the panes beside it', { skip: SKIP }, async () => {
  const { made, mount, settle } = await setup()
  const box = await mount(made.contributions.pane.render())

  await settle()

  const pane = box.querySelector('[data-onsite-pane]')

  assert.match(pane.className, /bg-\(--ui-sidebar-surface-background\)/)
})

test('a window out of sight does not ask the host', { skip: SKIP }, async () => {
  const { made, settle } = await setup()
  let state = 'hidden'

  Object.defineProperty(document, 'visibilityState', {
    configurable: true,
    get: () => state
  })

  const before = made.requests.length

  await settle(made.intervals[0])
  await settle(made.events['tool.complete'])

  assert.equal(made.requests.length, before)

  state = 'visible'
  await settle(made.intervals[0])

  assert.ok(made.requests.length > before)
})

test('a host that does not allow /run greys Run out and says how to allow it', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.status = { ...UP, run_allowed: false }
  backend.proposals = [PROPOSAL]
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())
  const run = box.querySelector('[data-action="run"]')
  const note = box.querySelector('[data-onsite-run-off]')

  assert.equal(run.disabled, true)
  assert.match(note.textContent, /Run is off for this profile/)
  assert.match(note.textContent, /allow_gateway_injection true/)

  await click(run)

  assert.deepEqual(calls.submit, [])
  assert.ok(box.querySelector('[data-action="copy"]'))
})

test('a host that gives the app the words for Run never greys it out', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()

  backend.status = { ...UP, run_allowed: false, run_from_app: true }
  backend.proposals = [PROPOSAL]
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())

  assert.equal(box.querySelector('[data-action="run"]').disabled, false)
  assert.equal(box.querySelector('[data-onsite-run-off]'), null)
})

test('a host that says nothing about /run leaves Run as it was', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())

  assert.equal(box.querySelector('[data-action="run"]').disabled, false)
  assert.equal(box.querySelector('[data-onsite-run-off]'), null)
})

const RUN_WORDS = 'Run proposed command #1 now with the terminal tool.'

test('Run sends the host\'s words as the person\'s own message', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  backend.routes['/run/request'] = () => ({ ok: true, number: 1, text: RUN_WORDS })
  backend.routes['/run/sent'] = () => ({ ok: true, number: 1 })
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())
  const run = box.querySelector('[data-action="run"]')

  await click(run)

  const asked = made.requests.filter(([route]) => route.startsWith('/run/'))

  assert.deepEqual(calls.submit, [['stored-1', RUN_WORDS]])
  assert.deepEqual(asked.map(([route]) => route), ['/run/request', '/run/sent'])
  assert.deepEqual(asked[0][1].body.number, 1)
  assert.deepEqual(asked[0][1].body.session_ids, ['stored-1', 'runtime-1'])
  assert.equal(run.textContent, 'Sent')
})

test('a run card asks for its words under its own chat first', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  backend.routes['/run/request'] = () => ({ ok: true, number: 1, text: RUN_WORDS })
  backend.routes['/run/sent'] = () => ({ ok: true, number: 1 })
  await settle(made.intervals[0])

  const render = made.contributions['run-card'].data.render
  const box = await mount(render({ attrs: { n: '1' }, sessionId: 'chat-7', streaming: false }))

  await click(box.querySelector('[data-action="run"]'))

  const asked = made.requests.find(([route]) => route === '/run/request')

  assert.deepEqual(asked[1].body.session_ids, ['chat-7', 'stored-1', 'runtime-1'])
  assert.deepEqual(calls.submit, [['chat-7', RUN_WORDS]])
})

// The app's page, as far as the plugin reads it after Run: what the
// person said, and the row of a tool call with the control that
// opens it.
function addSaid(words) {
  const said = document.createElement('span')

  said.setAttribute('data-slot', 'aui_user-message-text')
  said.textContent = words
  document.body.appendChild(said)

  return said
}

function addRow() {
  const row = document.createElement('div')
  const control = document.createElement('button')

  row.setAttribute('data-tool-row', '')
  control.setAttribute('aria-expanded', 'false')
  control.presses = 0

  control.addEventListener('click', () => {
    control.presses += 1
    control.setAttribute('aria-expanded', 'true')
  })

  row.appendChild(control)
  document.body.appendChild(row)

  return control
}

// Hermes Desktop 1.0 folds a finished reply's tool calls into one
// line. Its control is the same kind as a row's.
function addFold() {
  const fold = document.createElement('div')
  const control = document.createElement('button')

  fold.setAttribute('data-slot', 'aui_turn-work-summary')
  control.setAttribute('aria-expanded', 'false')
  control.presses = 0

  control.addEventListener('click', () => {
    control.presses += 1
    control.setAttribute('aria-expanded', 'true')
  })

  fold.appendChild(control)
  document.body.appendChild(fold)

  return control
}

// The plugin watches the page only where the page can be watched.
// The watch ends on a long timer, which is held here and dropped at
// the end, so a test does not wait ten minutes for it.
function watchablePage() {
  const realTimeout = globalThis.setTimeout
  const held = []

  globalThis.MutationObserver = window.MutationObserver
  globalThis.Node = window.Node

  globalThis.setTimeout = (work, wait, ...rest) => {
    const timer = realTimeout(work, wait, ...rest)

    if (wait >= 60000) {
      held.push(timer)
    }

    return timer
  }

  return () => {
    held.forEach(timer => clearTimeout(timer))
    globalThis.setTimeout = realTimeout
    delete globalThis.MutationObserver
    delete globalThis.Node
  }
}

async function pressRun(ready) {
  const { backend, click, made, mount, settle } = ready

  backend.proposals = [PROPOSAL]
  backend.routes['/run/request'] = () => ({ ok: true, number: 1, text: RUN_WORDS })
  backend.routes['/run/sent'] = () => ({ ok: true, number: 1 })
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())

  await click(box.querySelector('[data-action="run"]'))
}

test('Run opens the row of its command, each time the app draws it', { skip: SKIP }, async () => {
  const ready = await setup()
  const restore = watchablePage()

  try {
    const earlier = addRow()

    await pressRun(ready)

    addSaid(`${RUN_WORDS} Run it exactly as written.`)

    const live = addRow()
    const second = addRow()

    await ready.settle()

    assert.equal(live.presses, 1)
    assert.equal(earlier.presses, 0, 'a row from before the message')
    assert.equal(second.presses, 0, 'only the first call is the command')

    // A person closes it. That drawing is not pressed a second time.
    live.setAttribute('aria-expanded', 'false')
    document.body.appendChild(document.createElement('p'))
    await ready.settle()

    assert.equal(live.presses, 1)

    // The reply ends and the app draws the row again, closed.
    live.parentElement.remove()
    second.parentElement.remove()

    const redrawn = addRow()

    await ready.settle()

    assert.equal(redrawn.presses, 1)
  } finally {
    restore()
  }
})

test('Run opens the folded reply, then the row under it', { skip: SKIP }, async () => {
  const ready = await setup()
  const restore = watchablePage()

  try {
    const earlier = addFold()

    await pressRun(ready)

    addSaid(`${RUN_WORDS} Run it exactly as written.`)

    // The reply is done: the app shows one closed line and no row.
    const fold = addFold()

    await ready.settle()

    assert.equal(fold.presses, 1)
    assert.equal(earlier.presses, 0, 'a fold from before the message')

    // Opened, the app draws the row under it, closed.
    const row = addRow()

    await ready.settle()

    assert.equal(row.presses, 1)

    // A person closes the fold. It is not pressed a second time.
    fold.setAttribute('aria-expanded', 'false')
    document.body.appendChild(document.createElement('p'))
    await ready.settle()

    assert.equal(fold.presses, 1)
  } finally {
    restore()
  }
})

test('a row under a later message is not opened', { skip: SKIP }, async () => {
  const ready = await setup()
  const restore = watchablePage()

  try {
    await pressRun(ready)

    addSaid(`${RUN_WORDS} Run it exactly as written.`)
    addSaid('Never mind. List the files.')

    const later = addRow()

    await ready.settle()

    assert.equal(later.presses, 0)
  } finally {
    restore()
  }
})

test('Run sends nothing when the host knows no such command', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  backend.routes['/run/request'] = () => ({
    ok: false,
    error: 'There is no proposed command #1 in this session.'
  })
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())
  const run = box.querySelector('[data-action="run"]')

  await click(run)

  assert.deepEqual(calls.submit, [])
  assert.equal(run.textContent, 'Run')
  assert.match(calls.notify[0].message, /no proposed command #1/)
})

test('a chat box that takes nothing is not recorded as sent', { skip: SKIP }, async () => {
  const { backend, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  backend.routes['/run/request'] = () => ({ ok: true, number: 1, text: RUN_WORDS })
  backend.routes['/run/sent'] = () => ({ ok: true, number: 1 })
  await settle(made.intervals[0])

  globalThis.__ONSITE_TEST_HOST__.composer.submit = () => false

  const box = await mount(made.contributions.pane.render())

  await click(box.querySelector('[data-action="run"]'))

  assert.equal(made.requests.some(([route]) => route === '/run/sent'), false)
})

test('on an older host the pane lists proposed commands and Run sends /run N', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL, { ...PROPOSAL, number: 2, status: 'sent' }]
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())
  const blocks = box.querySelectorAll('[data-proposal]')

  assert.equal(blocks.length, 1, 'only pending commands are listed')
  assert.match(blocks[0].textContent, /echo hi > note\.txt/)
  assert.match(blocks[0].textContent, /Leaves a note\./)
  assert.match(box.textContent, /laptop \(dev@laptop\.example\)/)

  const run = blocks[0].querySelector('[data-action="run"]')

  await click(run)

  assert.deepEqual(calls.submit, [['stored-1', '/run 1']])
  assert.equal(run.textContent, 'Sent')
  assert.equal(run.disabled, true)
})

test('Copy puts the exact command on the clipboard', { skip: SKIP }, async () => {
  const { backend, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  await settle(made.intervals[0])

  const box = await mount(made.contributions.pane.render())

  const copy = box.querySelector('[data-action="copy"]')

  await click(copy)

  assert.deepEqual(made.copied, ['echo hi > note.txt'])
  assert.equal(copy.textContent, 'Copied')

  // The label resets on a timer. Waiting it out keeps the reset
  // inside the test instead of firing after it.
  await settle(() => new Promise(resolve => setTimeout(resolve, COPIED_RESET_MS)))

  assert.equal(copy.textContent, 'Copy')
})

test('the run card runs in the chat it was drawn in', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.proposals = [PROPOSAL]
  await settle(made.intervals[0])

  const render = made.contributions['run-card'].data.render
  const box = await mount(render({ attrs: { n: '1' }, sessionId: 'chat-7', streaming: false }))

  assert.match(box.textContent, /Proposed command #1/)
  assert.match(box.textContent, /echo hi > note\.txt/)

  await click(box.querySelector('[data-action="run"]'))

  assert.deepEqual(calls.submit, [['chat-7', '/run 1']])
})

test('a run card whose command was sent stays sent after a reload', { skip: SKIP }, async () => {
  const { backend, calls, click, made, mount, settle } = await setup()

  backend.proposals = [{ ...PROPOSAL, status: 'sent' }]
  await settle(made.intervals[0])

  const render = made.contributions['run-card'].data.render
  const box = await mount(render({ attrs: { n: '1' }, sessionId: 'chat-7', streaming: false }))
  const button = box.querySelector('[data-action="run"]')

  assert.equal(button.textContent, 'Sent')
  assert.equal(button.disabled, true)

  await click(button)

  assert.deepEqual(calls.submit, [])
})

test('the run card works on an app that sends no session id', { skip: SKIP }, async () => {
  const { calls, click, made, mount } = await setup()
  const render = made.contributions['run-card'].data.render
  const box = await mount(render({ attrs: { n: '3' }, streaming: false }))

  await click(box.querySelector('[data-action="run"]'))

  assert.deepEqual(calls.submit, [[null, '/run 3']])
})

test('the run card ignores attributes that are not a plain number', { skip: SKIP }, async () => {
  const { made, mount } = await setup()
  const render = made.contributions['run-card'].data.render

  for (const n of ['1; rm -rf /', '-1', '', 'one', '1234567']) {
    const box = await mount(render({ attrs: { n }, sessionId: null, streaming: false }))

    assert.equal(box.querySelector('[data-proposal]'), null, `n=${n}`)
  }
})

test('a failed send tells the user what to type instead', { skip: SKIP }, async () => {
  const { calls, click, made, mount } = await setup()
  const render = made.contributions['run-card'].data.render
  const box = await mount(render({ attrs: { n: '4' }, sessionId: 'gone', streaming: false }))

  globalThis.__ONSITE_TEST_HOST__.composer.submit = () => false

  const run = box.querySelector('[data-action="run"]')

  await click(run)

  assert.equal(run.textContent, 'Run')
  assert.match(calls.notify[0].message, /Type \/run 4/)
})

/* ------------------------------------------------------------------ */
/* 4. MACHINES IN THE PANE                                             */
/* ------------------------------------------------------------------ */

const TWO_MACHINES = {
  ...UP,
  rows: [
    {
      name: 'laptop',
      kind: 'ssh',
      label: 'laptop (dev@laptop.example)',
      connected: true,
      mount_error: ''
    },
    {
      name: 'mac',
      kind: 'local',
      label: 'mac (Hermes server)',
      connected: true,
      mount_error: ''
    }
  ]
}

const MOUNT = '/host/.local/share/onsite/mount/work/laptop'

async function openPaneMachines() {
  const made = await setup()

  made.backend.status = TWO_MACHINES
  made.backend.routes['/open'] = body => ({
    ok: true,
    target: body.target,
    cwd: `${MOUNT}/home/dev`,
    path: '/home/dev'
  })

  await made.settle(made.made.intervals[0])

  const box = await made.mount(made.made.contributions.pane.render())

  return { ...made, box }
}

test('only a machine reached over SSH gets a New session button', { skip: SKIP }, async () => {
  const { box } = await openPaneMachines()
  const buttons = [...box.querySelectorAll('[data-onsite-new-session]')]

  assert.deepEqual(
    buttons.map(button => button.getAttribute('data-onsite-new-session')),
    ['laptop']
  )
  assert.equal(buttons[0].textContent, 'New session')
  assert.equal(box.querySelectorAll('[data-onsite-machine-row]').length, 2)
})

test('the two buttons of a machine sit in one bar under its name', { skip: SKIP }, async () => {
  const { box } = await openPaneMachines()
  const bars = [...box.querySelectorAll('[data-onsite-machine-buttons]')]

  assert.deepEqual(
    bars.map(bar => bar.getAttribute('data-onsite-machine-buttons')),
    ['laptop']
  )
  assert.deepEqual(
    [...bars[0].querySelectorAll('button')].map(button => button.textContent),
    ['New session', 'Open project']
  )
  assert.equal(bars[0].style.display, 'grid')
  assert.equal(bars[0].parentElement.getAttribute('data-onsite-machine-row'), 'laptop')
})

test('the pane lists no folders until Open project is clicked', { skip: SKIP }, async () => {
  const { box, made } = await openPaneMachines()

  assert.equal(box.querySelector('[data-onsite-chooser]'), null)
  assert.equal(made.requests.some(([route]) => route === '/browse'), false)
})

const HOME_FOLDERS = {
  ok: true,
  target: 'laptop',
  cwd: `${MOUNT}/home/dev`,
  path: '/home/dev',
  parent: '/home',
  more: false,
  folders: [
    { name: '.cache', path: '/home/dev/.cache' },
    { name: 'site', path: '/home/dev/site' },
    { name: 'work', path: '/home/dev/work' }
  ]
}

const SITE_FOLDER = {
  ok: true,
  target: 'laptop',
  cwd: `${MOUNT}/home/dev/site`,
  path: '/home/dev/site',
  parent: '/home/dev',
  more: false,
  folders: []
}

const WORK_FOLDER = {
  ok: true,
  target: 'laptop',
  cwd: `${MOUNT}/home/dev/work`,
  path: '/home/dev/work',
  parent: '/home/dev',
  more: false,
  folders: [{ name: 'api', path: '/home/dev/work/api' }]
}

const API_FOLDER = {
  ok: true,
  target: 'laptop',
  cwd: `${MOUNT}/home/dev/work/api`,
  path: '/home/dev/work/api',
  parent: '/home/dev/work',
  more: false,
  folders: [{ name: '.git', path: '/home/dev/work/api/.git' }]
}

const USERS_FOLDER = {
  ok: true,
  target: 'laptop',
  cwd: `${MOUNT}/home`,
  path: '/home',
  parent: '/',
  more: false,
  folders: [{ name: 'dev', path: '/home/dev' }]
}

const ROOT_FOLDER = {
  ok: true,
  target: 'laptop',
  cwd: MOUNT,
  path: '/',
  parent: '',
  more: false,
  folders: [{ name: 'home', path: '/home' }]
}

const PLACES = {
  '': HOME_FOLDERS,
  '/home/dev': HOME_FOLDERS,
  '/home/dev/site': SITE_FOLDER,
  '/home/dev/work': WORK_FOLDER,
  '/home/dev/work/api': API_FOLDER,
  '/home': USERS_FOLDER,
  '/': ROOT_FOLDER
}

async function openChooser(browse = body => PLACES[body.path]) {
  const made = await openPaneMachines()

  made.backend.routes['/browse'] = browse

  await made.click(made.box.querySelector('[data-onsite-open-project="laptop"]'))

  return made
}

function browsed(made) {
  return made.requests
    .filter(([route]) => route === '/browse')
    .map(([, options]) => options.body)
}

function listed(box) {
  return [...box.querySelectorAll('[data-onsite-folder]')].map(row => row.textContent)
}

function folderRow(box, folder) {
  return box.querySelector(`[data-onsite-folder="${folder}"]`)
}

function notes(box) {
  return [...box.querySelectorAll('[data-onsite-folder-note]')].map(row => row.textContent)
}

function pickedPath(box) {
  return box.querySelector('[data-onsite-chooser-path]').textContent
}

test('Open project shows the folders where a login lands, as a tree', { skip: SKIP }, async () => {
  const { box, made } = await openChooser()

  assert.deepEqual(browsed(made), [{ target: 'laptop', path: '' }])
  assert.equal(box.querySelector('[data-onsite-chooser-top]').textContent, 'dev')
  assert.equal(pickedPath(box), '/home/dev', 'the top folder is the pick until another is')
  assert.deepEqual(listed(box), ['site', 'work'])
})

test('the tree is drawn with the Files pane\'s own icons and sizes', { skip: SKIP }, async () => {
  const { box, click } = await openChooser()

  await click(folderRow(box, '/home/dev/work'))

  const closed = folderRow(box, '/home/dev/site')
  const opened = folderRow(box, '/home/dev/work')

  assert.ok(closed.querySelector('i.codicon.codicon-folder'))
  assert.ok(opened.querySelector('i.codicon.codicon-folder-opened'))
  assert.equal(closed.querySelector('i').style.fontSize, '0.875rem')
  assert.match(closed.className, /row-hover/)
  assert.match(closed.className, /leading-\(--file-tree-row-height\)/)
  assert.equal(closed.style.height, 'var(--file-tree-row-height, 1.375rem)')
  assert.equal(closed.style.paddingLeft, '17px')
})

test('the tree uses the app\'s icon component when the app has one', { skip: SKIP }, async () => {
  const asked = []

  globalThis.__ONSITE_TEST_CODICON__ = props => {
    asked.push(props.name)

    return null
  }

  try {
    const { box } = await openChooser()

    assert.ok(asked.includes('folder'))
    assert.equal(box.querySelector('i.codicon'), null, 'no icon drawn by hand')
  } finally {
    delete globalThis.__ONSITE_TEST_CODICON__
  }
})

test('the tree paints no colour of its own', () => {
  const source = fs.readFileSync(PLUGIN_PATH, 'utf8')
  const start = source.indexOf('const TREE_ROW_CLASS')
  const end = source.indexOf('const TREE_ROW_HEIGHT')
  const classes = source.slice(start, end)

  assert.ok(classes.length > 500, 'the class names were found')
  assert.doesNotMatch(classes, /#[0-9a-f]{3,6}\b|rgb\(|hsl\(/i)
})

test('hidden folders show when the eye is clicked', { skip: SKIP }, async () => {
  const { box, click } = await openChooser()
  const eye = box.querySelector('[data-onsite-folders-hidden]')

  assert.equal(eye.title, 'Show hidden folders (1)')
  assert.equal(eye.getAttribute('aria-pressed'), 'false')
  assert.ok(eye.querySelector('.codicon-eye-closed'))

  await click(eye)

  assert.deepEqual(listed(box), ['.cache', 'site', 'work'])
  assert.equal(eye.title, 'Hide hidden folders')
  assert.equal(eye.getAttribute('aria-pressed'), 'true')
})

test('a click on a folder picks it and opens it in place', { skip: SKIP }, async () => {
  const { box, click, made } = await openChooser()

  await click(folderRow(box, '/home/dev/work'))

  assert.deepEqual(browsed(made).map(body => body.path), ['', '/home/dev/work'])
  assert.deepEqual(listed(box), ['site', 'work', 'api'])
  assert.equal(pickedPath(box), '/home/dev/work')
  assert.equal(folderRow(box, '/home/dev/work').getAttribute('aria-expanded'), 'true')
  assert.equal(folderRow(box, '/home/dev/work').getAttribute('aria-current'), 'true')
  assert.equal(folderRow(box, '/home/dev/work/api').style.paddingLeft, '27px')
})

test('a click on the picked folder closes it, and it is not read again', { skip: SKIP }, async () => {
  const { box, click, made } = await openChooser()

  await click(folderRow(box, '/home/dev/work'))
  await click(folderRow(box, '/home/dev/work'))

  assert.deepEqual(listed(box), ['site', 'work'])
  assert.equal(pickedPath(box), '/home/dev/work', 'it stays the pick')

  await click(folderRow(box, '/home/dev/work'))

  assert.deepEqual(listed(box), ['site', 'work', 'api'])
  assert.deepEqual(browsed(made).map(body => body.path), ['', '/home/dev/work'])
})

test('picking another folder leaves the open ones open', { skip: SKIP }, async () => {
  const { box, click } = await openChooser()

  await click(folderRow(box, '/home/dev/work'))
  await click(folderRow(box, '/home/dev/site'))

  assert.deepEqual(listed(box), ['site', 'work', 'api'])
  assert.equal(pickedPath(box), '/home/dev/site')
  assert.equal(folderRow(box, '/home/dev/work').getAttribute('aria-current'), null)
})

test('a folder with nothing to show says which kind of nothing', { skip: SKIP }, async () => {
  const { box, click } = await openChooser()

  await click(folderRow(box, '/home/dev/site'))

  assert.deepEqual(notes(box), ['No folders in here.'])

  await click(folderRow(box, '/home/dev/work'))
  await click(folderRow(box, '/home/dev/work/api'))

  assert.deepEqual(notes(box), ['No folders in here.', 'Only hidden folders in here.'])
})

test('a click on the name above the tree picks the top folder again', { skip: SKIP }, async () => {
  const { box, click } = await openChooser()

  await click(folderRow(box, '/home/dev/site'))
  await click(box.querySelector('[data-onsite-chooser-top]'))

  assert.equal(pickedPath(box), '/home/dev')
  assert.equal(folderRow(box, '/home/dev/site').getAttribute('aria-current'), null)
})

test('Up puts the folder above on top and keeps what was open', { skip: SKIP }, async () => {
  const { box, click, made } = await openChooser()
  const up = box.querySelector('[data-onsite-chooser-up]')

  assert.equal(up.title, 'Up to /home')

  await click(folderRow(box, '/home/dev/work'))
  await click(up)

  assert.deepEqual(browsed(made).map(body => body.path), ['', '/home/dev/work', '/home'])
  assert.equal(box.querySelector('[data-onsite-chooser-top]').textContent, 'home')
  assert.deepEqual(listed(box), ['dev', 'site', 'work', 'api'])
  assert.equal(pickedPath(box), '/home/dev/work', 'the pick is kept')
})

test('Up stops at the top of the disk', { skip: SKIP }, async () => {
  const { box, click } = await openChooser()

  await click(box.querySelector('[data-onsite-chooser-up]'))
  await click(box.querySelector('[data-onsite-chooser-up]'))

  assert.equal(box.querySelector('[data-onsite-chooser-top]').textContent, '/')
  assert.equal(box.querySelector('[data-onsite-chooser-up]').disabled, true)
})

test('Open as project opens the picked folder, named after it', { skip: SKIP }, async () => {
  const { box, calls, click } = await openChooser()

  await click(folderRow(box, '/home/dev/site'))
  await click(box.querySelector('[data-onsite-chooser-open]'))

  const cwd = `${MOUNT}/home/dev/site`

  assert.deepEqual(projectCalls(calls), [
    ['projects.create', { name: 'site', folders: [cwd], primary_path: cwd, use: true }]
  ])
  assert.deepEqual(sessionCalls(calls), [
    ['session.create', { cwd, cwd_explicit: true, source: 'desktop' }],
    ['session.list', { title: 'site on laptop' }],
    ['session.title', { session_id: 'runtime-new', title: 'site on laptop' }]
  ])
  assert.deepEqual(calls.opened, [['stored-new', { expectHistory: false }]])
  assert.equal(box.querySelector('[data-onsite-chooser]'), null, 'the tree closes')
})

test('with no folder clicked, Open as project opens the top folder', { skip: SKIP }, async () => {
  const { box, calls, click } = await openChooser()

  await click(box.querySelector('[data-onsite-chooser-open]'))

  const cwd = `${MOUNT}/home/dev`

  assert.deepEqual(projectCalls(calls), [
    ['projects.create', { name: 'dev', folders: [cwd], primary_path: cwd, use: true }]
  ])
})

test('Cancel closes the tree and opens nothing', { skip: SKIP }, async () => {
  const { box, calls, click } = await openChooser()

  await click(box.querySelector('[data-onsite-chooser-cancel]'))

  assert.equal(box.querySelector('[data-onsite-chooser]'), null)
  assert.deepEqual(calls.opened, [])
})

test('a folder that cannot be read says why and cannot be opened', { skip: SKIP }, async () => {
  const { box, click } = await openChooser(body => {
    if (body.path === '/home/dev/site') {
      return { ok: false, error: '/home/dev/site on laptop could not be read: Permission denied' }
    }

    return PLACES[body.path]
  })

  await click(folderRow(box, '/home/dev/site'))

  assert.match(box.querySelector('[data-onsite-chooser] [role="alert"]').textContent, /Permission denied/)
  assert.deepEqual(notes(box), ['Could not be read'])
  assert.ok(box.querySelector('[data-onsite-folder-note] .codicon-warning'))
  assert.equal(box.querySelector('[data-onsite-chooser-open]').disabled, true)
  assert.deepEqual(listed(box), ['site', 'work'], 'the rest of the tree stays')

  await click(folderRow(box, '/home/dev/work'))

  assert.equal(box.querySelector('[data-onsite-chooser] [role="alert"]'), null)
  assert.equal(box.querySelector('[data-onsite-chooser-open]').disabled, false)
})

test('a folder still being read cannot be opened yet', { skip: SKIP }, async () => {
  let answer = () => {}

  const { box, click, settle } = await openChooser(body => {
    if (body.path === '/home/dev/site') {
      return new Promise(resolve => {
        answer = () => resolve(SITE_FOLDER)
      })
    }

    return PLACES[body.path]
  })

  await click(folderRow(box, '/home/dev/site'))

  assert.deepEqual(notes(box), ['Loading…'])
  assert.equal(box.querySelector('[data-onsite-chooser-open]').disabled, true)

  await settle(answer)

  assert.deepEqual(notes(box), ['No folders in here.'])
  assert.equal(box.querySelector('[data-onsite-chooser-open]').disabled, false)
})

test('an older host that cannot list folders says to update it', { skip: SKIP }, async () => {
  const made = await openPaneMachines()

  await made.click(made.box.querySelector('[data-onsite-open-project="laptop"]'))

  const alert = made.box.querySelector('[data-onsite-chooser] [role="alert"]')

  assert.match(alert.textContent, /hermes plugins update onsite/)
  assert.equal(made.box.querySelector('[data-onsite-chooser-open]').disabled, true)
  assert.deepEqual(notes(made.box), [])
})

test('a folder list cut short says so', { skip: SKIP }, async () => {
  const { box } = await openChooser(() => ({ ...HOME_FOLDERS, more: true }))

  assert.match(box.textContent, /holds more than are listed/)
})

function sessionCalls(calls) {
  return calls.rpc.filter(([method]) => method.startsWith('session.'))
}

function projectCalls(calls) {
  return calls.rpc.filter(([method]) => method.startsWith('projects.'))
}

test('New session opens the machine where a login lands, on its mount', { skip: SKIP }, async () => {
  const { box, calls, click, made } = await openPaneMachines()

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const asked = made.requests.filter(([route]) => route === '/open')

  assert.deepEqual(asked.map(([, options]) => options.body), [{ target: 'laptop' }])
  assert.deepEqual(sessionCalls(calls), [
    [
      'session.create',
      { cwd: `${MOUNT}/home/dev`, cwd_explicit: true, source: 'desktop' }
    ],
    ['session.list', { title: 'dev on laptop' }],
    ['session.title', { session_id: 'runtime-new', title: 'dev on laptop' }]
  ])
  assert.deepEqual(calls.opened, [['stored-new', { expectHistory: false }]])
})

// The app labels its own sessions this way. Without the label Hermes
// files the session as a terminal one and the host sends no run card.
test('a session the pane starts carries the app\'s own label', { skip: SKIP }, async () => {
  const { box, calls, click } = await openPaneMachines()

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const created = sessionCalls(calls).filter(([method]) => method === 'session.create')

  assert.equal(created.length, 1)
  assert.equal(created[0][1].source, 'desktop')
})

test('New session files the machine under the app\'s own Projects', { skip: SKIP }, async () => {
  const { box, calls, click } = await openPaneMachines()

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  assert.deepEqual(projectCalls(calls), [
    [
      'projects.create',
      { name: 'laptop', folders: [`${MOUNT}/home/dev`], primary_path: `${MOUNT}/home/dev` }
    ]
  ])
})

test('a project Hermes refuses does not stop the session', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()
  const answer = host.request

  host.request = async (method, params) => {
    const made = await answer(method, params)

    if (method.startsWith('projects.')) {
      throw new Error("folder already belongs to project 'mine'")
    }

    return made
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  assert.equal(calls.opened.length, 1)
  assert.equal(box.querySelector('[role="alert"]'), null)
})

// The steps the plugin wrote at one console level, with the time each
// took replaced, because that differs from run to run.
function stepsAt(logs, level) {
  return logs
    .filter(([at]) => at === level)
    .map(([, step]) => step.replace(/\d+ ms/, 'N ms'))
}

test('New session writes each step to the console, in order', { skip: SKIP }, async () => {
  const { box, click, logs } = await openPaneMachines()
  const before = logs.length

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const steps = stepsAt(logs.slice(before), 'info')
  const flow = steps.filter(step => !step.includes('after opening'))

  assert.deepEqual(flow, [
    'New session: clicked',
    'the app shows, before the click',
    'host /open: asking',
    'host /open: answered in N ms',
    'hermes projects.create: asking',
    'hermes projects.create: answered in N ms',
    'hermes session.create: asking',
    'hermes session.create: answered in N ms',
    'hermes session.title: asking',
    'hermes session.title: answered in N ms',
    'app openSession: asking',
    'app openSession: answered in N ms',
    'New session: finished'
  ])
})

test('after a session opens, the console says what the app shows', { skip: SKIP }, async () => {
  const { box, click, logs, settle } = await openPaneMachines()

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))
  await settle()

  const shown = logs.find(([, step]) => step === 'the app shows, 0 ms after opening')

  assert.ok(shown, 'a line right after the session opened')
  assert.deepEqual(shown[2], {
    cwd: '/Users/dev/Development/app',
    session_ids: ['stored-1', 'runtime-1'],
    profile: '',
    focused_profile: ''
  })
})

test('a refusal from Hermes is written to the console as a warning', { skip: SKIP }, async () => {
  const { box, click, host, logs } = await openPaneMachines()
  const answer = host.request

  host.request = async (method, params) => {
    if (method.startsWith('projects.')) {
      throw new Error('projects are turned off')
    }

    return answer(method, params)
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const warnings = logs.filter(([at]) => at === 'warn')

  assert.equal(warnings.length, 1)
  assert.match(warnings[0][1], /^hermes projects\.create: failed after \d+ ms$/)
  assert.equal(warnings[0][2], 'projects are turned off')
})

test('a folder that already has a project is not written as a fault', { skip: SKIP }, async () => {
  const { box, calls, click, host, logs } = await openPaneMachines()
  const answer = host.request

  host.request = async (method, params) => {
    if (method.startsWith('projects.')) {
      throw new Error("folder already belongs to project 'mine'")
    }

    return answer(method, params)
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const said = 'hermes projects.create: the folder already has a project'

  assert.equal(logs.filter(([at]) => at === 'warn').length, 0)
  assert.ok(stepsAt(logs, 'info').includes(said))
  assert.equal(calls.opened.length, 1)
})

test('a second click while a session is starting does not start another', { skip: SKIP }, async () => {
  const { React, box, calls, logs, settle } = await openPaneMachines()
  const button = box.querySelector('[data-onsite-new-session="laptop"]')

  // Both clicks land before React draws the button greyed out.
  await React.act(async () => {
    button.dispatchEvent(new window.MouseEvent('click', { bubbles: true }))
    button.dispatchEvent(new window.MouseEvent('click', { bubbles: true }))
  })
  await settle()

  const created = sessionCalls(calls).filter(([method]) => method === 'session.create')

  assert.equal(created.length, 1)
  assert.ok(stepsAt(logs, 'info').includes('New session: already starting, click ignored'))
})

test('the poll writes at the level the inspector hides', { skip: SKIP }, async () => {
  const { logs } = await setup()
  const loud = stepsAt(logs, 'info').filter(step => step.startsWith('host /'))
  const quiet = stepsAt(logs, 'debug')

  assert.deepEqual(loud, [])
  assert.ok(quiet.includes('host /status: asking'))
  assert.ok(quiet.includes('host /proposals: answered in N ms'))
})

test('the console says when a session moves, not on every poll', { skip: SKIP }, async () => {
  const { backend, logs, made, settle } = await setup()
  const changes = () => logs.filter(([, step]) => step === 'status changed')

  assert.equal(changes().length, 1)

  await settle(made.intervals[0])
  await settle(made.intervals[0])

  assert.equal(changes().length, 1)

  backend.status = DOWN
  await settle(made.intervals[0])

  assert.equal(changes().length, 2)
  assert.equal(changes()[1][2].connected, false)
})

test('loading the plugin says which calls this app has', { skip: SKIP }, async () => {
  const { logs } = await setup()
  const loaded = logs.find(([, step]) => step === 'loaded')

  assert.deepEqual(loaded[2], {
    can_ask_hermes: true,
    can_open_sessions: true,
    has_settings_pages: true,
    has_events: true
  })
})

test('a second session on a machine gets a title that is free', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()
  const taken = new Set(['dev on laptop', 'dev on laptop 2'])
  const answer = host.request

  host.request = async (method, params) => {
    const made = await answer(method, params)

    if (method === 'session.title' && taken.has(params.title)) {
      throw new Error(`Title '${params.title}' is already in use by session 1`)
    }

    return made
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const titles = calls.rpc.filter(([method]) => method === 'session.title')

  assert.equal(titles[titles.length - 1][1].title, 'dev on laptop 3')
  assert.deepEqual(calls.opened, [['stored-new', { expectHistory: false }]])
  assert.equal(box.querySelector('[role="alert"]'), null)
})

test('the number for a new session is looked up, not tried in turn', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()
  const taken = new Set(['dev on laptop'])
  const answer = host.request

  for (let number = 2; number <= 20; number += 1) {
    taken.add(`dev on laptop ${number}`)
  }

  host.request = async (method, params) => {
    const made = await answer(method, params)

    if (method === 'session.list') {
      return { sessions: taken.has(params.title) ? [{ id: 'old' }] : [] }
    }

    return made
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const titles = calls.rpc.filter(([method]) => method === 'session.title')
  const lookups = calls.rpc.filter(([method]) => method === 'session.list')

  assert.deepEqual(titles.map(([, params]) => params.title), ['dev on laptop 21'])
  assert.ok(lookups.length <= 10, `${lookups.length} lookups`)
  assert.equal(box.querySelector('[role="alert"]'), null)
})

test('titles the lookup cannot see are still got past', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()
  const archived = new Set(['dev on laptop'])
  const answer = host.request

  for (let number = 2; number <= 12; number += 1) {
    archived.add(`dev on laptop ${number}`)
  }

  // Hermes' lookup leaves an archived session out, and its title is
  // refused all the same.
  host.request = async (method, params) => {
    const made = await answer(method, params)

    if (method === 'session.list') {
      return { sessions: [] }
    }

    if (method === 'session.title' && archived.has(params.title)) {
      throw new Error(`Title '${params.title}' is already in use by session 1`)
    }

    return made
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const titles = calls.rpc.filter(([method]) => method === 'session.title')

  assert.equal(titles[titles.length - 1][1].title, 'dev on laptop 13')
  assert.equal(calls.opened.length, 1)
  assert.equal(box.querySelector('[role="alert"]'), null)
})

test('an id with 404 in it is not read as a missing plugin', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())

  backend.fail = 'session 20261127_044021_3d3f87 is busy'
  await settle(made.intervals[0])

  const chip = box.querySelector('[data-onsite-chip]')

  assert.match(chip.textContent, /no answer/)
})

test('the pane says so when the server did not answer', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.pane.render())

  backend.fail = 'timed out after 8000 ms'
  await settle(made.intervals[0])

  assert.match(box.textContent, /did not answer onsite: timed out/)
})

test('a Hermes that cannot look titles up is tried from the first', { skip: SKIP }, async () => {
  const { box, calls, click, host, logs } = await openPaneMachines()
  const answer = host.request

  host.request = async (method, params) => {
    const made = await answer(method, params)

    if (method === 'session.list') {
      throw new Error('unknown method')
    }

    return made
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const titles = calls.rpc.filter(([method]) => method === 'session.title')

  assert.deepEqual(titles.map(([, params]) => params.title), ['dev on laptop'])
  assert.equal(calls.opened.length, 1)
  assert.ok(stepsAt(logs, 'warn').includes('could not look for a free title'))
})

test('a title refused for another reason is said, not retried', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()
  const answer = host.request

  host.request = async (method, params) => {
    const made = await answer(method, params)

    if (method === 'session.title') {
      throw new Error('title required')
    }

    return made
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  const titles = calls.rpc.filter(([method]) => method === 'session.title')

  assert.equal(titles.length, 1)
  assert.equal(calls.opened.length, 0)
  assert.match(box.querySelector('[role="alert"]').textContent, /title required/)
})

test('a session is started in the profile the app is on', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()

  host.state.profile = atom('buster')

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  assert.equal(calls.rpc[0][1].profile, 'buster')
})

// The app keeps its "show every profile" switch where a page keeps
// small settings. The test page has none unless one is put there.
function withAllProfilesSwitch(value) {
  globalThis.localStorage = { getItem: () => value }

  return () => {
    delete globalThis.localStorage
  }
}

test('on a named profile the app is told whose session it opens', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()

  host.state.profile = atom('buster')

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  // Without the profile, and with the list on that profile alone, the
  // real app empties its file tree and never fills it again.
  assert.deepEqual(calls.opened, [
    ['stored-new', { expectHistory: false, profile: 'buster', keepAllProfilesScope: true }]
  ])
})

test('on the default profile the list of profiles is left as it was', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()
  const button = box.querySelector('[data-onsite-new-session="laptop"]')

  host.state.profile = atom('default')

  await click(button)

  const putBack = withAllProfilesSwitch('true')

  await click(button)
  putBack()

  assert.deepEqual(calls.opened.map(([, how]) => how), [
    { expectHistory: false, profile: 'default', keepAllProfilesScope: false },
    { expectHistory: false, profile: 'default', keepAllProfilesScope: true }
  ])
})

test('a page that will not let its settings be read still opens the session', { skip: SKIP }, async () => {
  const { box, calls, click, host } = await openPaneMachines()

  host.state.profile = atom('default')
  globalThis.localStorage = {
    getItem: () => {
      throw new Error('denied')
    }
  }

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))
  delete globalThis.localStorage

  assert.equal(calls.opened.length, 1)
  assert.equal(calls.opened[0][1].keepAllProfilesScope, false)
})

test('an app that cannot start sessions is given the folder to open', { skip: SKIP }, async () => {
  const { box, calls, click, host, made } = await openPaneMachines()

  delete host.request

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  assert.deepEqual(made.copied, [`${MOUNT}/home/dev`])
  assert.equal(calls.opened.length, 0)
  assert.match(JSON.stringify(calls.notify), /Open this folder to work there/)
})

test('a machine that cannot be opened says why', { skip: SKIP }, async () => {
  const { backend, box, calls, click } = await openPaneMachines()

  backend.routes['/open'] = () => ({ ok: false, error: 'Connection refused' })

  await click(box.querySelector('[data-onsite-new-session="laptop"]'))

  assert.equal(box.querySelector('[role="alert"]').textContent, 'Connection refused')
  assert.deepEqual(calls.rpc, [])
})

test('a disk that could not be mounted is said beside its machine', { skip: SKIP }, async () => {
  const made = await setup()
  const rows = TWO_MACHINES.rows.map(row => ({ ...row }))

  rows[0].mount_error =
    'laptop cannot be mounted: this server has no `sshfs`. ' +
    'Install it, then try again: sudo apt install sshfs'
  made.backend.status = { ...TWO_MACHINES, rows }

  await made.settle(made.made.intervals[0])

  const box = await made.mount(made.made.contributions.pane.render())
  const row = box.querySelector('[data-onsite-machine-row="laptop"]')

  assert.match(row.querySelector('[role="alert"]').textContent, /sudo apt install sshfs/)
  assert.equal(
    box.querySelector('[data-onsite-machine-row="mac"] [role="alert"]'),
    null
  )
})

/* ------------------------------------------------------------------ */
/* 5. SETTINGS PAGE                                                    */
/* ------------------------------------------------------------------ */

const SAVED = {
  ok: true,
  default: 'mac',
  problem: '',
  in_use: true,
  backend: 'onsite',
  keys: {},
  targets: {
    laptop: {
      kind: 'ssh',
      host: 'laptop.example',
      user: 'dev',
      prefixes: ['/home/dev/'],
      path_map: { '/Users/dev/Development': '/home/dev/Development' }
    },
    mac: { kind: 'local' }
  }
}

const NOTHING_YET = { ...SAVED, default: null, targets: {}, in_use: false, backend: '' }

const KEY_PATH = '/opt/data/plugin-data/onsite/keys/laptop'
const KEY_CARD = { public: 'ssh-ed25519 AAAAexample onsite-laptop' }
const KEY_GUIDE = /^https:\/\/saxby-tools\.github\.io\/hermes-onsite\/docs\/guide\/#give-the-server-a-key$/

const TWO_PROFILES = {
  profiles: [
    { name: 'default', is_default: true },
    { name: 'buster', display_name: 'Buster' }
  ]
}

async function openSettings(saved = SAVED, prepare = () => {}) {
  const made = await setup()

  made.backend.routes['/targets'] = () => saved
  made.backend.routes['/targets/save'] = () => saved
  made.backend.routes['/targets/remove'] = () => saved
  made.backend.routes['/targets/test'] = () => ({
    ok: true,
    connected: true,
    detail: '',
    latency_ms: 41
  })

  prepare(made)

  const page = made.made.pages[0]
  const box = await made.mount(page.render())

  await made.settle()

  return { ...made, box, page }
}

function sentTo(made, route) {
  return made.requests.filter(([asked]) => asked === route)
}

function field(box, name) {
  return box.querySelector(`[data-onsite-field="${name}"]`)
}

test('it adds one entry to Settings, named for the plugin', { skip: SKIP }, async () => {
  const { page } = await openSettings()

  assert.equal(page.id, 'onsite')
  assert.equal(page.title, 'Onsite')
})

test('the plugin has one settings page, with no pages under it', { skip: SKIP }, async () => {
  const { box, made, page } = await openSettings()

  assert.equal(made.pages.length, 1)
  assert.equal(page.children, undefined)
  assert.notEqual(box.querySelector('[data-onsite-add]'), null)
})

test('the page lists the machines in the settings', { skip: SKIP }, async () => {
  const { box } = await openSettings()
  const rows = [...box.querySelectorAll('[data-onsite-machine]')]

  assert.deepEqual(rows.map(row => row.getAttribute('data-onsite-machine')), ['laptop', 'mac'])
  assert.match(rows[0].textContent, /dev@laptop\.example/)
  assert.match(rows[1].textContent, /Hermes server/)
})

test('the page says what the default machine is for', { skip: SKIP }, async () => {
  const { box } = await openSettings()

  assert.notEqual(box.querySelector('[data-onsite-default="mac"]'), null)
  assert.equal(box.querySelector('[data-onsite-default="laptop"]'), null)
  assert.match(
    box.querySelector('[data-onsite-default-meaning]').textContent,
    /runs every session whose folder belongs to no machine/
  )
})

test('the default machine cannot be removed from the page', { skip: SKIP }, async () => {
  const { box } = await openSettings()

  assert.equal(box.querySelector('[data-onsite-remove="mac"]').disabled, true)
  assert.equal(box.querySelector('[data-onsite-remove="laptop"]').disabled, false)
})

test('saving keeps the settings the form does not show', { skip: SKIP }, async () => {
  const { box, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="laptop"]'))

  assert.equal(field(box, 'host').value, 'laptop.example')
  assert.equal(field(box, 'name').disabled, true)

  await click(box.querySelector('[data-onsite-save]'))

  const [, options] = made.requests.find(([route]) => route === '/targets/save')

  assert.equal(options.body.name, 'laptop')
  assert.equal(options.body.default, false)
  assert.deepEqual(options.body.target, {
    kind: 'ssh',
    host: 'laptop.example',
    user: 'dev',
    port: '',
    key: '',
    mount: '',
    screen: '',
    prefixes: ['/home/dev/'],
    path_map: { '/Users/dev/Development': '/home/dev/Development' }
  })
})

test('the fields a machine cannot do without are marked', { skip: SKIP }, async () => {
  const { box, click } = await openSettings()

  await click(box.querySelector('[data-onsite-add]'))

  for (const name of ['name', 'host', 'user']) {
    assert.equal(field(box, name).getAttribute('aria-required'), 'true')
    assert.match(field(box, name).closest('label').textContent, /\*/)
  }

  assert.equal(field(box, 'port').getAttribute('aria-required'), null)
  assert.match(box.querySelector('[data-onsite-form]').textContent, /marked \* is needed/)
})

test('a new machine starts with a real name, not a grey example', { skip: SKIP }, async () => {
  const { box, click } = await openSettings(NOTHING_YET)

  await click(box.querySelector('[data-onsite-add]'))

  assert.equal(field(box, 'name').value, 'laptop')
})

test('a second machine is not given a name that is taken', { skip: SKIP }, async () => {
  const { box, click } = await openSettings()

  await click(box.querySelector('[data-onsite-add]'))

  assert.equal(field(box, 'name').value, '')
})

test('a form with gaps is not sent, and each gap says what it wants', { skip: SKIP }, async () => {
  const { box, choose, click, made } = await openSettings(NOTHING_YET)

  await click(box.querySelector('[data-onsite-add]'))
  await choose(field(box, 'name'), '')
  await click(box.querySelector('[data-onsite-save]'))

  assert.deepEqual(sentTo(made, '/targets/save'), [])

  for (const name of ['name', 'host', 'user']) {
    assert.equal(field(box, name).getAttribute('aria-invalid'), 'true')
    assert.notEqual(box.querySelector(`[data-onsite-error="${name}"]`), null)
  }

  assert.match(
    box.querySelector('[data-onsite-error="name"]').textContent,
    /Give the machine a name/
  )
  assert.match(box.querySelector('[data-onsite-note="error"]').textContent, /Not saved yet/)
  assert.equal(document.activeElement, field(box, 'name'))
})

test('typing in a field takes its own error away, and no other', { skip: SKIP }, async () => {
  const { box, choose, click } = await openSettings()

  await click(box.querySelector('[data-onsite-add]'))
  await click(box.querySelector('[data-onsite-save]'))
  await choose(field(box, 'host'), 'laptop.example')

  assert.equal(box.querySelector('[data-onsite-error="host"]'), null)
  assert.notEqual(box.querySelector('[data-onsite-error="user"]'), null)
})

test('a name the host would refuse is said in plain words first', { skip: SKIP }, async () => {
  const { box, choose, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-add]'))

  for (const [name, words] of [
    ['My Laptop', /small letters, digits and hyphens/],
    ['auto', /keeps for itself/],
    ['mac', /already a machine named "mac"/]
  ]) {
    await choose(field(box, 'name'), name)
    await click(box.querySelector('[data-onsite-save]'))

    assert.match(box.querySelector('[data-onsite-error="name"]').textContent, words)
  }

  assert.deepEqual(sentTo(made, '/targets/save'), [])
})

test('a port that is not a port is caught before the host is asked', { skip: SKIP }, async () => {
  const { box, choose, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="laptop"]'))
  await choose(field(box, 'port'), '70000')
  await click(box.querySelector('[data-onsite-test]'))

  assert.match(box.querySelector('[data-onsite-error="port"]').textContent, /from 1 to 65535/)
  assert.deepEqual(sentTo(made, '/targets/test'), [])
})

test('a machine can be given a folder for its files', { skip: SKIP }, async () => {
  const { box, choose, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="laptop"]'))

  assert.equal(field(box, 'mount').value, '')

  await choose(field(box, 'mount'), '/mnt/onsite/laptop')
  await click(box.querySelector('[data-onsite-save]'))

  const [, options] = made.requests.find(([route]) => route === '/targets/save')

  assert.equal(options.body.target.mount, '/mnt/onsite/laptop')
})

test('the machine Hermes runs on has no folder for its files', { skip: SKIP }, async () => {
  const { box, click } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="mac"]'))

  assert.equal(field(box, 'mount'), null)
})

test('a machine can be set to use its own screen sharing', { skip: SKIP }, async () => {
  const { box, choose, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="laptop"]'))

  assert.equal(field(box, 'screen').value, 'auto')

  await choose(field(box, 'screen'), 'sharing')
  await click(box.querySelector('[data-onsite-save]'))

  const [, options] = made.requests.find(([route]) => route === '/targets/save')

  assert.equal(options.body.target.screen, 'sharing')
})

test('the machine Hermes runs on has no screen setting', { skip: SKIP }, async () => {
  const { box, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="mac"]'))

  assert.equal(field(box, 'screen'), null)

  await click(box.querySelector('[data-onsite-save]'))

  const [, options] = made.requests.find(([route]) => route === '/targets/save')

  assert.equal('screen' in options.body.target, false)
})

test('a machine can be tested before it is saved', { skip: SKIP }, async () => {
  const { box, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="laptop"]'))
  await click(box.querySelector('[data-onsite-test]'))

  assert.equal(box.querySelector('[data-onsite-note="good"]').textContent, 'Connected in 41 ms.')
  assert.deepEqual(sentTo(made, '/targets/save'), [])
})

test('a refused save keeps the form open and says why, as an alert', { skip: SKIP }, async () => {
  const { backend, box, click } = await openSettings()

  backend.routes['/targets/save'] = () => ({
    ok: false,
    error: '`laptop.start` must be a folder on the target'
  })

  await click(box.querySelector('[data-onsite-edit="laptop"]'))
  await click(box.querySelector('[data-onsite-save]'))

  const note = box.querySelector('[data-onsite-form] [role="alert"]')

  assert.notEqual(box.querySelector('[data-onsite-form]'), null)
  assert.match(note.textContent, /must be a folder/)
})

test('a save says all that the host did with it', { skip: SKIP }, async () => {
  const { backend, box, choose, click } = await openSettings(NOTHING_YET)

  backend.routes['/targets/save'] = () => ({
    ...SAVED,
    saved: 'laptop',
    added: 'server',
    turned_on: true
  })

  await click(box.querySelector('[data-onsite-add]'))
  await choose(field(box, 'host'), 'laptop.example')
  await choose(field(box, 'user'), 'dev')
  await click(box.querySelector('[data-onsite-save]'))

  const note = box.querySelector('[data-onsite-note="good"]').textContent

  assert.equal(box.querySelector('[data-onsite-form]'), null)
  assert.match(note, /Saved "laptop"/)
  assert.match(note, /"server", the machine Hermes runs on, was added as the default/)
  assert.match(note, /Onsite is now on for this profile/)
})

test('a first machine is not made the default unasked', { skip: SKIP }, async () => {
  const { box, click, made } = await openSettings(NOTHING_YET)

  await click(box.querySelector('[data-onsite-add]'))

  assert.equal(field(box, 'isDefault').checked, false)
  assert.match(
    box.querySelector('[data-onsite-default-hint]').textContent,
    /the Hermes server is added as the default/
  )
  assert.deepEqual(sentTo(made, '/targets/save'), [])
})

test('the default machine cannot be unticked, and the form says why', { skip: SKIP }, async () => {
  const { box, click } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="mac"]'))

  assert.equal(field(box, 'isDefault').checked, true)
  assert.equal(field(box, 'isDefault').disabled, true)
  assert.match(
    box.querySelector('[data-onsite-default-hint]').textContent,
    /make another machine the default/
  )
})

test('the server makes a key, and the form shows its public half', { skip: SKIP }, async () => {
  const opened = []
  const { backend, box, click, made } = await openSettings(SAVED, made => {
    made.ctx.os.openExternal = async url => opened.push(url)
  })

  backend.routes['/keys/make'] = () => ({ ok: true, key: KEY_PATH, ...KEY_CARD })

  await click(box.querySelector('[data-onsite-edit="laptop"]'))
  await click(box.querySelector('[data-onsite-make-key]'))

  const [[, options]] = sentTo(made, '/keys/make')
  const card = box.querySelector('[data-onsite-key-card]')

  assert.deepEqual(options.body, { name: 'laptop' })
  assert.equal(field(box, 'key').value, KEY_PATH)
  assert.equal(card.querySelector('code').textContent, KEY_CARD.public)
  assert.match(card.textContent, /private half stays on the server/)
  assert.match(card.textContent, /On laptop, logged in as dev, add it to the keys/)
  assert.equal(box.querySelector('[data-onsite-make-key]'), null)

  // A copy is a whole line, so pasted into a file it stays one.
  await click(card.querySelector('[data-action="copy"]'))

  assert.deepEqual(made.copied, [`${KEY_CARD.public}\n`])

  // The steps are in the guide, not in the plugin.
  await click(card.querySelector('[data-onsite-key-guide]'))

  assert.equal(opened.length, 1)
  assert.match(opened[0], KEY_GUIDE)
})

test('the plugin carries no line that adds a key to an account', () => {
  const source = fs.readFileSync(PLUGIN_PATH, 'utf8')

  assert.doesNotMatch(source, /authorized_keys/)
  assert.doesNotMatch(source, /~\/\.ssh/)
})

test('a key is not asked for until the machine has a sound name', { skip: SKIP }, async () => {
  const { box, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-add]'))
  await click(box.querySelector('[data-onsite-make-key]'))

  assert.deepEqual(sentTo(made, '/keys/make'), [])
  assert.notEqual(box.querySelector('[data-onsite-error="name"]'), null)
})

test('a server too old to make a key says to update it', { skip: SKIP }, async () => {
  const { backend, box, click } = await openSettings()

  backend.routes['/keys/make'] = () => {
    throw new Error('HTTP 404')
  }

  await click(box.querySelector('[data-onsite-edit="laptop"]'))
  await click(box.querySelector('[data-onsite-make-key]'))

  const note = box.querySelector('[data-onsite-note="error"]').textContent

  assert.match(note, /older than this part/)
  assert.match(note, /hermes plugins update onsite/)
  assert.doesNotMatch(note, /no onsite plugin enabled/)
})

test('a machine with a made key shows its line again when edited', { skip: SKIP }, async () => {
  const saved = {
    ...SAVED,
    keys: { laptop: KEY_CARD },
    targets: { ...SAVED.targets, laptop: { ...SAVED.targets.laptop, key: KEY_PATH } }
  }
  const { box, choose, click } = await openSettings(saved)

  await click(box.querySelector('[data-onsite-edit="laptop"]'))

  assert.notEqual(box.querySelector('[data-onsite-key-card]'), null)

  // Another key typed over it is not the server's key any more.
  await choose(field(box, 'key'), '/home/hermes/.ssh/other')

  assert.equal(box.querySelector('[data-onsite-key-card]'), null)
})

test('a made key the machine refuses says to run the line first', { skip: SKIP }, async () => {
  const saved = {
    ...SAVED,
    keys: { laptop: KEY_CARD },
    targets: { ...SAVED.targets, laptop: { ...SAVED.targets.laptop, key: KEY_PATH } }
  }
  const { backend, box, click } = await openSettings(saved)

  backend.routes['/targets/test'] = () => ({
    ok: true,
    connected: false,
    detail: 'dev@laptop.example: Permission denied (publickey).'
  })

  await click(box.querySelector('[data-onsite-edit="laptop"]'))
  await click(box.querySelector('[data-onsite-test]'))

  const note = box.querySelector('[data-onsite-note="error"]').textContent

  assert.match(note, /Permission denied/)
  assert.match(note, /has not let the key in yet/)
})

test('removing a machine asks the host to take it out', { skip: SKIP }, async () => {
  const { box, click, made } = await openSettings()

  await click(box.querySelector('[data-onsite-remove="laptop"]'))

  const [, options] = made.requests.find(([route]) => route === '/targets/remove')

  assert.deepEqual(options.body, { name: 'laptop' })
})

test('removing a machine says its key went with it', { skip: SKIP }, async () => {
  const { backend, box, click } = await openSettings()

  backend.routes['/targets/remove'] = () => ({
    ...SAVED,
    removed: 'laptop',
    key_removed: true
  })

  await click(box.querySelector('[data-onsite-remove="laptop"]'))

  const note = box.querySelector('[data-onsite-note]').textContent

  assert.match(note, /Removed "laptop"/)
  assert.match(note, /key that ends in onsite-laptop/)
})

test('the Hermes server has no address fields', { skip: SKIP }, async () => {
  const { box, click } = await openSettings()

  await click(box.querySelector('[data-onsite-edit="mac"]'))

  assert.equal(field(box, 'host'), null)
  assert.equal(box.querySelector('[data-onsite-test]'), null)
  assert.equal(box.querySelector('[data-onsite-make-key]'), null)
})

test('with no machine yet the page says so and shows no fault', { skip: SKIP }, async () => {
  const { box } = await openSettings(NOTHING_YET)

  assert.match(box.querySelector('[data-onsite-empty]').textContent, /No machines yet/)
  assert.equal(box.querySelector('[data-onsite-note]'), null)
  assert.equal(box.querySelector('[data-onsite-power]'), null)
})

test('the page turns onsite off and on for the profile', { skip: SKIP }, async () => {
  const { backend, box, click, made } = await openSettings()

  backend.routes['/use'] = body => ({
    ok: true,
    in_use: body.on,
    backend: body.on ? 'onsite' : 'local'
  })

  assert.equal(box.querySelector('[data-onsite-power]').getAttribute('data-onsite-power'), 'on')

  await click(box.querySelector('[data-onsite-switch="off"]'))

  assert.equal(box.querySelector('[data-onsite-power]').getAttribute('data-onsite-power'), 'off')
  assert.match(box.querySelector('[data-onsite-power]').textContent, /Every command runs on the Hermes server/)

  await click(box.querySelector('[data-onsite-switch="on"]'))

  assert.deepEqual(sentTo(made, '/use').map(([, options]) => options.body), [
    { on: false },
    { on: true }
  ])
  assert.equal(box.querySelector('[data-onsite-power]').getAttribute('data-onsite-power'), 'on')
})

test('the switch names the backend that onsite would take the place of', { skip: SKIP }, async () => {
  const { box } = await openSettings({ ...SAVED, in_use: false, backend: 'docker' })

  assert.match(
    box.querySelector('[data-onsite-power]').textContent,
    /uses the "docker" terminal backend/
  )
})

test('a host that does not say whether onsite is on gets no switch', { skip: SKIP }, async () => {
  const older = { ...SAVED }

  delete older.in_use

  const { box } = await openSettings(older)

  assert.equal(box.querySelector('[data-onsite-power]'), null)
})

test('with one profile the page has no profile row', { skip: SKIP }, async () => {
  const { box } = await openSettings(SAVED, made => {
    made.host.profiles = { list: async () => ({ profiles: [TWO_PROFILES.profiles[0]] }) }
  })

  assert.equal(box.querySelector('[data-onsite-profiles]'), null)
  assert.equal(box.querySelector('[data-onsite-profile-note]'), null)
})

test('a profile picked on the page is the one its requests go to', { skip: SKIP }, async () => {
  const bridged = []
  const { box, click, made } = await openSettings(SAVED, made => {
    made.host.profiles = { list: async () => TWO_PROFILES }
    made.host.state.profile = atom('default')
    window.hermesDesktop = {
      api: async request => {
        bridged.push(request)

        return { ...SAVED, targets: {}, default: null }
      }
    }
  })

  const chips = [...box.querySelectorAll('[data-onsite-profile]')]

  assert.deepEqual(chips.map(chip => chip.textContent), ['default', 'Buster'])
  assert.equal(chips[0].getAttribute('aria-pressed'), 'true')

  await click(chips[1])

  assert.equal(bridged.length, 1)
  assert.equal(bridged[0].path, '/api/plugins/onsite/targets')
  assert.equal(bridged[0].profile, 'buster')
  assert.equal(bridged[0].method, 'POST')
  assert.equal(box.querySelector('[data-onsite-profile="buster"]').getAttribute('aria-pressed'), 'true')
  assert.match(box.querySelector('[data-onsite-empty]').textContent, /No machines yet/)

  // Back on the app's own profile the SDK's door is used again.
  const before = sentTo(made, '/targets').length

  await click(box.querySelector('[data-onsite-profile="default"]'))

  assert.equal(bridged.length, 1)
  assert.equal(sentTo(made, '/targets').length, before + 1)
})

test('a picked profile with no plugin says which profile lacks it', { skip: SKIP }, async () => {
  const { box, click } = await openSettings(SAVED, made => {
    made.host.profiles = { list: async () => TWO_PROFILES }
    made.host.state.profile = atom('default')
    window.hermesDesktop = {
      api: async () => {
        throw new Error('HTTP 404')
      }
    }
  })

  await click(box.querySelector('[data-onsite-profile="buster"]'))

  assert.match(
    box.querySelector('[data-onsite-note="error"]').textContent,
    /The "buster" profile has no onsite plugin enabled/
  )
  assert.match(
    box.querySelector('[data-onsite-note="error"]').textContent,
    /under Capabilities, Plugins,/
  )
})

test('on Hermes Desktop 1.0 the plugin list is named as that app names it', { skip: SKIP }, async () => {
  const { box, click } = await openSettings(SAVED, made => {
    made.host.profiles = { list: async () => TWO_PROFILES }
    made.host.state.profile = atom('default')
    made.host.state.gatewayProfile = atom('default')
    window.hermesDesktop = {
      api: async () => {
        throw new Error('HTTP 404')
      }
    }
  })

  await click(box.querySelector('[data-onsite-profile="buster"]'))

  assert.match(
    box.querySelector('[data-onsite-note="error"]').textContent,
    /under Hermes Market, Plugins,/
  )
})

test('an app with no door to other profiles says whose settings these are', { skip: SKIP }, async () => {
  const { box } = await openSettings(SAVED, made => {
    made.host.profiles = { list: async () => TWO_PROFILES }
    made.host.state.profile = atom('buster')
  })

  assert.equal(box.querySelector('[data-onsite-profiles]'), null)
  assert.match(
    box.querySelector('[data-onsite-profile-note]').textContent,
    /apply to the "buster" profile/
  )
})

/* The pane, when onsite is off or has no machine. -------------------- */

const OFF = {
  ok: false,
  state: 'off',
  can_turn_on: true,
  backend: 'local',
  error: 'onsite is set up but turned off for this profile.'
}

test('a profile with onsite off gets a button, not only a command', { skip: SKIP }, async () => {
  const { backend, calls, made, mount, settle, click } = await setup()

  backend.status = OFF
  backend.routes['/use'] = () => {
    backend.status = UP

    return { ok: true, in_use: true, backend: 'onsite' }
  }

  const box = await mount(made.contributions.pane.render())

  await settle(made.intervals[0])

  assert.match(box.textContent, /Onsite is off for this profile/)
  assert.equal(box.querySelector('[data-onsite-move-hint]'), null)

  await click(box.querySelector('[data-onsite-pane-action="turn-on"]'))
  await settle()

  const [[, options]] = sentTo(made, '/use')

  assert.deepEqual(options.body, { on: true })
  assert.equal(calls.notify.at(-1).kind, 'success')
  assert.equal(box.querySelector('[data-onsite-problem]'), null)
  assert.notEqual(box.querySelector('[data-onsite-move-hint]'), null)
})

test('the chip says off, not "not set up", when onsite is only off', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()
  const box = await mount(made.contributions.chip.render())

  backend.status = OFF
  await settle(made.intervals[0])

  assert.match(box.querySelector('[data-onsite-chip]').textContent, /onsite: off/)
})

test('with no machine the pane opens the settings page', { skip: SKIP }, async () => {
  const { backend, host, made, mount, settle, click } = await setup()
  const went = []

  host.navigate = route => went.push(route)
  backend.status = { ok: false, state: 'empty', error: 'No machine is set up yet.' }

  const box = await mount(made.contributions.pane.render())

  await settle(made.intervals[0])

  assert.match(box.textContent, /No machine is set up yet/)
  assert.equal(box.querySelector('[data-onsite-pane-action="turn-on"]'), null)

  await click(box.querySelector('[data-onsite-pane-action="settings"]'))

  assert.deepEqual(went, ['/settings?tab=plugins&plugin=onsite'])
})

test('an older host that names no state keeps its own words and no button', { skip: SKIP }, async () => {
  const { backend, made, mount, settle } = await setup()

  backend.status = { ok: false, error: 'onsite is set up but not in use.' }

  const box = await mount(made.contributions.pane.render())

  await settle(made.intervals[0])

  assert.match(box.textContent, /set up but not in use/)
  assert.equal(box.querySelector('[data-onsite-pane-action]'), null)
})

test('the line about moving a session is as large as the rest of the pane', { skip: SKIP }, async () => {
  const { made, mount, settle } = await setup()
  const box = await mount(made.contributions.pane.render())

  await settle(made.intervals[0])

  const hint = box.querySelector('[data-onsite-move-hint]')

  assert.match(hint.textContent, /Move this session with \/onsite/)
  assert.doesNotMatch(hint.className, /text-\[0\.6875rem\]/)
})

test('an app with no settings pages still loads the plugin', { skip: SKIP }, async () => {
  const require = createRequire(path.join(REACT_DOM, 'package.json'))

  installDom(require)

  const { host } = createHost()
  const plugin = await loadPlugin(require, host)
  const { ctx, made } = createContext({ status: UP, proposals: [], fail: '', routes: {} })

  delete ctx.registerSettingsPage
  plugin.register(ctx)

  assert.notEqual(made.contributions.chip, undefined)
  assert.equal(made.pages.length, 0)
})

