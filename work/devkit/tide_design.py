"""Lingbo: original visual hull, Luna rooms, physical promenades and S-bridge."""

from copy import deepcopy
from collections import defaultdict
import math
import manta_theme as mt
from ray_run import save, read

OUT = mt.BASE.parent
DEST = OUT / "ray-tide"
LUNA = read(mt.BASE / "rayLuna1/fit2/source.json")
OLD = read(mt.SOURCE)["entries"]
Z = read(mt.SOURCE.with_name("zones.json"))["zones"]
XYZ = "xyz"


def clearance(i):
    # The old brass braces intersect the new corridor at shin height.
    if Z[i].endswith("翼根撑梁") and 950 <= OLD[i]["loc"]["z"] < 1075:
        return -128
    return 0


def pos(e):
    return tuple(e["loc"][a] for a in XYZ)


def place(e, pt):
    e["loc"] = dict(zip(XYZ, pt, strict=True))
    return e


def dye(c):
    return [c] * 6 if isinstance(c, int) else list(c) + [0] * (6 - len(c))


def world(s, i):
    e = deepcopy(s["template"]["entries"][i])
    return place(e, [a + b for a, b in zip(pos(e), s["offset"])])


def fmt(n):
    return str(round(n, 5)).rstrip("0").rstrip(".") if n % 1 else str(int(n))


def scaled(e, s):
    flags = e["skinData"]["stringParams"]
    flags[:] = [x for x in flags if not x.startswith("BSE^")]
    if abs(s - 1) > 0.000001:
        assert 0.1 <= s <= 5
        flags.append("BSE^0|0|0|" + fmt(s))
    return e


def factor(e):
    return next(
        (
            float(s.split("|")[-1])
            for s in e["skinData"]["stringParams"]
            if s.startswith("BSE^")
        ),
        1.0,
    )


def prototype(tag, cid, n):
    for src in LUNA:
        for e in src["template"]["entries"]:
            if (
                tag in e["structure"]
                and e["skinVariant"] == cid
                and ("VRT^" + str(n)) in e["skinData"]["stringParams"]
            ):
                return deepcopy(e)
    raise KeyError((tag, cid, n))


