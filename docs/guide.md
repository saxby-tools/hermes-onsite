# The onsite guide

Open a folder on your own computer and the Hermes that lives on your
server works in it. This guide shows each screen you will meet, in
the order you meet it. You do not need to know how any of it is set
up.

For people who use Hermes Desktop. About six minutes to read.

<!-- onsite:notice -->

**New here?** Hermes is an AI agent that lives on a server that is
always on. onsite lets it do its work, such as running commands and
editing files, on the computer where your project is. You stay in the
Hermes app the whole time.

<!-- /onsite:notice -->

<!-- onsite:shots /-->

## How it works

You talk to Hermes in the app. Hermes thinks on your server. When it
needs to run a command or change a file, onsite sends that one step to
the computer your folder is on and brings the result back.

| Who | What it does |
| --- | --- |
| You | Open a folder and ask for something. |
| Hermes, on your server | Plans the work. Asks you before a risky step. |
| onsite | Picks the computer from the folder you opened. |
| Your computer | Runs the command or edits the file, as you. |

A few words to know. The app calls each computer a **machine**, and
in a few places a **target**. It calls the server the **host**. A
**profile** is one Hermes set-up on the server, and a server can
hold several. A **session** is one chat. A **mount** is a folder on
the server that shows your computer's files. Nothing is copied
there. This guide says "computer" and "server", and uses the app's
words only where the app does.

## Before you start

