# L2Axis Control — step-by-step guide

This guide is for players who are **not programmers**. It goes from downloading the panel to using every page.
Versão em português: [GUIA.md](GUIA.md) · Versión en español: [GUIA-ES.md](GUIA-ES.md).

**Contents**

1. [Before you start](#1-before-you-start)
2. [Download](#2-download)
3. [Install](#3-install)
4. [First start](#4-first-start)
5. [Clients: your game windows](#5-clients-your-game-windows)
6. [Auto-login](#6-auto-login)
7. [Alerts](#7-alerts)
8. [Events](#8-events)
9. [The other pages](#9-the-other-pages)
10. [Updating to a new version](#10-updating-to-a-new-version)
11. [Problems and answers](#11-problems-and-answers)
12. [Uninstall](#12-uninstall)

---

## 1. Before you start

- A PC with **Windows 10 or 11**.
- The **L2Axis game client** already installed (the folder that has the `system` folder with `l2.exe` inside).
- About 5 minutes.

**Is it safe?** The panel is open source: every line is on this page and anyone can read it. It does not read the
game's memory, does not touch the network traffic and does not play for you. If you are unsure, you can give the files
to an AI assistant (Claude, ChatGPT…) and ask it to check them, or wait for the server staff's opinion on the forum.

## 2. Download

1. On the project page on GitHub, click the green **Code** button and then **Download ZIP**.
2. Open your **Downloads** folder, right-click the ZIP and choose **Extract All…**.
3. Move the extracted folder (`L2AxisControl-main`) **into your L2Axis client folder**, next to the `system` folder:

```
L2Axis\
├─ system\                 ← the game (l2.exe is here)
└─ L2AxisControl-main\     ← the panel
```

The folder name does not matter, only its place: it must be next to `system`.

## 3. Install

1. Open the `L2AxisControl-main` folder and double-click **`install.bat`**.
2. If Windows shows **"Windows protected your PC"**, click **More info → Run anyway**.
   This happens with any file downloaded from the internet. `install.bat` and `install.ps1` are plain text: you can open
   them with Notepad and read them first.
3. A black window opens and checks everything:
   - **Python** — the language the panel is written in. If it is missing, it asks
     *"Install Python 3.12 now with winget? (y/n)"*: type **y** and press Enter.
   - **pywebview** — the only extra piece the panel needs. It is installed automatically.
   - **Folder** — it checks the panel is next to the game. If it says `system\l2.exe was not found`, go back to step 2.3.
   - **Shortcuts** — it creates **L2Axis Control** on your Desktop and in the Start Menu.
4. When it says it is done, press any key to close the window.

## 4. First start

1. Double-click **L2Axis Control** on your Desktop.
2. Windows asks *"Do you want to allow this app to make changes to your device?"* — click **Yes**.
   The game runs as administrator, so the panel needs the same rights to open clients and type the auto-login.
   This question appears every time you open the panel.
3. The panel opens on top of your other windows. The first time, and after a game update,
   it reads your game's files for the item and recipe lists: you see an outline of the panel and a percentage meanwhile.

Basics of the window:

- **Move:** drag the title bar.
- **Resize:** drag the right edge, the bottom edge or the bottom-right corner.
- **▲ (compact):** shows only ping, loss and clients, and a line per open client with its HP and MP; click a line to
  bring that client to the front. Click ▲ again to expand.
- **_ and ✕:** minimize and close.
- **Side menu:** the pages are in the column on the left (Clients, Network, Bosses, Craft, Drops, Votes, Events,
  Timers, Options). In a short window only the icons show; hover one for its name.
- **Language:** Options → Panel → PT-BR / EN / DE / ES.

## 5. Clients: your game windows

![Clients page](img/clients.png)

Each **row** is one of your accounts. Click the name to rename it (the name also shows in the game window title,
which helps when you have several open). **+ New account** adds a row (up to 10); the **✕** that shows under the
pointer on a stopped account removes it. Beside **Open all**, the two icons minimize and close every game.

To change the **order of the accounts**, drag an account by the dotted grip that shows at the start of its row under the pointer (or, with the
name selected, **Alt+↑** / **Alt+↓**). The account takes its saved login, saved window position and open game along.
A gold line shows where it will go; near the top or the bottom the list scrolls by itself (the mouse wheel works too),
and **Esc** cancels.

**Groups:** with **+ Group** you give a name to a set of accounts (for example *Farm* or *PvP*). The group's button
opens those accounts together, each with its own auto-login, and once all of them have a window the saved positions
come back by themselves. The pencil beside it edits or deletes the group.

Buttons on each row:

| Button | What it does |
|---|---|
| **▶ Open** | Opens a game client for this account. |
| **Focus** | Brings that game window to the front. |
| 🔑 (key) | Types the saved login and password now (on the login screen). |
| **_** | Minimizes that game window. |
| ⏻ (power) | Closes that client (asks first). |
| 👤 (account) | Set up the account: login, password and the auto-login options. |

The line under the name shows the state, for example `in game · Aden · online 1h12m`, with the HP and MP bars beside it:

- **in game / region / online** — read from the game's own log file, which only exists for the first two clients
  opened. From the third on, the panel knows the character is in game from the status window (the one with the
  bars): with it in view and the game window not minimized you get `in game` and the bars, without region or time
  online; when it cannot be read, just `connected`.
- **HP / MP** — read from the bars of the game window. Only while the window is **not minimized** (it may be behind
  other windows or on another monitor).
- **⚠ DISCONNECTED** (red) — the client lost its connection to the server.

### Monitors

The **monitor map** shows your monitors as they are placed (★ = main monitor), with the accounts that are on each one.

- **Click a monitor** to arrange all the game windows on it side by side.
- **Drag an account** (its row, or its name on the map) **onto a monitor** to move that window there.
- **Arrange:** ready-made buttons for each way to split the open clients over the monitors (one per monitor, two side
  by side on one monitor, two on one and one on the other...). Each button draws your monitors with the windows; hover
  it to see which account goes to which monitor. The list changes by itself when you open or close a client, and the
  current layout is lit. Shown with 2 monitors or more.
- The buttons on the right: spread the windows over **all** monitors, **save** the current layout, **restore** the saved
  layout.
- **Drop one client on another** on the map (drag it by its name) and the two windows trade places.

The server allows up to **5 clients per PC (HWID)**; the panel warns you before opening more.

## 6. Auto-login

The panel can type your login when a client opens, and even take you into the game.

1. On the account's row, click 👤 (account).
2. Type the **login** and **password** (exactly as you use in the game — L2Axis creates a new account if the login does
   not exist, so double-check the spelling).
3. Tick **Log in automatically when opened from the panel**.
4. Optional: tick **After logging in, enter the game with the last character played**.
5. Click **Save**.

From now on, **▶ Open** on that account:

1. waits until the **Log In** button shows up and types login and password;
2. waits for the server list and confirms the server;
3. stops at character selection — or, if you ticked it, starts with the last character played.

A small window in the bottom-right corner shows each step for each account (yellow = in progress, green = done,
red = failed, with the reason). It never takes the keyboard from the game, so you can do other things meanwhile.
You can move the game window too: the typing waits while you hold it and goes on when you let go.
In **Options → Panel → Auto login** you can choose to stop on the server list instead.

**Your password** is encrypted by Windows: only your Windows user on this PC can read it. It is never shown again in the
panel and never leaves your PC.

## 7. Alerts

The panel beeps and shows a notice (at the top of the panel and in the small corner window) when:

| Alert | When |
|---|---|
| **dropped** | A client lost the connection to the server while still open. |
| **closed by itself** | A client in game closed without you closing it (crash or disconnect). |
| **died** | The character's HP reached 0. |
| **HP at …%** | HP below 30 %. |
| **MP at …%** | MP below 10 % (e.g. out of mana potions on auto farm). |
| **registration open / started** | A server event opened registration or started (read in the chat). |

Each alert fires once and re-arms when things are back to normal. HP/MP/death alerts need the game window
**not minimized**. You can turn the HP/MP and event alerts off in **Options → Panel → Alerts**.

![Alerts window](img/alerts.png)

An alert about a client (died, HP or MP low, dropped, closed) leads to it: **click the notice**, in the panel or in
the small corner window, and that game comes to the front. After the sound, short ticks play for the account's place
in the list (1 to 5), so you know which one without looking; this can be turned off in Options → Panel → Alerts.

## 8. Events

![Events page](img/events.png)

The **Events** page lists the server events, the soonest first:

- the time of the next one, **already in your time zone** (the server uses GMT+3; the panel converts it);
- **click an event** to see how to take part and the rewards;
- green = happening now or registration open.

**Live status:** while one of your characters is in game with its window **not minimized**, the panel reads the server
announcements in the chat every few seconds (only the cyan announcements, never players' messages). It then updates
the events by itself — registration open, started, ended, cancelled ("not enough players") — and lists the latest
announcements at the bottom.

Events that depend on the server restart (Lucky Pig, the Spirits) show *waiting for an announcement* until the panel
sees them announced once; after that it calculates the next ones.

Each event has a **bell**: leave it lit only on the ones you want to be told about (for example Super Lucky Pig and
Zombie Apocalypse). The ones with a fixed time also warn before they start (when registration opens, or 10 minutes
before), even without reading the chat.

## 9. The other pages

| Page | Use |
|---|---|
| ![Network](img/network.png) | **Network:** ping and packet loss to the server, a 2-minute graph and the Cloudflare WARP switch. If your ping jumps or you lose packets, try WARP on (or off). |
| ![Bosses](img/bosses.png) | **Bosses:** respawn countdowns. In game, open **Alt+B → Bosses** to refresh them. ★ marks favorites (beep when they respawn). The first time, press **Install** there (with the game closed): it changes 58 bytes of `interface.u` so the game saves each Alt+B page where the panel reads it. **Remove** in Options → Links puts the original back. **🗺 Map:** see below. |
| ![Craft](img/craft.png) | **Craft:** choose your race and class at the top. **Recipes** lists the top items; click one for the step-by-step, the materials and where they drop. **My plan** shows the best item for each slot of your class. In **Compare**, a mage's weapon is measured by M.Atk (with the casting speed beside it); the others by estimated damage. |
| ![Votes](img/votes.png) | **Votes:** click **Vote** on a site to open it and start its 12-hour timer. **Open available ★** opens the main ones. Then type **.vote** in game. Vote with WARP/VPN **off**: the vote sites check your IP. |
| ![Timers](img/timers.png) | **Timers:** type a name and a time (`1:30` = 1 h 30 min) and click **Add**, or use a preset. It beeps when it ends. |
| ![Options](img/options.png) | **Options**, in four parts. **Panel:** language, always on top, transparency, text size, auto-login and alert settings. **Chat & alerts:** ready-made profiles (Game default, PvP, Farm, Spoil) for the chat colours, short messages and alerts at the top of the screen with a sound (skill landed, resisted or dodged, shots running out, buff removed, spoil activated), with a preview and **Customise** to set each item; it shows the next time the game starts. **Mobs & items:** search an item (e.g. Steel Mold) and mark it; the monsters that give it by spoil get the title over their head (on L2Axis, the server's "Lv 85*") in the chosen colour, and the item's name gets a mark and the top items' colour (it shows pink/purple). Emptying the list and applying puts everything back. Under **On the target**, "Spoil and Drop icons on the target" gives the target two icons with what the server's Alt+B says about the monster: only exact rows you have opened in Alt+B (item pages in Database), and the text says how many items are still unknown. **Links:** L2Axis links and shortcuts to the game folders. **About** shows the credits. Under **Customize**, *Skill used → On screen* shows the name of every skill you use, small and in the place of the screen you choose: when FAILED! comes up at the top, you can see which skill it was. Under **Panel → Window** there is a **key to show / hide the panel** and a transparency of its own for when the pointer is not over it. |

### Bosses map

![Bosses map](img/bosses_map.png)

In the **Bosses** page, click **🗺 Map**, the 🗺 button on the title bar, or **🗺 On the map** in a boss's details. The map
opens in a **side pane attached to the panel** (the window grows to the side; « closes it), with a quick boss list on
the left (with its own search) and the map on the right:

- every boss is a dot: **red** = alive, **yellow** = respawning soon / maybe spawned, **grey** = dead; epics have a gold ring;
- the **green square** is the area where each of your accounts is (the game only tells the area, not the exact spot);
- area names come from your game; zoom in to see more of them. **◆** marks the server's **Alt+B teleports**
  (instances, necropolises, Tower of Insolence floors…);
- bosses inside the **Tower of Insolence** show their **floor** (e.g. Cherub Galaxia · floor 13);
- **drag** to move, **mouse wheel** to zoom, ⤢ to see the whole continent;
- **click a boss** to see the fastest way there, drawn on the map (dashed = teleport, solid = run) and written below:
  the nearest **Alt+B teleport** (or Alt+B to a town → Gatekeeper) → run in a direction, with the time, and how many
  floors to go up or down in the Tower of Insolence;
- **From:** the town you start in (automatic = where your account is). Untick *Use the Alt+B teleport to towns* if you
  prefer only Gatekeepers.

The first time, the panel builds the map from your game files (about 30 seconds). Distances are in a straight line:
the real path can be a bit longer.

### Drops

![Drops page](img/drops.png)

The **Drops** page answers "where do I get this?" and "what does this monster give?", with drop and spoil together:

- **By item:** type the item you want (e.g. *Steel*, *Asofe*, a recipe). Click it to see **every** monster that gives
  it, with level, area, drop or spoil, chance, amount and the **average per monster** (best first). Long lists show
  the first 40 and a **Show all** button.
- **By monster / area:** type a monster or an area (e.g. *Hardin*) to see everything each monster there gives.
- **Drop + spoil / Drop / Spoil:** choose what goes into the list.
- **★ Wishes:** star the items you want with ★; the Wishes view shows the monsters that give the most of them
  together, in the level range you choose, and opens the best ones on the map.
- **Categories:** materials, intermediates (materials that are also crafted), gear parts, recipes, enchant, gear, dyes
  and other, each with its count; recipes, parts and gear also by **grade** (D … S84). With no search, the list comes
  grouped by category: click a group to open it.
- **Monster level min / max** keeps only the monsters you can farm; **sort** by best average, name or level.
- By monster, each row shows the icons of its best items.
- In the table of an open item or monster, **click a column title** (Monster, Lv, Area, Chance, Qty, Avg) to sort by
  it; another click reverses it.
- Monsters of places whose inside is not on the world map (Tower of Naia, Tully's Workshop, the Pagan Temple, the
  catacombs...) are shown at the **entrance** of the place, and the route ends with "go in".
- **🗺** opens the side map with the spawn spots (green ◆) of every monster that gives that item, and the fastest way
  to the chosen one. Click another spot, or another monster on the left, to switch.
- A monster with **no area** (in grey, at the end of the list) belongs to an instance, a quest or an event: the panel
  has nowhere to point to.

The chances are the official High Five ones, corrected by what you look at on the server itself:

- In game, **Alt+B > Database** shows the real L2Axis lists (search by item or by monster). With the panel open,
  **every page you open there is kept** by the panel, with no extra click. The panel never opens a page or runs a
  search by itself: the data grows with what you look up while playing.
- What came from the server has a **✓** and replaces the High Five chance for that monster. *L2Axis only* is shown
  only for monsters High Five does not have (no 🗺, because the panel does not know where they spawn).
- The Database lists have several pages. While one is missing, the item says *part of the server's list*; once all
  were seen (or match the total of the item search), the server's list replaces the High Five one.
- By monster, the Database card also tells whether the monster is **aggressive**, its HP and defences.
- The bottom of the page shows how many items were checked and the **changes** the panel saw (a chance that changed,
  a monster that entered or left a list).
- **Craft > Sources** shows the server's drop and spoil before the High Five data.

On L2Axis drop, spoil and adena are x8.

## 10. Updating to a new version

1. Close the panel (✕).
2. Download the new ZIP (step 2) and extract it.
3. Copy the new files **over** your current panel folder and accept replacing them.
   Your **`data.json`** (settings, accounts, timers) is not in the ZIP, so it is kept.
4. If the new version says so, run `install.bat` again. Then open the panel as usual.

## 11. Problems and answers

**The panel does not open.**
Open it from the **Desktop shortcut** and answer **Yes** to the administrator question. If nothing appears, look at
`errors.log` in the panel folder and post the last lines in the forum thread (it does not contain your password).

**Two panels are open / it keeps running after I close it.**
Close both with ✕. If one stays, end `pythonw.exe` in the Task Manager and open the shortcut again.

**Auto-login typed nothing.**
- Check the account has login and password saved (⚙) and the auto-login box ticked.
- The client must be opened with **▶ Open** in the panel.
- Do not minimize the game window while it logs in: the panel looks at the window to find the buttons.
  Behind other windows is fine.
- The small corner window tells where it stopped.

**HP/MP do not show, or no death alert.**
The game window is minimized (a minimized game draws nothing). Keep it open, even behind other windows or on another
monitor. If you moved the status window in the game, the panel finds the new place after you close that client once.

**Events say "waiting for an announcement" / the announcement list is empty.**
Keep one character in game with its window not minimized. The panel only learns what the chat shows.

**"The server allows up to 5 clients per HWID".**
That is the server's limit. A 5th client is usually refused at login.

**I want to change my saved password.**
👤 on the account's row → type the new password → Save. To remove it: 👤 → **Delete**.

**Where are my data?**
In `data.json`, in the panel folder. Do not share that file: it has your logins (passwords encrypted).

## 12. Uninstall

1. Close the panel.
2. Delete the panel folder (`L2AxisControl-main`).
3. Delete the **L2Axis Control** shortcuts from the Desktop and the Start Menu.

Python and pywebview can stay (other programs may use them) or be removed in **Settings → Apps**.
