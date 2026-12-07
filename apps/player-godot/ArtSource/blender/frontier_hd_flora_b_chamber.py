"""根庭苔庭半埋根室（活屋）两种变体：flora-root-chamber（约 9 米低穹）与 flora-root-chamber-b（约 6.5 米高穹 + 侧生双瓣）。

核心职责：用 frontier_hd_flora_b_dome 的根穹构件拼出一间“长出来”的屋：成对扭转的拱根汇入顶部发光呼吸口、根间鼓起苔垫、
          两三扇奶油色膜窗、编根卵形门廊与半拉膜帘、下沉地坪；外侧层孔菌台阶盘上侧翼直到呼吸口、门边根凳、
          北侧披挂苔舌（苔须）、背后一束编根导管扎入根网、少量发光根结与小菌簇。
交互契约：root_chamber() / root_chamber_b() 返回 kit_hd.finish_hd 的 (对象, 附件)；对象名 bld.<key>；
          槽 bark=活根（暖琥珀棕）、moss=苔壳、membrane=菌膜/层孔菌（奶油赭）、glow=菌光（role bio-glow）；
          挂点 socket.door（门廊外地面）、socket.spore.0（呼吸口上方）、socket.seat.0（根凳座面）、socket.work.0（台阶脚下）。
约束与禁忌：正面朝 −Y；壳底与地坪埋深 ≤ 1.0；占地 ≤ 12×12 / 9×9；不出现石、木板、金属与直墙；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Vector

import frontier_hd_flora_b_dome as dm
import frontier_hd_flora_b_kit as fk
import frontier_kit as ft
import kit_hd as hd
from frontier_kit import UP, Piece

TAU = 2 * math.pi


def _t_at(d: dm.Dome, z: float) -> float:
    s = max(-1.0, min(1.0, (z - d.base) / (d.height - d.base)))
    return math.asin(s) / d.phi_top


def steps(p: Piece, d: dm.Dome, slot: str, crust: str, gap: int, heights, zig: float = 0.09, width: float = 1.05,
          depth: float = 0.72, segments: int = 10):
    """层孔菌台阶：在拱根间隙 gap 内自下而上之字排开，台面水平外挑（深色硬壳盖面 + 奶油色生长边）；返回最低一级的贴附点与外法线。"""
    first = None
    for i, z in enumerate(heights):
        t = _t_at(d, z)
        a = d.gap_center(gap, t) + zig * (1 if i % 2 else -1)
        at = d.at(a, t, 0.0)
        n = d.normal(a, t * d.phi_top)
        fk.shelf(p, at, math.atan2(n.y, n.x), width - 0.05 * i, depth, 0.26, slot, seed=i * 1.7, segments=segments, embed=0.3,
                 crust=crust)
        if first is None:
            first = (at, fk.horiz(n))
    return first


def bench(p: Piece, center, yaw: float, bark: str, moss: str, rng: random.Random, length: float = 1.9):
    """根凳：一根压扁的横根作座面（微弯），两端各一道根腿弯入土中，背后一根矮根作靠；返回座面挂点。"""
    c = Vector(center)
    t = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    back = Vector((-t.y, t.x, 0.0))
    seat = ft.curve([c + t * (length * (i / 4 - 0.5)) + back * 0.12 * math.sin(math.pi * i / 4) + UP * 0.46 for i in range(5)], 3)
    n = len(seat)
    ft.sweep(p, seat, [(0.11, 0.26 * (0.55 + 0.45 * math.sin(math.pi * i / (n - 1)) ** 0.5)) for i in range(n)], bark, 8,
             normal_hint=UP)
    for s in (-1, 1):
        end = c + t * (s * length * 0.42) + UP * 0.42
        ft.root(p, [end, end + t * s * 0.25 - UP * 0.2, end + t * s * 0.42 - UP * 0.5 - back * 0.1, end + t * s * 0.6 - UP * 0.8], 0.14,
                0.07, bark, 3, 7, rng, 0.05)
    ft.root(p, [c - t * 1.1 + back * 0.35 - UP * 0.3, c - t * 0.5 + back * 0.42 + UP * 0.7, c + t * 0.4 + back * 0.4 + UP * 0.85,
                c + t * 1.0 + back * 0.36 + UP * 0.6], 0.12, 0.07, bark, 3, 7, rng, 0.05)
    fk.cushion(p, c - t * length * 0.38 + UP * 0.5, 0.3, 0.22, 0.12, moss, rng, yaw=yaw, segments=8, sink=0.04)
    return c + UP * 0.56


def beard(p: Piece, d: dm.Dome, moss: str, rng: random.Random, gaps, t_top=(0.45, 0.62), count: int = 2):
    """北侧苔须：沿根间隙自上而下披挂的苔舌，上窄下宽、末端贴地。"""
    for k in gaps:
        for j in range(count):
            off = (j - (count - 1) / 2) * 0.16
            top = rng.uniform(*t_top)
            seed = rng.uniform(0, 6)
            path = []
            for i in range(9):
                t = top - (top - 0.1) * i / 8
                a = d.gap_center(k, t) + off + 0.05 * math.sin(t * 9 + seed)
                path.append(d.at(a, t, 0.05))
            fk.tongue(p, path, 0.16, rng.uniform(0.45, 0.65), 0.07, moss, d.normal(d.gap_center(k, top), top * d.phi_top))


def conduit(p: Piece, d: dm.Dome, a: float, bark: str, glow: str, rng: random.Random, reach: float = 1.5):
    """根网导管：三股编根自壳脚伸出、整齐成束地扎入地下（通往根网），带两颗发光根结。"""
    p0 = d.at(a, 0.24, -0.35)
    n = fk.horiz(d.normal(a, 0.24 * d.phi_top))
    ctrl = [p0, p0 + n * reach * 0.45 + UP * 0.1, p0 + n * reach * 0.8 - UP * p0.z * 0.5, Vector((p0.x, p0.y, -0.55)) + n * reach]
    ft.braid(p, ctrl, bark, 3, 0.12, 0.15, 2.2, 3, 6)
    path = ft.curve(ctrl, 3)
    for i in (3, 6):
        fk.node(p, path[i] + UP * 0.22, UP, 0.13, glow)


def rib_nodes(p: Piece, d: dm.Dome, glow: str, picks, r0: float = 0.48, r1: float = 0.24, flat: float = 0.6):
    """拱根外侧的发光根结（少量）。"""
    for k, t in picks:
        a = d.rib_angle(k, t)
        r = (r0 + (r1 - r0) * t) * flat
        fk.node(p, d.at(a, t, r * 0.45 + r * 0.92, cushion=False), d.normal(a, t * d.phi_top), 0.15, glow)


def _ground(d: dm.Dome, a: float, extra: float) -> Vector:
    r = d.ellipse(a) + extra
    return Vector((d.cx + math.cos(a) * r, d.cy + math.sin(a) * r, 0.0))


def root_chamber():
    """约 9 米低穹根室：八根成对扭转拱根、三扇膜窗、门廊、六级层孔菌台阶、根凳、北侧苔须、根网导管。"""
    asset = "flora-root-chamber"
    mats = fk.materials(asset, "bark", "moss", "membrane", "glow")
    bark, moss, memb, glow = mats["bark"], mats["moss"], mats["membrane"], mats["glow"]
    p = fk.piece(asset, mats)
    rng = random.Random(8121)
    d = dm.Dome(0.0, 0.1, 4.3, 4.35, 4.15, vent=0.8, ribs=8, twist=0.42, seed=0.7, lean=(0.2, 0.35), cushion=0.22)
    st = {}
    _, skip, door = dm.porch(p, d, mats, rng, scale=1.0, curtain_side=-1, hood_ribs=1)
    fk.tally(p, "porch", st)
    dm.shell(p, d, moss, rows=12, cols=52, skip=skip, start=-math.pi / 2 + math.pi / 52)
    fk.tally(p, "shell", st)
    rib_list = dm.ribs(p, d, bark, rng, segments=8, crown=1.25)
    fk.tally(p, "ribs", st)
    for k in (3, 4):
        dm.sleeve(p, d, rib_list[k], moss, rng)
    fk.tally(p, "moss", st)
    spore = dm.vent(p, d, bark, glow, rng)
    for k, t0, t1 in ((0, 0.12, 0.5), (2, 0.16, 0.52)):
        dm.membrane(p, d, memb, bark, k, t0, t1)
    fk.tally(p, "vent+membranes", st)
    low, out = steps(p, d, memb, bark, 5, (0.45, 1.0, 1.55, 2.1, 2.6, 3.05))
    fk.tally(p, "steps", st)
    seat = bench(p, _ground(d, -0.72, 1.05), -0.72 + math.pi / 2, bark, moss, rng)
    fk.tally(p, "bench", st)
    conduit(p, d, 0.0, bark, glow, rng)
    rib_nodes(p, d, glow, ((1, 0.33), (4, 0.3), (6, 0.36)))
    for a, extra, rx, ry, h in ((1.6, 0.4, 0.9, 0.6, 0.35), (2.3, 0.3, 0.7, 0.5, 0.3), (0.6, 0.35, 0.6, 0.45, 0.28),
                                (-2.6, 0.45, 0.55, 0.4, 0.25)):
        fk.cushion(p, _ground(d, a, extra), rx, ry, h, moss, rng, yaw=a)
    for a, extra in ((-1.95, 0.75), (2.75, 0.6)):
        fk.toadstools(p, _ground(d, a, extra), memb, rng, 3)
    fk.tally(p, "rest", st)
    work = Vector((low.x, low.y, 0.0)) + out * 0.9
    p.socket("socket.door", door)
    p.socket("socket.spore.0", spore)
    p.socket("socket.seat.0", seat)
    p.socket("socket.work.0", (work.x, work.y, 0.0))
    return hd.finish_hd(p, ground_z=-0.3, rust_height=1.2)


def root_chamber_b():
    """约 6.5 米高穹根室：七根拱根的蜂巢形主穹 + 右后侧生的小瓣（自带小呼吸口），门廊、台阶、根凳与苔须。"""
    asset = "flora-root-chamber-b"
    mats = fk.materials(asset, "bark", "moss", "membrane", "glow")
    bark, moss, memb, glow = mats["bark"], mats["moss"], mats["membrane"], mats["glow"]
    p = fk.piece(asset, mats)
    rng = random.Random(8122)
    main = dm.Dome(-0.75, -0.25, 2.9, 3.0, 5.7, vent=0.55, ribs=7, rib0=-math.pi / 2 + math.pi / 7, twist=0.5, fullness=0.72,
                   seed=2.1, lean=(-0.1, 0.25), cushion=0.18)
    lobe = dm.Dome(1.7, 0.75, 1.9, 1.8, 3.5, vent=0.3, ribs=5, rib0=0.3, twist=0.35, fullness=0.85, seed=4.0, lean=(0.15, 0.1),
                   cushion=0.14)
    st = {}
    _, skip, door = dm.porch(p, main, mats, rng, scale=0.95, curtain_side=1, hood_ribs=1, braid_samples=3)
    fk.tally(p, "porch", st)
    dm.shell(p, main, moss, rows=10, cols=40, skip=skip, start=-math.pi / 2 + math.pi / 40)
    to_main = math.atan2(main.cy - lobe.cy, main.cx - lobe.cx)
    hidden = tuple(k for k in range(lobe.ribs) if abs(dm_wrap(lobe.rib_angle(k, 0.2) - to_main)) < 0.9)
    dm.shell(p, lobe, moss, rows=7, cols=24)
    fk.tally(p, "shells", st)
    main_ribs = dm.ribs(p, main, bark, rng, r0=0.38, r1=0.2, segments=7, samples=2, crown=1.15, double_feet=False,
                        reach=(0.8, 1.1), companions=(0,))
    dm.ribs(p, lobe, bark, rng, r0=0.3, r1=0.16, segments=6, samples=2, crown=0.3, reach=(0.5, 0.7), skip_feet=hidden,
            companions=(), double_feet=False)
    fk.tally(p, "ribs", st)
    spore = dm.vent(p, main, bark, glow, rng, collar=0.19, count=18)
    dm.vent(p, lobe, bark, glow, rng, collar=0.13, count=14)
    for d, k, t0, t1 in ((main, 0, 0.16, 0.46), (lobe, 4, 0.18, 0.5)):
        dm.membrane(p, d, memb, bark, k, t0, t1, rows=5, cols=4)
    fk.tally(p, "vents+membranes", st)
    low, out = steps(p, main, memb, bark, 4, (0.55, 1.25, 1.95, 2.65), width=0.95, depth=0.66, segments=8)
    seat = bench(p, _ground(main, -0.62, 0.95), -0.62 + math.pi / 2, bark, moss, rng, length=1.7)
    fk.tally(p, "steps+bench", st)
    dm.sleeve(p, main, main_ribs[2], moss, rng, strands=4)
    rib_nodes(p, main, glow, ((1, 0.35), (4, 0.3)), 0.38, 0.2)
    for at, rx, ry, h in (((-3.2, 1.6, 0.0), 0.7, 0.5, 0.3), ((0.4, 3.4, 0.0), 0.8, 0.5, 0.3), ((3.5, -0.4, 0.0), 0.5, 0.4, 0.25)):
        fk.cushion(p, at, rx, ry, h, moss, rng)
    fk.tally(p, "rest", st)
    work = Vector((low.x, low.y, 0.0)) + out * 0.85
    p.socket("socket.door", door)
    p.socket("socket.spore.0", spore)
    p.socket("socket.seat.0", seat)
    p.socket("socket.work.0", (work.x, work.y, 0.0))
    return hd.finish_hd(p, ground_z=-0.3, rust_height=1.2)


def dm_wrap(a: float) -> float:
    return (a + math.pi) % TAU - math.pi
