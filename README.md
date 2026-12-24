# L2Axis Control

A floating control panel for players of the **L2Axis** (Lineage II High Five) server: a small dark window that sits next to the game.
It puts in one place what you usually keep in your head or in a notepad: your game windows, ping, boss respawns,
server events, votes, timers and a crafting guide.

**New here and not a programmer?** Read the step-by-step guide:
**[English guide](docs/GUIDE.md)** · **[Guia em português](docs/GUIA.md)** · **[Guía en español](docs/GUIA-ES.md)**

> 🇧🇷 **Resumo em português** no fim da página.

![Clients tab](docs/img/clients.png)

## Features

| Page | What it does |
|---|---|
| **Clients** | Account cards (up to 10): open, focus, minimize and close each game window. Each card shows whether the character is in game, the region, time online and HP/MP. A **monitor map** draws your monitors as they are: click one to arrange the windows on it, drag an account onto a monitor to move its window there, or drop one client on another so the two windows trade places. Layout presets (one per monitor, two side by side, two plus one...) follow the clients you have open. Save and restore the layout. Drag an account by the grip at the start of its row to change the order of the list (it scrolls along). Named **groups** open a set of accounts together. In compact mode the window lists the open clients with their HP and MP. Optional **auto-login** (see below). |
| **Network** | Live ping and packet loss to the game server with a 2-minute graph. Cloudflare WARP status and on/off toggle. |
| **Bosses** | Respawn countdowns with date and time, filters, search, sort and level ranges, level/area/coordinates from the game's own data files. A **map** in a side pane attached to the panel (the game's own world map, read from your client) shows every boss, area names, the server's Alt+B teleports, the area each of your accounts is in, the Tower of Insolence floor of each boss, and the fastest way there: the nearest Alt+B teleport (or Gatekeeper), then the run. |
| **Craft** | Step-by-step guide for every top-tier item (Dynasty, Icarus, Moirai, Vesper): crafting order, material tree, shopping list, masterworks, a plan for your class, gear without a recipe and accessories, with where everything drops. |
| **Drops** | Every High Five monster with everything it drops and gives by spoil (official lists, corrected by the server's own Alt+B > Database pages you open in game, marked ✓): search **by item** (every monster that gives it, best average first) or **by monster / area** (what each one gives), show drop, spoil or both, level filter, sort an open table by any column, a ★ **wish list** that ranks the monsters by how much of your starred items they give, and 🗺 to see on the map where the monster spawns and the fastest way there. |
| **Votes** | All vote sites with a 12-hour timer each, a beep when you can vote again and one button to open every available site. |
| **Events** | Every server event from the forum (Border Blitz, Battle Royale, Fight the Fakes, Giant Rats, Zombie Apocalypse, Lucky Pig, the Spirits, Treasure Hunt): next start in **your** time zone, how to take part and rewards. Live status (registration open, started, ended, cancelled) from the server announcements in the chat, plus the latest announcements. Each event has a bell: alerts come only for the ones you leave on, and the ones with a fixed time also warn before they start. |
| **Timers** | Your own countdowns (instances, raids, buffs…). |
| **Options** | Language (English / Português / Deutsch / Español), always on top, transparency, text size, auto-login and alert settings. In game: chat colours, short messages and on-screen alerts with a sound (skill landed, resisted or dodged, shots running out), from ready-made PvP / Farm / Spoil profiles. Marked items: the title over the monsters that give them by spoil in a chosen colour, and a mark on the item's name. Spoil and Drop icons on the target with the server's own lists, as far as you have opened them in Alt+B. L2Axis links and game folders. The name of the skill you use can show on screen too, so a failure with no name can be told apart. A key can show or hide the panel, and it can turn fainter while the pointer is away. |

**Alerts** (sound + a small notice in the corner that never takes the keyboard from the game): a client
disconnected or closed by itself, a character died, HP below 30 %, MP below 10 %, an event opened registration or started.
A click on a notice about a client brings that game to the front, and short ticks after the sound say which account it is.

## How it gets its information

Only from what is already on your PC and on your screen:

- **Windows itself:** the list of running programs, their windows and their network connections (to know if a client
  is connected to the server), and ping to the server.
- **Files the game writes itself:** `system/l2.log` (when the character entered the world, the region) and
  `system/WindowsInfo.ini` (where the status window is).
- **The image of the game window:** the HP/MP bars, the buttons of the login screens and the chat box. Text in the chat
  is read with the OCR that comes with Windows; only the server announcements (cyan) are used, players' chat is ignored.

It does **not** read or write the game's memory and does **not** read or change network traffic.

### What it sends to the game

Only the **auto-login**, and only if you turn it on for an account:
it types *your own* saved login and password on the login screen, presses Enter (or clicks) to confirm the server and,
if you ticked it for that account, to start with the last character played. Nothing else: no keys, clicks or
automation while you play. Passwords are encrypted with Windows (DPAPI): only your Windows user on your PC can read
them, and they are never shown again in the panel.

### About the Bosses tab

The game shows boss status in the **Alt+B → Bosses** community board. The panel reads that page from a file
(`system/bd.ini`), and so do the map's Alt+B teleports and the Database lists. The game only writes that file with a
small change to `interface.u`, which the panel installs itself: **Install** in the Bosses tab (close the game first),
**Remove** in Options → Links.

- It changes 3 unused lines of one function (`BoardWnd.HandleShowBoardPacket`, which receives each Alt+B page):
  they now save the page with `SetINIString` / `RefreshINI`, functions the interface already uses. 58 bytes of that
  function and the file's checksum change; nothing else in the file moves.
- It is only applied to an exact L2Axis `interface.u` it was checked on: patch 7.5 (2026-12-24) and the one before it
  (SHA-256 of the whole file). The result must
  match the known version byte for byte, or nothing is written. Another version is left alone, and the panel says so.
- The original is kept as `system/interface.u.l2axis`; Remove writes the original bytes back.
- If the L2Axis updater replaces `interface.u`, the Bosses tab shows Install again.

## Installation (short version)

Windows 10/11. Full step by step with pictures: **[English](docs/GUIDE.md)** · **[Português](docs/GUIA.md)** · **[Español](docs/GUIA-ES.md)**.

1. **Code → Download ZIP** on this page and extract the folder **inside your L2Axis client folder**, next to `system`.
2. Double-click **`install.bat`** (it installs Python if needed, the only dependency and creates the Desktop shortcut).
3. Open **L2Axis Control** from your Desktop and answer **Yes** to the administrator question.

<details>
<summary>Manual installation</summary>

```
pip install -r requirements.txt
pythonw l2axis_control.pyw
```
Run it as administrator (`l2.exe` runs as administrator, so the panel needs the same to open clients and to type the
auto-login).
</details>

Your settings, timers and (encrypted) accounts are stored in `data.json` next to the script. That file is personal —
it is ignored by Git and should never be shared.

## Privacy

- No telemetry, no accounts, no internet access other than ping to the game server, opening links in your browser and
  the optional WARP toggle.
- The panel's interface is served on `127.0.0.1` only, protected by a random token generated at every start.
- The chat images used for the announcements are temporary files in your Windows `TEMP` folder, overwritten every
  few seconds and never sent anywhere.
- When the panel warns that a character died, it keeps the small picture of the HP/MP bars it read (with the character's
  name) in its own `diag` folder, the last 20 only, to check false alarms. It is never sent anywhere; delete it when you like.

## License

[MIT](LICENSE). The databases `data/h5_db.json` and `data/items_db.json` are derived from the
[L2J Server datapack](https://bitbucket.org/l2jserver/l2j-server-datapack) and are distributed under the
**GPL-3.0** (see [data/NOTICE.md](data/NOTICE.md)). The map regions and the Gatekeeper teleports (`data/map_db.json`) also come from that datapack. `data/l2axis_teleports.json` lists the destinations of the L2Axis Alt+B teleport as shown in game (the panel updates it when you open those pages). `data/l2axis_db.json` holds the L2Axis drop and spoil lists from the Alt+B > Database pages, as seen in game: the panel keeps every Database page you open in `server_db.json` (local) and `tools/publish_server_db.py` merges it into that file. The world map image is not included: the panel builds it from your own client (`SysTextures/L2_RadarMap.utx`). Those are the official
High Five values: L2Axis may use its own rates and drop lists. Event schedules come from the L2Axis forum posts.
Game icons are not included: the panel reads them from your own client. The pixel art (the GM's sprite, the water effect and the little sprites on empty lists) was made for this panel with [pixelfx](https://github.com/patch-gg/pixelfx) and [codixel](https://github.com/mankidev/codixel), both MIT; the scripts are in `tools/pixelart`. Lineage II is a trademark of NCSOFT. This is
an unofficial community tool and is not affiliated with NCSOFT or with the L2Axis staff.

---

## 🇧🇷 Resumo em português

Painel flutuante para quem joga no **L2Axis**: uma janela escura e pequena que fica ao lado do jogo. **Guia passo a passo:
[docs/GUIA.md](docs/GUIA.md).**

- **Clientes:** cartões por conta (até 10) com status (no jogo, região, tempo online, HP/MP), mapa dos monitores
  (clique para organizar, arraste a conta para levar a janela, solte um client sobre outro para os dois trocarem
  de lugar), arranjos prontos (uma por monitor, duas lado a lado, duas + uma...) que acompanham os clients abertos,
  ordem das contas à sua escolha e login automático opcional.
- **Avisos:** caiu/fechou, morreu, HP baixo, MP baixo, evento abrindo inscrição ou começando.
- **Eventos:** todos os eventos do servidor com o próximo horário no seu fuso, como participar e recompensas;
  status ao vivo lido dos anúncios do chat.
- **Drops:** todos os mobs do High Five com tudo o que dropam e dão por spoil, por item ou por mob/área.
- **Rede, Bosses, Craft, Votos, Timers e Opções.**

**Não** lê a memória do jogo nem o tráfego de rede. Lê só o que já está na tela e nos arquivos que o próprio jogo
grava. O único envio ao jogo é o login automático que você liga: digita o seu login/senha salvos (criptografados pelo
Windows) e confirma o servidor e o personagem.
