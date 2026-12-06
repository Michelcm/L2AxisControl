"""Build data/h5_db.json: every monster and boss of High Five, where it spawns and everything it
drops and gives by spoil, plus the NPC exchanges (official data, nothing left out).

Sources (L2J Server datapack, High Five, GPL-3.0 - https://bitbucket.org/l2jserver/l2j-server-datapack)
- data/stats/npcs/*.xml: names, levels, aggression and the "death" (drop) and "corpse" (spoil) lists
- sql/spawnlist.sql, sql/raidboss_spawnlist.sql, sql/grandboss_data.sql, data/spawnlist/*.xml,
  data/hellbound/hellboundSpawns.xml: where each one spawns; data/minionData.xml: a minion spawns
  with its leader. NPCs spawned only by scripts (instances, events, quests) have no place.
- data/stats/items/*.xml: item names and kinds; data/multisell/*.xml: NPC exchanges
Area names come from the game client (HuntingZone-e.dat, and raiddata-e.dat for the bosses it lists).

The chronicle no longer changes, so this runs once and the JSON ships with the panel.
L2Axis has its own rates and some lists of its own: the panel shows this data as "official H5".

Usage (from the L2AxisControl folder, inside the game folder, so the client files can be read):
    python tools/build_h5_db.py <path to l2j-server-datapack checkout>
"""
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SPOT = 3000        # spawn points closer than this (game units) form one spot
MAX_SPOTS = 6      # per monster, the biggest spots
MAX_DEALS = 6      # NPC exchanges kept per item and direction
# what a player hunts; other NPC types are kept only when they have a drop or spoil list
# The client only knows where the entrance of each hunting zone is, so the nearest zone is wrong for
# places far from their entrance or under another region. Those are named here by map tile and
# height; None: instances, where nobody hunts in the open.
INTERIORS = [
    (lambda gx, gy, z: gx in (13, 14) and gy == 23 and z < -8000, "Seed of Annihilation"),
    (lambda gx, gy, z: gx <= 15, "Gracia"),
    (lambda gx, gy, z: gx == 19 and gy == 16 and z < -8000, "The Pagan Temple"),
    (lambda gx, gy, z: gx in (19, 20) and gy == 26 and z < -7000, "Hellbound"),
    (lambda gx, gy, z: gy == 10 and z < -7000, None),
    (lambda gx, gy, z: gx == 21 and gy == 25 and z < -6000, None),
]
FAR = 30000        # no named zone within this distance: no area
DEEP = 6000        # ... or far below / above the nearest one
HUNTED = {"L2Monster", "L2RaidBoss", "L2GrandBoss", "L2FlyMonster", "L2FlyRaidBoss", "L2RiftInvader",
          "L2FeedableBeast", "L2Chest", "L2SepulcherMonster", "L2FestivalMonster"}


def load_panel():
    spec = importlib.util.spec_from_file_location("panel", HERE / "l2axis_control.pyw")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hunting_zones(panel):
    r = panel._DatReader(panel.l2_decrypt413(panel.GAME_DIR / "HuntingZone-e.dat"))
    zones = []
    for _ in range(r.u32()):
        _zid, _typ, lvl, _unk = r.u32(), r.u32(), r.u32(), r.u32()
        x, y, _z = r.f32(), r.f32(), r.f32()
        r.ascf()
        r.u32()
        name = r.ascf()
        if x or y:
            zones.append((x, y, _z, name, lvl))
    return zones


_ROW = re.compile(r"\(([^()]*)\)")


def _sql_rows(path):
    """The value rows of an SQL file, commented-out rows included (a boss the datapack leaves to a
    script is still listed there with its place)."""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        for m in _ROW.finditer(line):
            yield [p.strip().strip("'\"") for p in m.group(1).split(",")]


def _num(text):
    return int(float(text))


def spawn_points(datapack):
    """npc id -> [(x, y, z)] from every spawn list."""
    points = defaultdict(list)
    sql = datapack / "src/main/resources/sql"

    def add(npc, x, y, z):
        try:
            npc, x, y, z = int(npc), _num(x), _num(y), _num(z)
        except ValueError:
            return
        if x or y:
            points[npc].append((x, y, z))

    for p in _sql_rows(sql / "spawnlist.sql"):
        # (location, count, npc_templateid, locx, locy, locz, ...)
        if len(p) >= 6:
            add(p[2], p[3], p[4], p[5])
    for name in ("raidboss_spawnlist.sql", "grandboss_data.sql"):
        for p in _sql_rows(sql / name):
            # (boss_id, loc_x, loc_y, loc_z, ...)
            if len(p) >= 4:
                add(p[0], p[1], p[2], p[3])
    data = datapack / "src/main/resources/data"
    for xml_file in list((data / "spawnlist").glob("*.xml")) + [data / "hellbound/hellboundSpawns.xml"]:
        for npc in ET.parse(xml_file).getroot().iter("npc"):
            loc = npc.find("location")
            src = loc if loc is not None else npc
            if src.get("x") and src.get("y"):
                add(npc.get("id"), src.get("x"), src.get("y"), src.get("z") or 0)
    # a minion without a spawn of its own is where its leader is
    for leader in ET.parse(data / "minionData.xml").getroot().iter("npc"):
        at = points.get(int(leader.get("id")))
        if not at:
            continue
        for minion in leader.iter("minion"):
            mid = int(minion.get("id"))
            if mid not in points:
                points[mid] = list(at)
    return points