class Design:
    def __init__(self):
        self.hub = deepcopy(LUNA[0])
        self.tail = deepcopy(LUNA[3])
        self.tail["template"]["entries"] = []
        self.tail["zones"] = []
        for s, n in zip([self.hub, self.tail], ["海冠双翼", "曲桥迎宾"]):
            s["template"].update(
                name="白鳐 · 凌波 | " + n,
                description="凌波 · 本机统一主题 7301。两锤配套，先主厅再接尾桥。",
                snapOverrides=[],
            )
        self.routes = []
        self.links = []
        self.rooms = []
        self.lights = []
        self.box = prototype("DecorBox_Small", 48119, 96)
        self.neon = {n: prototype("DecorBox_Small", 48119, n) for n in (6, 7, 96)}
        self.bar = prototype("DecorBox_Small", 4120, 35)

    def put(self, s, e, label):
        e = deepcopy(e)
        place(e, [round(a - b, 5) for a, b in zip(pos(e), s["offset"])])
        j = len(s["zones"])
        s["template"]["entries"].append(e)
        s["zones"].append(label)
        return j

    def rigid(self, s, idx, pt, label, *, yaw=0, color=None):
        e = place(world(LUNA[3], idx), pt)
        e["rot"]["yaw"] = yaw
        if color is not None:
            e["colors"] = dye(color)
        return self.put(s, e, label)

    def route(self, name, pts):
        self.routes.append(dict(id=name, points=[[x, y, 950] for x, y in pts]))

    def lamp(self, pt, kind="gold", power=1.0, r=680):
        self.lights.append(dict(zip("xyz", pt), kind=kind, power=power, radius=r))

    def gallery(self, sign):
        src = LUNA[1 if sign < 0 else 2]
        h = self.hub
        name = "西廊" if sign < 0 else "东廊"
        outward = 180 if sign < 0 else 0
        # Keep the three-by-five cabin and its furnishings; the central bay
        # opens onto a small seaward walk with a return at either end.
        for x, y in [
            (1500, 0),
            (1800, 0),
            (1800, -300),
            (1800, 300),
            (1800, -600),
            (1800, 600),
            (1800, 900),
            (1800, 1200),
            (1800, 1500),
        ]:
            self.rigid(h, 0, (sign * x, y, 0), name + " · 暗礁")
        for y in [0, 600, -600, 1500]:
            for z in [200, 500, 800]:
                self.rigid(
                    h, 25, (sign * 1800, y, z), name + " · 支座", color=[57, 113, 123]
                )
        for i, v in enumerate(src["zones"]):
            if "临海木台" in v:
                self.put(h, world(src, i), v)

        def plank(x, y, col):
            e = prototype("Ceiling_Tek", 48115, 36)
            e["colors"] = dye(col)
            e["rot"] = dict(pitch=0, yaw=0, roll=0)
            self.put(h, place(e, (sign * x, y, 950)), name + " · 望海长廊")

        for y in [0, 300, -300, 600, -600]:
            plank(2400, y, 115 if y else 54)
        for y in [-900, 900]:
            for x in [1800, 2100, 2400]:
                plank(x, y, 115 if x != 2100 else 54)
        for y in range(1200, 2101, 300):
            for x in (1800, 2100):
                plank(x, y, 115 if y < 2100 else 54)
                self.rigid(
                    h,
                    94,
                    (sign * (x + (-150 if x == 1800 else 150)), y, 1000),
                    name + " · 伸台边栏",
                    yaw=(180 - outward if x == 1800 else outward),
                )
        for x in (1800, 2100):
            self.rigid(h, 94, (sign * x, 2250, 1000), name + " · 望海栏", yaw=90)
        for x in (1720, 2180):
            self.put(
                h, self.glow(96, (sign * x, 2165, 964), 54, 0.45), name + " · 浪花"
            )
            rose = prototype("DecorBox_Small", 48119, 39)
            rose["rot"] = dict(pitch=90, roll=0, yaw=sign * 90)
            rose["colors"] = dye([0, 7, 6])
            self.put(
                h, scaled(place(rose, (sign * x, 1980, 964)), 0.72), name + " · 海棠"
            )
        self.lamp((1950 * sign, 2060, 1130), "gold", 1.4, 680)
        for i, v in enumerate(src["zones"]):
            e = world(src, i)
            x, y, z = pos(e)
            if "玻璃阁" in v:
                if abs(x) == 2250 and abs(y) < 50:
                    continue
                self.put(h, e, v)
        for y in range(-900, 901, 300):
            self.rigid(h, 94, (sign * 2550, y, 1000), name + " · 外栏", yaw=outward)
        for sy in [-1, 1]:
            for x in [2400] if sy > 0 else [1800, 2100, 2400]:
                self.rigid(
                    h, 94, (sign * x, 1050 * sy, 1000), name + " · 端栏", yaw=90 * sy
                )
            self.rigid(
                h,
                94,
                (sign * 1650, sy * 900, 1000),
                name + " · 回栏",
                yaw=180 - outward,
            )
            for x in [1740, 2460]:
                e = prototype("DecorBox_Small", 3337, 7)
                e["colors"] = dye([54 if x == 1740 else 113, 115, 113])
                self.put(
                    h,
                    scaled(place(e, (sign * x, sy * 978, 964)), 0.66),
                    name + " · 渔灯",
                )
            self.lamp([sign * 2340, sy * 949, 1140], "gold", 1.4)
        for i, v in enumerate(src["zones"]):
            if "观星卧房" in v or "临海茶室" in v:
                self.rooms.append(
                    dict(
                        side=1 if sign < 0 else 2,
                        local=i,
                        host=self.put(h, world(src, i), v),
                    )
                )
        self.route(
            name,
            [
                (sign * x, y)
                for x, y in [
                    (555, 270),
                    (1110, 270),
                    (1270, 0),
                    (2400, 0),
                    (2400, -900),
                    (1790, -900),
                    (2400, -900),
                    (2400, 900),
                    (1950, 900),
                    (1950, 2150),
                ]
            ],
        )

    def mount(self, s, pt, ids, label, layer="original", host=None, items=None):
        if host is None:
            e = place(deepcopy(self.box), pt)
            e["rot"] = dict(pitch=90, yaw=0, roll=0)
            src = OLD[ids[0]] if items is None else items[0]
            e["colors"] = dye(src["colors"])
            scale = (
                max(factor(OLD[i]) for i in ids)
                if items is None
                else max(factor(i) for i in items)
            )
            host = self.put(s, scaled(e, scale), label)
        self.links.append(
            dict(
                side=int(s is self.tail),
                local=host,
                sourceIds=ids,
                zone=label,
                layer=layer,
                items=items,
            )
        )

    def glow(self, n, pt, col, size, yaw=0, pitch=90, roll=0):
        e = deepcopy(self.bar if n == 35 else self.neon[n])
        place(e, [round(v, 5) for v in pt])
        e.update(
            colors=dye(col),
            rot=dict(yaw=round(yaw, 5), pitch=round(pitch, 5), roll=round(roll, 5)),
        )
        return scaled(e, size)

    def line(self, a, b, col):
        dx, dy, dz = [q - p for p, q in zip(a, b)]
        return self.glow(
            35,
            [(p + q) / 2 for p, q in zip(a, b)],
            col,
            (math.dist(a, b) + 6) / 156.016,
            math.degrees(math.atan2(dy, dx)),
            90 + math.degrees(math.atan2(dz, math.hypot(dx, dy))),
        )

    def wing(self, sign):
        label = "左翼" if sign < 0 else "右翼"
        ids = [i for i, v in enumerate(Z) if v.startswith(label + " ·")]
        assert len(ids) == 320
        groups = defaultdict(list)
        for i in ids:
            e = OLD[i]
            groups[
                tuple(e["colors"]), e["structure"], e["skinVariant"], clearance(i)
            ].append(i)
        packs = []
        for ix in groups.values():
            ix.sort(key=lambda i: abs(pos(OLD[i])[0]))
            for j in range(0, len(ix), 9):
                packs.append(ix[j : j + 9])

        def slot(i):
            assert i < 65
            return (sign * (1200 + 100 - (i % 5) * 50), -390 + i // 5 * 65, 1564)

        for j, b in enumerate(packs):
            self.mount(self.hub, slot(j), b, Z[b[0]])
        # Each animated-looking sweep follows the original rim, with a line of
        # tiny luminous sky marks just inside it and a gold guide at the tip.
        byX = defaultdict(list)
        for i in ids:
            if Z[i].endswith("双层金边"):
                byX[pos(OLD[i])[0]].append(pos(OLD[i]))
        accents = defaultdict(list)
        for face in (1, -1):
            pts = []
            for x, coords in sorted(byX.items(), key=lambda pair: abs(pair[0])):
                _, y, z = max(coords, key=lambda p: p[1] * face)
                pts.append((x, y - 46 * face, z + 36))
            for j, (a, b) in enumerate(zip(pts, pts[1:])):
                col = 54 if face == 1 else 113
                accents[col].append(self.line(a, b, col))
                x, y, z = a
                if j in (1, 5, 9, 13, 17):
                    self.lamp(
                        (x, y, z + 118), "aqua" if face == 1 else "gold", 1.45, 745
                    )
                yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
                pitch = 90 + math.degrees(
                    math.atan2(b[2] - a[2], math.hypot(b[1] - a[1], b[0] - a[0]))
                )
                if face == 1:
                    accents[123].append(
                        self.glow(
                            7,
                            (x, y - 111, z + 14),
                            123,
                            0.185 + 0.09 * (j % 3),
                            yaw,
                            pitch,
                        )
                    )
                elif j % 2 == 1:
                    accents[113].append(
                        self.glow(6, (x, y + 84, z + 12), 113, 0.21, yaw, pitch)
                    )
            x, y, z = pts[-1]
            for j in range(2):
                accents[54].append(
                    self.glow(
                        6,
                        (x, y - 60 * face, z + 75 + 72 * j),
                        54,
                        0.29 - j * 0.11,
                        90,
                        0,
                    )
                )
        for y in (-584, 0, 584):
            accents[113].append(self.glow(6, (sign * 2380, y, 1300), 113, 0.27))
            self.lamp((sign * 2380, y, 1240), "gold", 1.2, 440)
        for y in range(-900, 900, 300):
            accents[54].append(
                self.line((sign * 2520, y, 974), (sign * 2520, y + 300, 974), 54)
            )
        for y in range(1050, 2250, 300):
            for x in (1680, 2220):
                accents[54].append(
                    self.line((sign * x, y, 974), (sign * x, y + 300, 974), 54)
                )
        j = len(packs)
        for c, els in accents.items():
            for k in range(0, len(els), 8):
                items = els[k : k + 8]
                self.mount(
                    self.hub, slot(j), [], label + " · 流萤光羽", "light", items=items
                )
                j += 1
        print(label, len(packs), j, "anchors")

    def bridge(self):
        s = self.tail
        availability = {
            i for i, n in enumerate(Z) if "听潮尾廊" in n or "栈桥 · 迎宾台" in n
        }
        assert len(availability) == 204

        # Physical construction follows the curve with additional deck squares
        # at changes of lane. The top skin is independently aligned to the arc.
        def original(i, h):
            availability.remove(i)
            s["template"]["entries"][h]["colors"] = dye(OLD[i]["colors"])
            self.mount(s, None, [i], Z[i], host=h)

        def matches(tag):
            return sorted(
                i
                for i in availability
                if OLD[i]["structure"].endswith("/" + tag + "." + tag + "_C")
            )

        def at_y(ids, y):
            return [i for i in ids if round(pos(OLD[i])[1]) == y]

        deck = matches("Ceiling_Tek")
        assert len(deck) == 25
        top = [i for i in deck if "尾廊" in Z[i]]
        route = [(0, -1500), (0, -2100)]
        lanes = {}
        for i in top:
            x, y, _ = pos(OLD[i])
            route.append((x, y))
            lanes[y] = round(x / 300) * 300
        route.extend([(-331, -7200), (-331, -7500), (-331, -7800)])
        self.route("曲桥", route)
        # A contiguous low foundation course gives the original hammer its
        # anchor. Only grounded columns are placed, as in the Luna trial.
        prev = 0
        for y in range(-2400, -8800, -300):
            x = lanes.get(y, -300)
            if prev != x:
                self.rigid(s, 0, (prev, y, 0), "潮下 · 转折基座", color=57)
            self.rigid(s, 0, (x, y, 0), "潮下 · 桥基", color=57)
            prev = x
        for y in range(-2400, -7900, -900):
            x = lanes.get(y, -300)
            for h in (200, 500, 800):
                self.rigid(s, 25, (x, y, h), "潮下 · 细柱", color=[58, 113, 123])
        surfaces = set()

        def plate(x, y):
            assert (x, y) not in surfaces
            surfaces.add((x, y))
            return self.rigid(s, 48, (x, y, 950), "听潮尾廊 · 踏板", color=58)

        for i in sorted(deck, key=lambda i: -OLD[i]["loc"]["y"]):
            x, y, _ = pos(OLD[i])
            original(i, plate(round(x / 300) * 300, y))
        # Use the inset edge panels as skins of the load-bearing extra tiles.
        beams = matches("Beam_Tek")
        for i in top:
            x, y, _ = pos(OLD[i])
            u = lanes[y]
            for q in (-300, 0, 300):
                if q != u and abs(q - x) < 367:
                    bid = min(beams, key=lambda i: math.dist([q, y], pos(OLD[i])[:2]))
                    original(bid, plate(q, y))
                    beams.remove(bid)
        for i in matches("BP_Ramp_Tek"):
            _, y, h = pos(OLD[i])
            original(i, self.rigid(s, 86, (-300, y, h - 10), "栈桥 · 迎宾梯", yaw=90))
        hosts = [
            (x + dx, y + dy, 964)
            for x, y in sorted(surfaces)
            for dx in (-111, 111)
            for dy in (-96, 0, 96)
        ]

        def vacant(y):
            p = min(hosts, key=lambda a: abs(a[1] - y) + abs(a[0]) * 0.17)
            hosts.remove(p)
            return p

        clusters = defaultdict(list)
        for i in sorted(availability):
            e = OLD[i]
            clusters[Z[i], tuple(e["colors"])].append(i)
        for (label, _), ids in clusters.items():
            ids.sort(key=lambda i: -pos(OLD[i])[1])
            for j in range(0, len(ids), 6):
                batch = ids[j : j + 6]
                self.mount(s, vacant(pos(OLD[batch[len(batch) // 2]])[1]), batch, label)
        for i in [
            i
            for i in sorted(availability)
            if Z[i].endswith("珠灯") and OLD[i]["loc"]["z"] > 1500
        ]:
            x, y, h = pos(OLD[i])
            self.lamp((x, y, 1410), "gold", 1.9, 835)
        # Blue running lights illuminate the underside between the rose arches.
        for side in [-1, 1]:
            path = [(x + side * 187, y, 925) for x, y in route[1:-3]]
            for j in range(0, len(path) - 1, 6):
                items = [
                    self.line(a, b, 54)
                    for a, b in zip(path[j : j + 6], path[j + 1 : j + 7])
                ]
                self.mount(
                    s, vacant(path[j][1]), [], "听潮尾廊 · 水线", "light", items=items
                )
        for y in [-3000, -4200, -5400, -6600]:
            self.lamp((lanes[y], y, 854), "aqua", 1.5, 830)

    def build(self):
        for side in [-1, 1]:
            self.gallery(side)
            self.wing(side)
        self.bridge()
        self.lights.extend(
            v
            for v in read(OUT / "ray-luna/lights.json")
            if abs(v["x"]) < 2200 and v["y"] > -2200
        )
        for s in [self.hub, self.tail]:
            s["ids"] = list(range(len(s["zones"])))
        self.tail["template"]["snapOverrides"] = [0]
        save(DEST / "pieces.json", dict(hub=self.hub, tail=self.tail))
        save(DEST / "lights.json", self.lights)
        save(DEST / "walk-paths.json", dict(routes=self.routes))
        save(DEST / "layout.json", dict(links=self.links, rooms=self.rooms))
        print(
            "structures",
            len(self.hub["zones"]),
            len(self.tail["zones"]),
            "interior",
            len(self.rooms),
        )
        assert len(self.rooms) == 56
        assert len({i for h in self.links for i in h["sourceIds"]}) == 844
        return self


if __name__ == "__main__":
    Design().build()
