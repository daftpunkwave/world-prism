"""边环/外环小型建筑：猎棚（车库与水站见 buildings_works2_utility.py）。

核心职责：猎棚 = 交错出头的原木小屋（门、窗与木百叶、原木山墙）+ 前檐延伸的木板门廊（廊柱、门边油灯）+ 灰泥抹面石烟囱
          + 屋脊前端的鹿头骨与鹿角 + 东侧两架兽皮晾架（绳绑撑开的兽皮、架顶小头骨）+ 熏肉三脚架与火塘 + 西墙柴垛与劈柴墩
          + 门前木雪橇（捆着的皮卷）+ 狗窝。
交互契约：hunting_hut() 返回 (对象, extra)；材质 wall(原木)/roof(木板)/trim(皮革)/bone(骨与灰泥) 四槽；
          socket.smoke.chimney / socket.smoke.fire 为烟囱与火塘烟挂点；门灯灯罩写 Mask.B=1。
约束与禁忌：占地 6.5 × 6.5 米内；不写可读文字；兽皮与骨饰不做血腥细节。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_works2_kit as bk
import dressing_kit as dk
import frontier_kit as ft
from buildings_works2_kit import done, materials, pane, piece
from frontier_kit import UP, Piece

# ---------------------------------------------------------------------------
# 猎棚
# ---------------------------------------------------------------------------

HX0, HX1, HY0, HY1 = -2.4, 1.0, -0.75, 2.45  # 原木中心线
HCX = (HX0 + HX1) / 2
LOG, COURSE, PITCH = 0.15, 0.27, math.radians(40)
ROOF_BASE = 2.75  # 墙顶处屋面底标高


def _roof_z(x: float) -> float:
    return ROOF_BASE + ((HX1 - HX0) / 2 - abs(x - HCX)) * math.tan(PITCH)


def _log_run(p: Piece, a, b, z: float, slot: str, rng: random.Random, gaps=(), ext: float = 0.24) -> None:
    a, b = Vector((a[0], a[1], 0.0)), Vector((b[0], b[1], 0.0))
    d = (b - a).normalized()
    length = (b - a).length
    cuts = [(-ext - rng.uniform(0, 0.06),) * 2] + sorted(gaps) + [(length + ext + rng.uniform(0, 0.06),) * 2]
    for (_, e0), (s1, _) in zip(cuts[:-1], cuts[1:]):
        if s1 - e0 > 0.15:
            ft.tube(p, a + d * e0 + UP * z, a + d * s1 + UP * z, LOG * rng.uniform(0.9, 1.05), slot, 9)


PELT = ((0.0, 1.0), (0.1, 0.84), (0.32, 0.66), (0.55, 0.74), (0.76, 0.98), (0.88, 0.52), (1.0, 0.26))


def _hide(p: Piece, origin, width: float, height: float, slot: str, rng: random.Random, facing=-1.0) -> list:
    """撑开的兽皮：外轮廓按兽皮剪影（后腿宽、腰收、前腿宽、颈窄）逐行收放，中间微凹；返回外缘点供绑绳。"""
    o = Vector(origin)
    rows, cols = 7, 6
    grid = []
    for r in range(rows):
        v = r / (rows - 1)
        k = next(w0 + (w1 - w0) * (v - v0) / (v1 - v0) for (v0, w0), (v1, w1) in zip(PELT[:-1], PELT[1:]) if v0 <= v <= v1)
        row = []
        for c in range(cols):
            u = c / (cols - 1) - 0.5
            edge = abs(u) > 0.45
            row.append(o + Vector((u * width * k + (rng.uniform(-0.04, 0.04) if edge else 0.0),
                                   facing * 0.07 * math.sin(math.pi * v) * math.cos(math.pi * u), v * height + rng.uniform(-0.02, 0.02))))
        grid.append(row)
    ft.panel(p, grid, 0.015, slot, soft=True)
    return [grid[0][0], grid[0][cols - 1], grid[rows - 2][0], grid[rows - 2][cols - 1], grid[2][0], grid[2][cols - 1], grid[rows - 1][2]]


def _antlers(p: Piece, skull: Vector, bone: str, rng: random.Random, scale: float = 1.0) -> None:
    ft.boulder(p, skull, (0.1 * scale, 0.2 * scale, 0.09 * scale), bone, rng, 18, 0.08)
    for s in (-1, 1):
        beam = [skull + Vector((s * 0.06, 0.05, 0.06)) * scale, skull + Vector((s * 0.3, 0.02, 0.26)) * scale,
                skull + Vector((s * 0.52, 0.12, 0.5)) * scale, skull + Vector((s * 0.6, 0.3, 0.8)) * scale]
        path = ft.root(p, beam, 0.035 * scale, 0.012 * scale, bone, 3, 5)
        for k, idx in enumerate((3, 5, 7)):
            q = path[min(idx, len(path) - 1)]
            ft.root(p, [q, q + Vector((s * 0.05, -0.12, 0.18 + 0.04 * k)) * scale], 0.018 * scale, 0.006 * scale, bone, 2, 4)


def hunting_hut():
    """猎棚：原木小屋 + 门廊 + 石烟囱 + 鹿角 + 兽皮晾架 + 熏肉架与火塘 + 柴垛 + 雪橇 + 狗窝。"""
    asset = "hunting-hut"
    names = materials(asset, [("wall", ("trim.nature.bark", (0.5, 0.44, 0.37), 1.0)),
                              ("roof", ("trim.wood.planks", (0.5, 0.45, 0.39), 1.2)),
                              ("trim", ("trim.fabric.leather", (0.56, 0.42, 0.3), 1.0)),
                              ("bone", ("trim.architecture.plaster", (0.8, 0.76, 0.68), 1.0))])
    log, wood, hide, bone = names
    p = piece(asset, names)
    rng = random.Random(8404)
    door = (HCX - HX0 - 0.45, HCX - HX0 + 0.45, 0.0, 1.95)
    win_f = (HCX - HX0 + 1.0, HCX - HX0 + 1.6, 0.95, 1.55)
    win_e = (1.25, 1.95, 0.9, 1.5)
    for k in range(9):
        z = LOG + k * COURSE
        for y, gaps in ((HY0, (door, win_f)), (HY1, ())):
            cut = [(g[0], g[1]) for g in gaps if g[2] - 0.1 < z < g[3] + 0.05]
            _log_run(p, (HX0, y), (HX1, y), z, log, rng, cut)
        for x, gaps in ((HX1, (win_e,)), (HX0, ())):
            cut = [(g[0], g[1]) for g in gaps if g[2] - 0.1 < z + COURSE / 2 < g[3] + 0.05]
            _log_run(p, (x, HY0), (x, HY1), z + COURSE / 2, log, rng, cut)
    top = LOG + 8 * COURSE + COURSE / 2
    for j in range(5):
        z = top + 0.12 + j * COURSE
        w = (HX1 - HX0) / 2 * (1 - (z + LOG - ROOF_BASE + 0.1) / ((HX1 - HX0) / 2 * math.tan(PITCH)))
        for y in (HY0, HY1):
            if w > 0.2:
                ft.tube(p, (HCX - w, y, z), (HCX + w, y, z), LOG * 0.95, log, 9)
    # 门、门框、皮铰链；窗框、玻璃与百叶。
    m = dk.basis((HX0, HY0 - 0.02, 0.0), (1, 0, 0))
    for c in (door[0], door[1]):
        dk.slab(p, m, c - 0.06, c + 0.06, 0.0, 2.02, 2.02, 0.32, wood, y0=0.16)
    dk.slab(p, m, door[0] - 0.12, door[1] + 0.12, 1.95, 2.1, 2.1, 0.32, wood, y0=0.16)
    for i in range(4):
        dk.slab(p, m, door[0] + 0.02 + i * 0.215, door[0] + 0.225 + i * 0.215, 0.05, 1.93, 1.93, 0.05, wood, y0=0.02)
    for z in (0.4, 1.55):
        dk.slab(p, m, door[0] + 0.05, door[1] - 0.05, z, z + 0.12, z + 0.12, 0.03, wood, y0=0.05)
        dk.slab(p, m, door[0] - 0.02, door[0] + 0.2, z + 0.02, z + 0.1, z + 0.1, 0.02, hide, y0=0.07)
    for g, base, along in ((win_f, (HX0, HY0 - 0.02, 0.0), (1, 0, 0)), (win_e, (HX1 + 0.02, HY0, 0.0), (0, 1, 0))):
        wm = dk.basis(base, along)
        c0, c1, z0, z1 = g
        for c in (c0, c1):
            dk.slab(p, wm, c - 0.05, c + 0.05, z0 - 0.05, z1 + 0.05, z1 + 0.05, 0.3, wood, y0=0.15)
        dk.slab(p, wm, c0 - 0.08, c1 + 0.08, z0 - 0.1, z0, z0, 0.36, wood, y0=0.2)
        dk.slab(p, wm, c0 - 0.08, c1 + 0.08, z1, z1 + 0.1, z1 + 0.1, 0.32, wood, y0=0.16)
        pane(p, wm @ Matrix.Translation(((c0 + c1) / 2, -0.05, (z0 + z1) / 2)), (c1 - c0, 0.02, z1 - z0), wood)
        dk.slab(p, wm, (c0 + c1) / 2 - 0.02, (c0 + c1) / 2 + 0.02, z0, z1, z1, 0.06, wood, y0=-0.02)
        for s, c in ((-1, c0), (1, c1)):
            hinge = wm @ Vector((c + s * 0.02, 0.2, z0))
            u = (wm.to_3x3() @ Vector((s * 0.6, 0.8, 0))).normalized()
            dk.block(p, dk.frame3(hinge + u * (c1 - c0) / 4 + UP * (z1 - z0) / 2, u, UP), ((c1 - c0) / 2, z1 - z0, 0.035), wood)
    # 屋面：檩条（原木）、顺坡木板、屋脊压板、封檐板；门廊柱与横梁、木板廊台。
    yf, yb = HY0 - 1.15, HY1 + 0.1
    for dx in (0.0, -0.85, 0.85, -1.7, 1.7):
        ft.tube(p, (HCX + dx, yf, _roof_z(HCX + dx) - 0.1), (HCX + dx, yb, _roof_z(HCX + dx) - 0.1), 0.1 if dx else 0.12, log, 8)
    over = 0.45
    for s in (-1, 1):
        n = 16
        for i in range(n):
            y = yf + (yb - yf) * (i + 0.5) / n
            run = (HX1 - HX0) / 2 + over + rng.uniform(-0.06, 0.04)
            mid = Vector((HCX + s * run / 2, y, (_roof_z(HCX) + _roof_z(HCX + s * run)) / 2 + 0.03 + rng.uniform(0, 0.012)))
            dk.block(p, dk.frame3(mid, (s, 0, -math.tan(PITCH)), (0, 1, 0)), (run / math.cos(PITCH) + 0.02, (yb - yf) / n - 0.015, 0.035), wood)
        dk.plank(p, (HCX + s * 0.11, (yf + yb) / 2, _roof_z(HCX) + 0.1), (0.26, yb - yf + 0.1, 0.03), wood, 0.0, s * PITCH)
        for y in (yf - 0.03, yb + 0.03):
            run = (HX1 - HX0) / 2 + over
            mid = Vector((HCX + s * run / 2, y, (_roof_z(HCX) + _roof_z(HCX + s * run)) / 2 + 0.0))
            dk.block(p, dk.frame3(mid, (s, 0, -math.tan(PITCH)), (0, 1, 0)), (run / math.cos(PITCH), 0.04, 0.2), wood)
    for dx in (-1.25, 1.25):
        ft.tube(p, (HCX + dx, HY0 - 0.95, 0.0), (HCX + dx, HY0 - 0.95, _roof_z(HCX + dx) - 0.02), 0.1, log, 8)
    ft.tube(p, (HCX - 1.55, HY0 - 0.95, 2.66), (HCX + 1.55, HY0 - 0.95, 2.66), 0.1, log, 8)
    for i in range(7):
        dk.plank(p, (HCX, HY0 - 0.2 - i * 0.135, 0.2), (3.1, 0.125, 0.05), wood, rng.uniform(-0.01, 0.01))
    for x in (HCX - 1.2, HCX + 1.2):
        ft.tube(p, (x, HY0 + 0.1, 0.1), (x, HY0 - 1.15, 0.1), 0.08, log, 7)
    dk.plank(p, (HCX, HY0 - 1.15, 0.08), (1.2, 0.3, 0.1), wood)
    bk.glassy(p, lambda: ft.lathe(p, [(0.0, 0.0), (0.07, 0.0), (0.08, 0.12), (0.06, 0.2), (0.0, 0.2)], wood, 8,
                                  (HCX + 0.75, HY0 - 0.3, 1.85)))
    ft.lathe(p, [(0.0, 0.2), (0.1, 0.2), (0.04, 0.28), (0.0, 0.3)], wood, 8, (HCX + 0.75, HY0 - 0.3, 1.85), soft=False)
    ft.tube(p, (HCX + 0.75, HY0 - 0.3, 2.15), (HCX + 0.75, HY0 - 0.05, 2.35), 0.015, hide, 4)
    # 灰泥抹面石烟囱（后山墙外）、鹿头骨与鹿角（屋脊前端）。
    cx, cy = HCX + 0.75, HY1 + 0.45
    dk.frustum(p, (cx, cy), (0.95, 0.6), (0.8, 0.52), -0.05, 1.9, bone)
    dk.frustum(p, (cx, cy), (0.8, 0.52), (0.6, 0.46), 1.9, 2.5, bone)
    dk.frustum(p, (cx, cy), (0.6, 0.46), (0.56, 0.44), 2.5, 4.55, bone)
    dk.plank(p, (cx, cy, 4.6), (0.68, 0.54, 0.1), bone)
    for z, w, d in ((1.9, 0.86, 0.58), (2.5, 0.66, 0.52), (3.6, 0.62, 0.5)):
        dk.plank(p, (cx, cy, z), (w, d, 0.05), bone)
    ft.lathe(p, [(0.0, 0.0), (0.12, 0.0), (0.1, 0.25), (0.13, 0.3), (0.0, 0.3)], bone, 8, (cx, cy, 4.65), soft=False)
    p.soot_points.append((cx, cy, 4.9))
    p.socket("socket.smoke.chimney", (cx, cy, 5.05))
    _antlers(p, Vector((HCX, yf - 0.12, _roof_z(HCX) + 0.02)), bone, rng)
    # 兽皮晾架两架（绳绑撑开），架顶小头骨。
    for ry, w, h in ((-0.1, 1.15, 1.35), (1.55, 0.95, 1.15)):
        x0, x1 = 1.62, 3.08
        for x in (x0, x1):
            ft.tube(p, (x, ry, -0.2), (x + rng.uniform(-0.03, 0.03), ry, 2.15), 0.06, log, 7)
        for z in (0.35, 1.95):
            ft.tube(p, (x0 - 0.12, ry, z), (x1 + 0.12, ry, z), 0.045, log, 6)
        edge = _hide(p, ((x0 + x1) / 2, ry - 0.02, 0.5), w, h, hide, rng)
        targets = [Vector((x0, ry, 0.4)), Vector((x1, ry, 0.4)), Vector((x0, ry, 1.9)), Vector((x1, ry, 1.9)), Vector((x0, ry, 0.95)),
                   Vector((x1, ry, 0.95)), Vector(((x0 + x1) / 2, ry, 1.95))]
        for q, t in zip(edge, targets):
            ft.tube(p, q, t, 0.008, hide, 4)
        ft.boulder(p, (x0, ry, 2.22), (0.07, 0.12, 0.07), bone, rng, 14, 0.1)
    # 熏肉架与火塘。
    fx, fy = 2.3, -2.15
    for x in (1.65, 2.95):
        for sy in (-1, 1):
            ft.tube(p, (x, fy + sy * 0.55, 0.0), (x, fy, 1.85), 0.04, log, 6)
    ft.tube(p, (1.5, fy, 1.78), (3.1, fy, 1.78), 0.035, log, 6)
    for i in range(6):
        ft.strip(p, (1.85 + i * 0.18, fy, 1.74), rng.uniform(0.3, 0.55), 0.07, hide, rng, (0.0, 0.3), 0.012, 4)
    for k in range(9):
        a = 2 * math.pi * k / 9
        ft.stone(p, (fx + math.cos(a) * 0.42, fy + math.sin(a) * 0.42, 0.06), (0.2, 0.16, 0.14), bone, rng, a, 0.1, 0.1, 0.3, 0.06)
    for a in (0.3, 1.4, 2.5):
        ft.tube(p, (fx - math.cos(a) * 0.32, fy - math.sin(a) * 0.32, 0.05), (fx + math.cos(a) * 0.32, fy + math.sin(a) * 0.32, 0.12),
                0.04, log, 6)
    p.soot_points.append((fx, fy, 1.6))
    p.socket("socket.smoke.fire", (fx, fy, 0.4))
    # 西墙柴垛、劈柴墩。
    dk.log_stack(p, (HX0 - 0.55, 1.0, 0.0), math.pi / 2, 0.42, 6, 12, 0.085, log, rng)
    dk.plank(p, (HX0 - 0.55, 1.0, 1.05), (0.5, 2.2, 0.03), wood, 0.0, 0.08)
    ft.tube(p, (HX0 - 0.55, -1.75, 0.0), (HX0 - 0.55, -1.75, 0.45), 0.24, log, 10)
    ft.tube(p, (HX0 - 0.7, -1.75, 0.5), (HX0 - 0.35, -1.75, 0.5), 0.07, log, 6)
    # 木雪橇（捆着皮卷）。
    sled = Vector((-1.6, -2.55, 0.0))
    for sy in (-0.3, 0.3):
        ft.sweep(p, ft.curve([sled + Vector((-1.0, sy, 0.03)), sled + Vector((0.8, sy, 0.03)), sled + Vector((1.1, sy, 0.18)),
                              sled + Vector((1.15, sy, 0.42))], 3), (0.025, 0.035), wood, 4, profile=[(1, 1), (-1, 1), (-1, -1), (1, -1)],
                 normal_hint=UP)
        for x in (-0.8, -0.2, 0.4):
            ft.tube(p, sled + Vector((x, sy, 0.05)), sled + Vector((x, sy, 0.28)), 0.02, wood, 4)
        ft.tube(p, sled + Vector((-0.95, sy, 0.3)), sled + Vector((0.95, sy, 0.3)), 0.02, wood, 4)
    for i in range(7):
        dk.plank(p, sled + Vector((-0.85 + i * 0.27, 0, 0.29)), (0.2, 0.68, 0.025), wood)
    ft.sweep(p, ft.curve([sled + Vector((-0.95, -0.3, 0.3)), sled + Vector((-1.05, -0.25, 0.85)), sled + Vector((-1.05, 0.25, 0.85)),
                          sled + Vector((-0.95, 0.3, 0.3))], 3), 0.02, wood, 5)
    ft.lathe(p, [(0.0, -0.55), (0.2, -0.55), (0.24, -0.4), (0.24, 0.4), (0.2, 0.55), (0.0, 0.55)], hide, 10,
             matrix=dk.axis(sled + Vector((0.0, 0.0, 0.53)), (1, 0, 0)))
    for x in (-0.3, 0.3):
        dk.ring(p, sled + Vector((x, 0, 0.53)), (1, 0, 0), 0.25, 0.012, hide, 10, 3)
    # 狗窝。
    k0 = Vector((2.4, 2.65, 0.0))
    dk.plank(p, k0 + UP * 0.06, (0.95, 1.05, 0.1), wood)
    for sx in (-1, 1):
        dk.plank(p, k0 + Vector((sx * 0.45, 0, 0.4)), (0.04, 1.0, 0.6), wood)
        dk.plank(p, k0 + Vector((sx * 0.22, 0, 0.82)), (0.56, 1.15, 0.03), wood, 0.0, sx * 0.62)
        dk.plank(p, k0 + Vector((sx * 0.32, -0.5, 0.4)), (0.26, 0.04, 0.6), wood)
    dk.plank(p, k0 + Vector((0, 0.5, 0.4)), (0.92, 0.04, 0.6), wood)
    dk.plank(p, k0 + Vector((0, -0.5, 0.78)), (0.92, 0.04, 0.16), wood)
    ft.sweep(p, ft.curve([k0 + Vector((0.2, -0.52, 0.3)), k0 + Vector((0.3, -0.9, 0.05)), Vector((1.6, 2.4, 0.03))], 3), 0.012, hide, 4)
    ft.lathe(p, [(0.0, 0.0), (0.14, 0.0), (0.16, 0.07), (0.13, 0.07), (0.0, 0.04)], bone, 10, (k0.x - 0.3, k0.y - 0.85, 0.0))
    obj, sockets = done(p, rust_height=1.0)
    return obj, {"sockets": sockets,
                 "collision": "box 3.9 × 3.6 × 4.2 m cabin + porch roof, thin boxes for the hide racks, cylinder for the fire ring",
                 "notes": "door and porch face -Y (glTF +Z); antler skull on the front ridge tip; sled in front of the porch"}