def spots(points):
    """Spawn points grouped in spots: [x, y, z, how many], the biggest first."""
    groups = defaultdict(list)
    for x, y, z in points:
        groups[(x // SPOT, y // SPOT, z // 600)].append((x, y, z))  # by height too: tower floors stay apart
    out = []
    for _cell, pts in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        cz = sum(p[2] for p in pts) / len(pts)
        near = next((o for o in out if abs(o[0] - cx) < SPOT * 1.5 and abs(o[1] - cy) < SPOT * 1.5
                     and abs(o[2] - cz) < 600), None)
        if near:
            n = near[3] + len(pts)
            near[0] = (near[0] * near[3] + cx * len(pts)) / n
            near[1] = (near[1] * near[3] + cy * len(pts)) / n
            near[2] = (near[2] * near[3] + cz * len(pts)) / n
            near[3] = n
        else:
            out.append([cx, cy, cz, len(pts)])
    out.sort(key=lambda o: -o[3])
    return [[round(x), round(y), round(z), n] for x, y, z, n in out[:MAX_SPOTS]]


def item_info(datapack):
    names, kinds = {}, {}
    for xml_file in (datapack / "src/main/resources/data/stats/items").glob("*.xml"):
        for it in ET.parse(xml_file).getroot().iter("item"):
            iid = int(it.get("id"))
            names[iid] = it.get("name")
            kind = next((s.get("val") for s in it.findall("set") if s.get("name") == "etcitem_type"), None)
            kinds[iid] = (kind or it.get("type") or "").lower()
    return names, kinds


def _chance(value):
    return float(f"{value:.4g}")  # four significant digits: 0.0001234 % stays readable, the file stays small


def npc_lists(npc):
    """(drop, spoil) of one NPC: [item id, chance %, min, max]. A drop group gives one of its items,
    so an item's chance is the group's chance times its share of the group."""
    drop, spoil = [], []
    lists = npc.find("dropLists")
    if lists is None:
        return drop, spoil
    death = lists.find("death")
    if death is not None:
        for group in death.findall("group"):
            gchance = float(group.get("chance", 100))
            for item in group.findall("item"):
                drop.append([int(item.get("id")), _chance(gchance * float(item.get("chance", 100)) / 100),
                             int(item.get("min", 1)), int(item.get("max", 1))])
        for item in death.findall("item"):  # ungrouped
            drop.append([int(item.get("id")), _chance(float(item.get("chance", 100))),
                         int(item.get("min", 1)), int(item.get("max", 1))])
    corpse = lists.find("corpse")
    if corpse is not None:
        for item in corpse.findall("item"):
            spoil.append([int(item.get("id")), _chance(float(item.get("chance", 100))),
                          int(item.get("min", 1)), int(item.get("max", 1))])
    return drop, spoil


def _commented(xml_file):
    """Parse keeping comments: multisells name every id in the comment just before it."""
    return ET.parse(xml_file, ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))).getroot()


def multisells(datapack, names):
    """item id -> {"buy": [...], "into": [...]} from the NPC exchange lists (Mammon unseal, Ishuma,
    Olympiad, Kirklan...). "buy": what it costs to get the item; "into": what the item becomes."""
    shops = defaultdict(lambda: {"buy": [], "into": []})
    for xml_file in sorted((datapack / "src/main/resources/data/multisell").glob("*.xml")):
        root = _commented(xml_file)
        npc_names = []
        npcs = root.find("npcs")
        if npcs is not None:
            last = None
            for node in npcs:
                if node.tag == "npc":
                    last = node
                elif last is not None and node.tag is ET.Comment:
                    npc_names.append(re.sub(r"\s*\(.*\)$", "", node.text.strip()))
                    last = None
        if not npc_names:
            continue  # lists opened only by scripts or the community board
        for entry in root.findall("item"):
            comment, ingredients, products = None, [], []
            for node in entry:
                if node.tag is ET.Comment:
                    comment = node.text.strip()
                    continue
                item_id, count = int(node.get("id")), int(node.get("count"))
                if comment:
                    names.setdefault(item_id, comment)
                (ingredients if node.tag == "ingredient" else products).append([item_id, count])
                comment = None
            if len(products) != 1 or "{PvP}" in (names.get(products[0][0]) or ""):
                continue
            product = products[0][0]
            pname = names.get(product) or ""
            if len(ingredients) == 1 and pname and (names.get(ingredients[0][0]) or "").startswith(pname):
                continue  # Special Ability removal, {PvP} reversal or same-name swap: not a way to get it
            deal = {"npc": sorted(set(npc_names))[:3], "cost": ingredients, "product": product}
            if len(shops[product]["buy"]) < MAX_DEALS:
                shops[product]["buy"].append(deal)
            for item_id, count in ingredients:
                if item_id > 0 and count == 1 and len(shops[item_id]["into"]) < MAX_DEALS:
                    shops[item_id]["into"].append(deal)
    return shops