onsite has to be installed and set up once, on the server. If you
did not do that yourself, ask the person who runs your Hermes server.
The steps are in the README, under [Install](../README.md#install)
and [Set up](../README.md#set-up).

One thing has to be true of your own computer: the server must be
able to log in to it over SSH. That is part of the same set-up.

You can tell it is ready by looking at the bottom right corner of
Hermes Desktop. A small chip there names a computer.

<!-- onsite:screen {"shows": "chip"} -->

The Hermes Desktop window, with a chat in the middle. In the bottom
right corner, in the status bar, is a chip with a green dot. It reads
"onsite: laptop" and then the folder, "…/work/app".

<!-- /onsite:screen -->

If there is no chip at all, the app's half of onsite is missing or
switched off. Open Hermes Market, then Plugins, then Installed, and
look for `onsite-desktop`. If it is there, turn on its switch. If it
is not, the README has the step that puts the half in place, under
[Install](../README.md#install). Before Hermes 1.0 the list is under
Capabilities, then Plugins, and the switch is labelled Desktop.

## Start work on your computer

### 1. Click the chip

Click the chip in the bottom right corner. A pane opens on the right
side of the window. It is titled "Onsite".

<!-- onsite:screen {"shows": "pane"} -->

The onsite pane, on the right of the chat. At the top, four rows,
each a name with its value beside it: "Runs on", "laptop
(you@laptop.example)". "State", "connected (42 ms)". "Folder",
"/home/you/work/app". "Why", "the folder is on its disk". Below
that is a list of two machines, each with a green dot. The first is
"laptop (you@laptop.example)". Under it is a bar of two buttons,
"New session" and "Open project". The second is "server (Hermes
server)", marked "default", with no buttons. Then a hint, "Move this
session with /onsite <target>."
Last, "Your turns", which says "A command that needs you to type
something shows up above the message box, and is listed here."

<!-- /onsite:screen -->

### 2. Click Open project

Click **Open project** under your computer. A tree of the folders in
your home folder there opens in the pane. It looks and works like
the app's Files pane.

- Click a folder to pick it. It opens to show the folders inside.
- Click it again to close it.
- Click the arrow above the tree to see the folder above.
- Click the eye above the tree to see the folders whose names start
  with a dot.

When the line under the tree names your project's folder, click
**Open as project**. A new chat opens in it. It is named for the folder
and the computer, such as "app on laptop". From here on, what Hermes
does in that chat happens in that folder, on that computer.

The folder is also added to the app's own project list, under its
name. Next time you can pick it there.

Only a computer Hermes reaches over the network has the buttons. A
chat on the server itself starts the way it did before onsite.

### 3. Or start in your home folder

Click **New session** under your computer for a chat in your home
folder there, named such as "you on laptop". It is the quick way in
when the work is not in one project.

To move a chat you already have, start a new one with Open project.
The app has a "Change working directory" item, and it hides it on
most chats that reach a server over the network.

<!-- onsite:notice -->

These are your real files, shown through the server. onsite does not
copy them. A file you save there is saved on your computer.

<!-- /onsite:notice -->

The list under Open project shows each folder by its path on your
computer. Go up past your home folder and you see the rest of its
disk. The app's own pickers show the same folders a few levels down,
under a folder named for the computer.

## See where Hermes is working

The chip always says where. It has four looks.

<!-- onsite:screen {"shows": "chip-states", "caption": "Drawing of the chip. Beside each look is what you see when you rest the pointer on it."} -->

Four versions of the chip, each beside its hover text. A grey dot and
"onsite": it is checking where this session runs. A green dot and
"onsite: laptop …/work/app": tools run on laptop, the state is
"connected (42 ms)", with the folder and the reason. A red dot and
"onsite: laptop …/work/app": the state is "not reachable (no answer
in 4s)". A red dot and "onsite: not set up": "The host has no onsite
plugin enabled." 

<!-- /onsite:screen -->

| The chip shows | It means |
| --- | --- |
| A grey dot and "onsite" | It is checking. This lasts a moment. |
| A green dot and a computer's name | Hermes is working there, in the folder shown. |
| A red dot and a computer's name | onsite cannot reach that computer right now. |
| A red dot and "onsite: not set up" | onsite could not answer for the Hermes you are talking to. Rest the pointer on the chip to read why. |

The chip shows the last two parts of the folder. Rest the pointer on
it, or click it, for the whole path and for **Why**: the reason that
computer was picked. The reasons are short, such as "the folder is on
its disk" or "set with /onsite". After the first command in a chat
the reason reads "this session started there", because a chat stays
on the computer it started on.

### Move a chat to another computer

Type this in the chat, with the computer's name:

```text
/onsite laptop
```

To hand the choice back to the folder, type:

```text
/onsite auto
```

Hermes is told with your next message. onsite adds one note to it
that names the new computer, because the same folder can have a
different path there.

## Say yes or no

Before a risky command, Hermes stops and asks you. It asks in the app
you are using, not on some other screen. The question is Hermes' own.
onsite adds no second question and never answers for you.

<!-- onsite:screen {"shows": "approval", "caption": "Drawing of the screen. The question is Hermes' own, and its wording and buttons differ from this."} -->

A chat. You asked Hermes to clear out the old build folder. Hermes
says that deletes files, so it needs your say-so. Below is a box with
the command, "rm -r build", and two buttons, to approve it or to deny
it. The chip in the corner still reads "onsite: laptop".

<!-- /onsite:screen -->

Look at the chip before you answer. It tells you which computer the
command will run on.

<!-- onsite:notice {"kind": "limit"} -->

That question is the only safety net. On your computer Hermes can do
anything you can do. Read the command before you say yes.

<!-- /onsite:notice -->

## When a command needs you

Some commands stop and ask for something only you have, such as a
login or a token. Hermes cannot answer for you, so it hands you the
command. A card opens above the message box.

<!-- onsite:screen {"shows": "your-turn"} -->

A chat. Hermes says the login needs your token. Above the message box
is a card that says "Asks for your registry token." with two buttons,
Skip and Start, the command "sh scripts/login.sh", and a line that
says where it runs. A second copy of the card shows it after a click
on Start: the command asks "Registry token:" and a box holds a hidden
answer. A third copy shows it at the end: the command says you are
logged in, and there is a tick box, "Show the agent what it printed",
and a button, Continue.

<!-- /onsite:screen -->

1. Read the command, then click **Start**. Nothing runs before that.
2. Type your answer in the box and press Return. It is hidden when
   the command asks for a secret.
3. Click **Continue**. Hermes hears whether the command worked, and
   carries on. It does not see what the command printed unless you
   tick **Show the agent what it printed**.

**Skip** tells Hermes you would rather not. **Stop** ends a command
that is running.

What you type goes through your server to your computer. onsite does
not save it, and Hermes' agent is not shown it.

Take your time. Hermes waits about six minutes. After that the card
stays, and Continue sends Hermes a message to say you are done.

## Add or change a computer

Open Settings, then Plugins, then **Onsite**. It is one page.

<!-- onsite:screen {"shows": "machines"} -->

The Onsite page in Settings. A line at the top says "Onsite runs a
session's commands and file edits on the machine its folder lives
on. A session picks its machine from the folder it is opened in."
Under it is a row named "Applies to" with two profiles, "home" and
"work". "home" is picked. A box reads "Onsite is on for this profile.
Sessions started from now use it." and has a button, "Turn off".
Under the heading "Machines" are two rows. The first is "laptop",
"you@laptop.example", with Edit and Remove. The second is "server",
"Hermes server · default", with Edit and a Remove button that is
greyed out. A small line reads "The default machine runs every
session whose folder belongs to no machine." At the bottom is a
button, "Add a machine".

<!-- /onsite:screen -->

| On the page | What it is |
| --- | --- |
| Applies to | The profile whose settings you are looking at. It shows only when you have more than one. Picking another does not move your chats. |
| Turn on, Turn off | Whether new chats in this profile use onsite at all. Saving your first computer turns it on for you. |
| Hermes server | The computer Hermes runs on, which may not be the one you are sitting at. |
| default | The computer that runs a chat whose folder belongs to none of them. It is the server unless you choose another. |

### Add one

Click **Add a machine** and fill in the form. A field with a star is
needed. If something is missing or wrong when you click Save, that
field turns red and says what it wants. Nothing is saved until every
field is right.

<!-- onsite:screen {"shows": "machine-form"} -->

The form for a machine. From the top: "Name", with a star, filled
with "laptop". "Where it is", set to "Another machine, over SSH".
"Address", with a star, filled with "laptop.example". "Log in as",
with a star, filled with "you". "Port", empty. "Key file on the
Hermes server", empty, with a button under it, "Make a key on the
server". "Folder on the server for its files (leave empty for the
usual place)", empty. "Its screen is reached by", set to "Hermes'
driver if it is installed there, else screen sharing". "Folders that
belong to it, one a line", empty. An empty box, "Make it the default:
it runs every session whose folder belongs to no machine". A line
that reads "A field marked * is needed." A line that reads
"Connected in 42 ms." Then three buttons: Save, Test connection and
Cancel.

<!-- /onsite:screen -->

| Field | What to put in it |
| --- | --- |
| Name | A short name you will recognise, such as "laptop". Small letters, digits and hyphens only, starting with a letter. You cannot change it later. |
| Where it is | "Another machine, over SSH" for any computer but the server. The other choice, "The machine Hermes runs on", is the server itself. |
| Address | The name or address the server uses to reach this computer. |
| Log in as | Your user name on that computer. |
| Port | Leave it empty unless you were told a number. |
| Key file on the Hermes server | Leave it empty if the person who runs your server said the key is taken care of. If not, see "Give the server a key" below. |
| Folder on the server for its files | Leave it empty unless a message on the page tells you to name one. |
| Its screen is reached by | Leave it as it is. It only matters if you let Hermes see and use this computer's screen. |
| Folders that belong to it | Leave it empty at first. It is for a folder that has the same path on the server and on this computer. A chat started with "New session" needs nothing here. One folder on each line, written in full from the first slash, such as "/srv/shared/". |
| Make it the default | Leave it empty for your own computer. Tick it only if every chat with no folder of its own should run there. |

### Give the server a key

The server logs in to your computer with a key, not a password. If
nobody has set one up, the page can make one. You then add its
public half to your own computer, by hand.

1. In the form, click **Make a key on the server**. A box appears
   with one long line that starts with "ssh-ed25519". That is the
   public half of the key. It is not a secret.
2. Click **Copy**.
3. On the computer you are adding, open a terminal and run the line
   for its system, below.
4. Back in the app, click **Test connection**.

On a Mac, with the app open on that same Mac:

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh && { echo; pbpaste; } >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys
```

On Linux, or when the app is open on a different computer:

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh && { echo; cat; } >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys
```

The second one waits. Paste the key, press Enter, then hold Ctrl and
press D.

Either line adds the key as a new entry in a file on your computer,
`~/.ssh/authorized_keys`. That entry lets the server's key log in as
you. The secret half stays on the server. To take the access back,
open that file and delete the entry that ends in "onsite-" and the
name you gave the computer.

The app shows the key and not these lines. Hermes will not install a
plugin that carries a command for adding keys to an account, because
a plugin that did could let its author in. So the lines are here,
where you can read them before you type them. "Show me the steps" in
the app opens this page.

### Test, then save

Click **Test connection** before you save. It tries the computer as
you typed it and saves nothing. You get one of these answers:

- "Connected in 42 ms." It works. Click **Save**.
- "No connection:" and a reason. Check the address and the user name,
  and that the computer is awake. If the reason says "Permission
  denied", your computer has not let the server's key in: do the
  steps under "Give the server a key", or ask the person who runs
  your server.
- A red line under a field. Fix that field.

When you save your first computer, the page tells you two more
things it did. It added "server", the computer Hermes runs on, as
the default. And it turned onsite on, so the next chat you start can
use your computer.

### Change or remove one

**Edit** opens the same form. **Remove** takes the computer off the
list at once. It does not ask first. If the server made a key for
it, that key is deleted from the server.

You cannot remove the computer marked "default". Its Remove button
is greyed out. Tick "Make it the default" on another computer first.

## If something goes wrong

| You see | It means | Do this |
| --- | --- | --- |
| A red dot on the chip | The computer is asleep, off or off the network. | Wake it. Work picks up by itself within about 10 seconds. |
| Hermes says a command has "no exit status" | The link dropped while the command was running. It may have finished or not. Hermes will not run it twice by itself. | Check the result on your computer, then tell Hermes what you found. |
| "onsite: not set up" | onsite is off, has no computers, has a setting it cannot read or is not selected on the server, or the app could not reach the server. | Rest the pointer on the chip to read which. Click the chip: the pane has a button that opens the Onsite settings, where you can add a computer. Or ask the person who runs your server. |
| "onsite: off" | onsite has computers but is turned off for this profile, so every command runs on the server. | Click the chip, then "Turn onsite on" in the pane. It applies to chats you start after that. |
| A message that names a profile, such as: This chat belongs to the "home" profile. The app asked the "work" profile, which has no onsite plugin enabled. | The app is asking a different Hermes profile than the one this chat belongs to. | Pick the profile the message names, in the Sessions tab. |
| A line under a machine in the pane that says it "cannot be mounted" or "could not be mounted", with a reason | The server could not show that computer's files. | Read the reason. If it names a line to run, such as one that installs `sshfs`, the person who runs your server runs it there. If it says the place is "inside the Hermes home", that person names a `mount` folder for the computer, as [A target's files on the host](../README.md#a-targets-files-on-the-host) says. Then open the pane again. |
| A line under a machine that says it "is not answering. It may be asleep." | The computer did not answer. | Wake it and click New session again. |
| An empty file tree, or the app says the chat's folder is gone | The computer is asleep or off the network, or the server restarted. | Wake the computer. The files come back by themselves within a few seconds. Rest the pointer on the chip: a line that starts "Files:" says why if they do not. |
| On a card: "is not answering. It may be asleep." | The computer the command runs on is asleep or off the network. | Wake it and click Start again. The card waits. |
| On a card: "This was cut off when Hermes restarted." | The server restarted while the command was running. | Click Skip, then ask Hermes again. |
| Under Open project: "could not be read", with a reason | Your account on that computer may not open the folder. | Go Up and pick another folder. |
| No Onsite entry in Settings | Your version of the app cannot show a plugin's settings page. | Use the commands in the [README](../README.md#set-up). |

## What to type

You never have to type a command. These are here if you like to.

| Type this in the chat | What happens |
| --- | --- |
| `/onsite` | Shows where this chat runs, and why. |
| `/onsite laptop` | Moves this chat to the computer named laptop. |
| `/onsite auto` | Lets the folder pick the computer again. |

## What is not proven yet

onsite is new. These are the things in this guide that nobody has
checked in the real app yet.

<!-- onsite:notice {"kind": "untested"} -->

The card for a command that needs you has been used inside the real
Hermes Desktop app, with a real model, on a test rig. The New session
and Open project buttons and the Machines page have been used there
with a scripted model in place of a real one. So have the chip, the pane and the app's file tree on a
computer's files. The app's own folder picker has not been seen on
those files. Open project has not yet been used by a person on their
own computer.

Hermes' yes-or-no question has been answered in the real app, on the
same rig. A "no" left the folder where it was, and a "yes" removed
it. No person has yet answered it for a command a real model asked
for.

A laptop that really falls asleep has not been tried. The tests cut
the network link, which is not quite the same.

<!-- /onsite:notice -->

The full list is in the README, under
[What is tested](../README.md#what-is-tested). The screens in this
guide are drawings. Every word inside the chip, the pane, the cards
and the settings pages is a word onsite shows. The chat lines and
Hermes' own question are examples, and the app around them will look
different.