def main(datapack):
    datapack = Path(datapack)
    panel = load_panel()
    zones = hunting_zones(panel)
    bosses = panel.build_boss_db()   # the client's own zone for the bosses it lists
    points = spawn_points(datapack)
    names, kinds = item_info(datapack)

    def area_of(npc_id, sp):
        boss = bosses.get(str(npc_id))
        if boss and boss.get("zone"):
            return boss["zone"].strip()
        if not sp or not zones:
            return None
        x, y, z = sp[0][:3]
        tile = (x >> 15) + 20, (y >> 15) + 18   # as in the map file names (20_21...)
        for inside, name in INTERIORS:
            if inside(tile[0], tile[1], z):
                if name is None:
                    sp.clear()   # an instance: nowhere to walk to
                return name
        zx, zy, zz, name = min(zones, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)[:4]
        far = ((zx - x) ** 2 + (zy - y) ** 2) ** 0.5
        if far > FAR or (far > FAR / 3 and abs(zz - z) > DEEP):
            return None   # nothing named around: better no area than a wrong one
        return name.strip()

    raw = {}
    for xml_file in sorted((datapack / "src/main/resources/data/stats/npcs").glob("*.xml")):
        for npc in ET.parse(xml_file).getroot().iter("npc"):
            drop, spoil = npc_lists(npc)
            if npc.get("type") not in HUNTED and not (drop or spoil):
                continue
            ai = npc.find("ai")
            raw[int(npc.get("id"))] = {
                "name": (npc.get("name") or "").strip(), "level": int(npc.get("level", 0)), "type": npc.get("type"),
                "aggro": ai is not None and ai.get("isAggressive") == "true", "drop": drop, "spoil": spoil}
    raw = {k: v for k, v in raw.items() if v["name"]}

    # The same monster under several ids (quest, instance and event copies): one entry holds the
    # lists and every place, the others point to it ("of") so any id can still be recognised.
    groups = defaultdict(list)
    for npc_id, n in raw.items():
        groups[(n["name"].lower(), n["level"], n["type"] in ("L2RaidBoss", "L2GrandBoss"))].append(npc_id)
    npcs = {}
    for ids in groups.values():
        main_id = max(ids, key=lambda i: (len(points.get(i, ())), len(raw[i]["drop"]) + len(raw[i]["spoil"]), -i))
        if not (raw[main_id]["drop"] or raw[main_id]["spoil"]):  # the one in the field has no list: take a copy's
            with_lists = [i for i in ids if raw[i]["drop"] or raw[i]["spoil"]]
            if with_lists:
                src = max(with_lists, key=lambda i: len(raw[i]["drop"]) + len(raw[i]["spoil"]))
                raw[main_id]["drop"], raw[main_id]["spoil"] = raw[src]["drop"], raw[src]["spoil"]
        n = raw[main_id]
        sp = spots([p for i in ids for p in points.get(i, ())])
        entry = {"name": n["name"], "level": n["level"], "type": n["type"]}
        if n["aggro"]:
            entry["aggro"] = 1
        area = area_of(main_id, sp)
        if area:
            entry["area"] = area
        if sp:
            entry["spots"] = sp
        for kind in ("drop", "spoil"):
            if n[kind]:
                entry[kind] = sorted(n[kind], key=lambda e: -e[1])
        npcs[main_id] = entry
        for i in ids:
            if i != main_id:
                npcs[i] = {"name": raw[i]["name"], "level": raw[i]["level"], "type": raw[i]["type"], "of": main_id}

    shop_names = dict(names)
    shops = multisells(datapack, shop_names)
    used = {e[0] for n in npcs.values() for kind in ("drop", "spoil") for e in n.get(kind, ())}
    used |= {i for s in shops.values() for k in s.values() for d in k for i, _ in d["cost"] + [[d["product"], 1]]}
    used |= set(shops)
    out = {
        "source": "L2J Server datapack (High Five) - https://bitbucket.org/l2jserver/l2j-server-datapack - GPL-3.0; "
                  "area names from the game client",
        "note": "Official High Five monsters, drop and spoil chances and NPC exchanges. L2Axis has its own rates and some lists of its own.",
        "npcs": {str(k): v for k, v in sorted(npcs.items())},
        # [name, kind] of every item above (Fame = -300 and the like only have a name from the exchanges)
        "items": {str(i): [shop_names.get(i) or f"#{i}", kinds.get(i, "")] for i in sorted(used)},
        "shops": {str(k): v for k, v in sorted(shops.items())},
    }
    target = HERE / "data" / "h5_db.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mains = [n for n in npcs.values() if "of" not in n]
    print(f"{len(npcs)} NPC ids ({len(mains)} monsters, {sum(1 for n in mains if 'spots' in n)} with a place), "
          f"{sum(len(n.get('drop', ())) for n in mains)} drops, {sum(len(n.get('spoil', ())) for n in mains)} spoils, "
          f"{len(used)} items, {len(shops)} items with exchanges -> {target} ({target.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
