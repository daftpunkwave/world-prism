"""荒野装点资产：层状花岗岩丘、岩塔、风积雪檐丘、防雪栅后的雪丘与雪面波纹、海冰压力脊。

核心职责：岩丘=按微倾层理逐层收进的岩层，每层沿两组节理切成块体（块间留缝），块体为多环凸包（底宽、腰鼓、顶缘收圆），
          层顶平台积雪垫 + 背风侧雪裙 + 坡脚崩落石；岩塔=两柱叠置的枕状块（超椭球凸包）与倚靠石板、基座大石；
          雪丘 A=新月形主脊（长缓迎风坡、陡背风坡）+ 外挑雪檐 + 次级小脊与浪纹 + 迎风坡脚露头石；
          雪丘 B=半埋的破防雪栅 + 栅后长尾雪丘 + 栅前雪堆 + 顺风雪面波纹（sastrugi）；冰脊=沿脊线互相倚靠的倾斜冰板、
          坡脚碎冰块与填缝雪。
交互契约：返回 (对象, extra)。雪面用 dressing_kit.snowfield（边缘沉入地形 0.06 米，不露边）；冰脊原点在海冰面。
约束与禁忌：只用 env.grayharbor.rock / snow / ice、trim.architecture.stone-block 与木板表面；岩石必须读作天然岩体，不做规则方块。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_kit as ft
from frontier_finish import finish
from frontier_kit import UP, place


def _clip(poly, point, normal):
    """凸多边形保留 (q - point)·normal <= 0 的一侧。"""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        da, db = (a - point).dot(normal), (b - point).dot(normal)
        if da <= 0:
            out.append(a)
        if da * db < 0:
            out.append(a.lerp(b, da / (da - db)))
    return out


def _shrink(poly, gap):
    c = sum(poly, Vector((0.0, 0.0))) / len(poly)
    return [c + (q - c) * max(0.2, 1 - gap / max(0.3, (q - c).length)) for q in poly]


def _ellipse_clip(poly, cx: float, a_pos: float, a_neg: float, b: float, sides: int = 20):
    """把凸多边形裁进非对称椭圆（+x 半轴 a_pos、-x 半轴 a_neg、y 半轴 b）的外切多边形。"""
    for i in range(sides):
        t = 2 * math.pi * (i + 0.5) / sides
        a = a_pos if math.cos(t) > 0 else a_neg
        q = Vector((cx + math.cos(t) * a, math.sin(t) * b))
        n = Vector((math.cos(t) / a, math.sin(t) / b)).normalized()
        poly = _clip(poly, q, n)
        if len(poly) < 3:
            return []
    return poly


def _block(p, poly, z0: float, tops, slot: str, rng: random.Random, matrix: Matrix | None = None, rnd: float = 0.25):
    """节理岩块：底环、腰鼓环、顶缘收圆环与顶面四环（顶面逐顶点高度 tops）+ 各边中点外鼓的凸包；返回 (中心, 平均顶高)。"""
    tops = tops if isinstance(tops, (list, tuple)) else [tops] * len(poly)
    c = sum(poly, Vector((0.0, 0.0))) / len(poly)
    pts = []
    n = len(poly)
    for scale, lift, jit in ((0.9, None, 0.04), (1.0, 0.32, 0.06), (0.97, -rnd, 0.05), (0.84, 0.0, 0.07)):
        for i, q in enumerate(poly):
            top = tops[i]
            z = z0 if lift is None else (z0 + (top - z0) * lift if lift > 0 else top + lift if lift < 0 else top)
            v = c + (q - c) * scale
            pts.append(Vector((v.x + rng.uniform(-jit, jit), v.y + rng.uniform(-jit, jit), z + rng.uniform(-jit, jit))))
            if lift and lift > 0:
                w = c + ((q + poly[(i + 1) % n]) / 2 - c) * 1.05
                pts.append(Vector((w.x, w.y, z0 + ((top + tops[(i + 1) % n]) / 2 - z0) * 0.5)))
    if matrix is not None:
        origin = Vector((c.x, c.y, z0))
        pts = [matrix @ (q - origin) for q in pts]
    ft.hull(p, pts, slot)
    return c, sum(tops) / n


def _snow_pad(p, poly, tops, slot: str, rng: random.Random, depth: float = 0.16):
    tops = tops if isinstance(tops, (list, tuple)) else [tops] * len(poly)
    c = sum(poly, Vector((0.0, 0.0))) / len(poly)
    mean = sum(tops) / len(tops)
    pts = [Vector((c.x + (q.x - c.x) * 0.8, c.y + (q.y - c.y) * 0.8, t - 0.04)) for q, t in zip(poly, tops)]
    pts += [Vector((c.x + (q.x - c.x) * 0.5, c.y + (q.y - c.y) * 0.5, (t + mean) / 2 + depth * rng.uniform(0.7, 1.0)))
            for q, t in zip(poly, tops)]
    pts.append(Vector((c.x, c.y, mean + depth * 1.15)))
    ft.hull(p, pts, slot, soft=True)


def _jointed_dome(p, envelope, bounds, cell: float, ellipse, slot: str, snow: str, rng: random.Random, split: float = 2.6, skip=None):
    """节理穹丘：抖动网格切出平面节理块（裁进椭圆轮廓），块顶随穹面逐顶点起伏；高块再按片状节理分成上下两块并错动。"""
    x0, x1, y0, y1 = bounds
    nx, ny = round((x1 - x0) / cell), round((y1 - y0) / cell)
    grid = [[Vector((x0 + i * cell + (rng.uniform(-0.32, 0.32) * cell if 0 < i < nx else 0.0),
                     y0 + j * cell + (rng.uniform(-0.32, 0.32) * cell if 0 < j < ny else 0.0))) for j in range(ny + 1)] for i in range(nx + 1)]
    blocks = []
    for i in range(nx):
        for j in range(ny):
            if skip is not None and skip(i, j):
                continue
            quad = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
            poly = _ellipse_clip(quad, *ellipse)
            if len(poly) < 3:
                continue
            poly = _shrink(poly, rng.uniform(0.07, 0.15))
            c = sum(poly, Vector((0.0, 0.0))) / len(poly)
            if envelope(c.x, c.y) < 0.3:
                continue
            tops = [max(0.35, envelope(q.x, q.y) * 0.97 + rng.uniform(-0.12, 0.12)) for q in poly]
            if min(tops) > split:
                cut = min(tops) * rng.uniform(0.42, 0.6)
                _block(p, poly, -0.4, cut, slot, rng)
                upper = [q + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12))) for q in _shrink(poly, 0.12)]
                _block(p, upper, cut + 0.05, tops, slot, rng)
            else:
                _block(p, poly, -0.4, tops, slot, rng)
            if max(tops) - min(tops) < 1.4:
                _snow_pad(p, _shrink(poly, 0.1), tops, snow, rng, 0.13)
            blocks.append((poly, tops))
    return blocks


def rock_outcrop_a():
    """节理花岗岩鲸背丘：约 13×9 米、高约 6 米；穹面被两组竖节理切成块、高块再沿片状节理分层错动；+X 侧陡崖、-X 侧缓坡，
    崖脚两块滑落的岩块与崩积石；缓坡块顶积雪垫，背风侧（glTF -Z）雪裙。"""
    asset = "rock-outcrop-a"
    names = dk.slots(asset, ("env.grayharbor.rock", (0.6, 0.6, 0.6), 3.0),
                     ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0),
                     ("trim.architecture.stone-block", (0.55, 0.55, 0.54), 2.5))
    rock, snow, talus, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(9101)
    cx, a_pos, a_neg, b = 1.4, 4.6, 7.4, 4.4

    def envelope(x, y):
        u = (x - cx) / (a_pos if x > cx else a_neg)
        r2 = u * u + (y / b) ** 2 + 0.08 * math.sin(x * 1.3 + y * 0.7)
        if r2 >= 1.0:
            return 0.0
        return 6.0 * (1 - r2) ** (0.3 if x > cx else 0.9)

    _jointed_dome(p, envelope, (-6.4, 6.4, -4.6, 4.6), 2.3, (cx, a_pos, a_neg, b), rock, snow, rng)
    for q, yaw, pitch, roll, size in (((6.6, -0.8), 0.4, 0.5, 0.2, 1.7), ((6.3, 1.9), -0.3, -0.35, 0.3, 1.4)):
        poly = [Vector((q[0] + math.cos(a) * size, q[1] + math.sin(a) * size * 0.8)) for a in (2 * math.pi * k / 6 + 0.3 for k in range(6))]
        _block(p, poly, 0.0, 1.5, rock, rng, place((q[0], q[1], -0.2), yaw, pitch, roll))
    for _ in range(16):
        a = rng.uniform(-1.3, 1.3)
        q = Vector((cx + math.cos(a) * (a_pos + rng.uniform(0.6, 2.4)), math.sin(a) * (b + 0.8), 0.1))
        s = rng.uniform(0.3, 0.9)
        ft.stone(p, q, (s * rng.uniform(1.0, 1.6), s, s * rng.uniform(0.5, 0.8)), rng.choice((talus, rock)), rng, rng.uniform(0, 3),
                 rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0.4, 0.09)

    def apron(x, y):
        return max(dk.ridge(x, y, (4.6, 4.5), (-5.6, 3.7), 1.4, 2.8, 1.0, 0.9), dk.ridge(x, y, (-5.6, -3.2), (-6.4, 2.8), 0.9, 1.0, 2.2, -0.6))

    dk.snowfield(p, -9.6, 8.6, -5.6, 7.6, 0.45, apron, snow, ripple=0.04)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.8)
    return obj, {"sockets": sockets, "collision": "convex hull of the rock body (snow apron excluded)",
                 "coreFootprintMeters": {"x": 13.0, "z": 9.0},
                 "notes": "cliff face toward +X with slid blocks; gentle slope toward -X; lee snow apron toward -Z (glTF)"}


def rock_outcrop_b():
    """花岗岩岩塔：约 8×7 米、高约 7 米；低矮节理基丘上立着两根错落叠置的圆角岩块柱（一高一矮、各自歪斜）和一块倚靠石板，
    柱间裂隙；块顶积雪垫、迎风侧雪裙与坡脚碎石。"""
    asset = "rock-outcrop-b"
    names = dk.slots(asset, ("env.grayharbor.rock", (0.58, 0.58, 0.58), 3.0),
                     ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0),
                     ("trim.architecture.stone-block", (0.54, 0.54, 0.53), 2.5))
    rock, snow, talus, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(9202)

    def envelope(x, y):
        r2 = (x / 4.4) ** 2 + (y / 3.6) ** 2
        return 0.0 if r2 >= 1.0 else 1.5 * (1 - r2) ** 0.5

    _jointed_dome(p, envelope, (-4.6, 4.6, -3.8, 3.8), 2.2, (0.0, 4.4, 4.4, 3.6), rock, snow, rng)
    pillars = (((-1.3, 0.6), ((1.9, 1.7), (1.35, 1.0), (1.7, 1.5), (1.15, 0.8), (1.25, 1.1)), (0.05, -0.03)),
               ((1.6, -0.7), ((1.6, 1.4), (1.2, 0.9), (1.35, 1.3)), (-0.06, 0.08)),
               ((2.2, 1.9), ((1.1, 1.0),), (0.0, 0.0)))
    for (px, py), stack, lean in pillars:
        z = 1.2
        cx, cy = px, py
        for k, (r, h) in enumerate(stack):
            yaw = rng.uniform(0, math.pi)
            sides = rng.choice((5, 6))
            poly = dk.hull2d([(cx + math.cos(a) * r * rng.uniform(0.7, 1.15), cy + math.sin(a) * r * rng.uniform(0.6, 1.0))
                              for a in (yaw + 2 * math.pi * i / sides + rng.uniform(-0.25, 0.25) for i in range(sides))])
            poly = [Vector(q) for q in poly]
            tilt = Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25)))
            tops = [z + h + (q - Vector((cx, cy))).dot(tilt) * 0.4 + rng.uniform(-0.1, 0.1) for q in poly]
            _block(p, poly, z, tops, rock, rng, rnd=0.28)
            _snow_pad(p, _shrink(poly, 0.18), tops, snow, rng, 0.12 if k < len(stack) - 1 else 0.2)
            z = min(tops) + 0.04
            cx += lean[0] * 3 + rng.uniform(-0.35, 0.35)
            cy += lean[1] * 3 + rng.uniform(-0.35, 0.35)
    slab = [Vector((math.cos(a) * 1.3, math.sin(a) * 0.3)) for a in (2 * math.pi * k / 6 for k in range(6))]
    _block(p, slab, 0.0, 2.6, rock, rng, place((3.2, 1.4, 0.2), 0.6, 0.0, -0.5), 0.3)
    dk.rubble(p, (0.8, -3.6, 0.0), 1.8, [talus, rock], rng, 10, (0.3, 0.75))

    def apron(x, y):
        return max(dk.ridge(x, y, (-4.4, -3.4), (4.4, -3.0), 1.0, 2.6, 0.7, -0.5), dk.ridge(x, y, (4.2, 3.4), (-3.8, 3.5), 0.9, 2.6, 0.8, 0.5))

    dk.snowfield(p, -7.0, 7.2, -6.6, 6.6, 0.42, apron, snow, ripple=0.04)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.8)
    return obj, {"sockets": sockets, "collision": "two convex hulls for the pillars + convex hull for the base dome",
                 "coreFootprintMeters": {"x": 9.0, "z": 7.5},
                 "notes": "tall tor landmark; cleft between the two pillars; snow aprons on both sides"}


def _crest(a, b, height: float, bend: float, sink: float, count: int = 22):
    pts = []
    for i in range(count):
        t = 0.06 + 0.88 * i / (count - 1)
        x = a[0] + (b[0] - a[0]) * t
        y = a[1] + (b[1] - a[1]) * t + bend * (1 - (2 * t - 1) ** 2)
        pts.append(Vector((x, y, height * max(0.0, 1 - (2 * t - 1) ** 4) ** 0.6 - sink)))
    return pts


def snowdrift_a():
    """新月形雪檐丘：约 16×10 米、高 2.2 米；长缓迎风坡（glTF +Z 侧）与陡背风坡，弯成新月形的脊线外挑雪檐；
    迎风坡上次级小脊与浪纹、两只长短不一的“角”，迎风坡脚露头石。"""
    asset = "snowdrift-a"
    names = dk.slots(asset, ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0),
                     ("env.grayharbor.rock", (0.56, 0.56, 0.56), 2.5))
    snow, rock, _, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(9303)
    main = ((-7.8, 0.4), (7.0, -0.2), 2.2, 6.2, 2.1, 1.9)

    def height(x, y):
        a, b, h, ww, lee, bend = main
        return max(dk.ridge(x, y, a, b, h, ww, lee, bend), dk.ridge(x, y, (-7.6, -1.0), (-3.0, 2.6), 0.8, 2.0, 1.0, 0.4),
                   dk.ridge(x, y, (-5.0, -3.6), (2.4, -3.0), 0.5, 2.0, 0.5, 0.3), dk.ridge(x, y, (3.4, -4.6), (7.0, -3.4), 0.35, 1.4, 0.4))

    dk.snowfield(p, -9.2, 8.8, -7.4, 4.6, 0.33, height, snow, ripple=0.06)
    crest = _crest(main[0], main[1], main[2], main[5], 0.06)
    dk.cornice(p, crest, (0, 1, 0), snow, 0.95, 0.28)
    for q, s in (((-4.4, -6.0), 0.9), ((-3.4, -6.5), 0.55), ((4.0, -5.8), 0.7)):
        ft.stone(p, (q[0], q[1], 0.05), (s * 1.4, s, s * 0.8), rock, rng, rng.uniform(0, 3), rng.uniform(-0.3, 0.3), 0.2, 0.42, 0.08)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.3)
    return obj, {"sockets": sockets, "collision": "mesh or convex hull (walkable ramp on the windward side)",
                 "notes": "windward slope faces +Z (glTF); cornice overhangs toward -Z; scatter with yaw variation"}


def snowdrift_b():
    """防雪栅雪丘：约 13×11 米；半埋、缺板歪斜的旧防雪栅，栅后（背风）长尾雪丘与栅前雪堆，开阔迎风雪面上成组的顺风雪面波纹。"""
    asset = "snowdrift-b"
    names = dk.slots(asset, ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0),
                     ("trim.wood.planks", (0.46, 0.42, 0.37), 1.0))
    snow, wood, _, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(9404)
    posts = [Vector((-4.6 + 1.55 * i, -1.6 + 0.12 * math.sin(i * 1.3), 0.0)) for i in range(7)]
    for i, q in enumerate(posts):
        lean = (rng.uniform(-0.06, 0.06), 0.1 + rng.uniform(0.0, 0.18) if i in (2, 3) else rng.uniform(-0.04, 0.06))
        top = q + Vector((lean[0] * 1.6, lean[1] * 1.6, 1.6 if i != 5 else 1.0))
        ft.sweep(p, [q - UP * 0.4, top], [0.07, 0.06], wood, 7)
    for a, b in zip(posts[:-1], posts[1:]):
        for k, z in enumerate((0.45, 0.8, 1.15, 1.45)):
            if (a.x + k * 3) % 5 < 1.2 or (b.x > 2.5 and z > 1.0):
                continue
            mid = (a + b) / 2
            d = b - a
            dk.plank(p, (mid.x, mid.y + 0.07, z + rng.uniform(-0.04, 0.04)), (d.length + 0.2, 0.025, 0.15), wood,
                     math.atan2(d.y, d.x) + rng.uniform(-0.03, 0.03), rng.uniform(-0.06, 0.06), 0.0)
    dk.plank(p, (1.4, -2.3, 0.08), (1.6, 0.15, 0.025), wood, 0.4)
    dk.plank(p, (-2.0, 0.6, 0.6), (1.5, 0.15, 0.025), wood, -0.3, 0.2, 1.1)
    def height(x, y):
        v = max(dk.ridge(x, y, (-5.8, -0.2), (5.6, 0.2), 1.4, 1.0, 3.8, 0.7), dk.ridge(x, y, (-5.4, -2.0), (5.2, -1.9), 0.6, 2.6, 0.7))
        field = max(0.0, min(1.0, (-2.6 - y) / 1.2, (y + 9.4) / 1.6, (6.4 - abs(x)) / 1.4))
        bend = 0.5 * math.sin(0.55 * y + 0.8) + 0.3 * math.sin(0.23 * y * x)
        sastrugi = (0.5 + 0.5 * math.sin(2.1 * x + bend)) ** 5 * (0.6 + 0.4 * math.sin(0.9 * y - 0.6 * x))
        return max(v, field * (0.1 + 0.26 * sastrugi))

    dk.snowfield(p, -7.0, 7.0, -10.0, 5.0, 0.3, height, snow, ripple=0.02)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.4)
    return obj, {"sockets": sockets, "collision": "mesh or convex hull; fence posts are thin (no collision needed)",
                 "notes": "wind blows from +Z (glTF); fence across X; long lee tail toward -Z; sastrugi point into the wind"}


def ice_ridge():
    """海冰压力脊：约 15 米沿 X、帆高约 2.2 米；冰板沿微弯脊线分三层互相倚靠（倾角 45–80°），顶层冰板架在下层之上，
    两侧坡脚碎冰块，缝隙与背风侧填雪。原点在海冰面。"""
    asset = "ice-ridge"
    names = dk.slots(asset, ("env.grayharbor.ice", (0.74, 0.86, 0.92), 2.5),
                     ("env.grayharbor.snow", (0.93, 0.95, 0.98), 4.0))
    ice, snow, _, _ = names
    p = dk.piece(asset, names)
    rng = random.Random(9505)

    def line(t):
        return Vector((-7.4 + 14.8 * t, 0.7 * math.sin(math.pi * t * 1.3) - 0.35, 0.0))

    for i in range(54):
        tier = i % 3
        t = (i // 3 + rng.uniform(0.0, 1.0)) / 18
        envelope = math.sin(math.pi * min(1.0, max(0.0, t))) ** 0.6
        side = rng.choice((-1, 1))
        tangent = (line(min(1.0, t + 0.01)) - line(max(0.0, t - 0.01))).normalized()
        normal = Vector((-tangent.y, tangent.x, 0.0))
        tilt = math.radians(rng.uniform(50, 82)) * side
        length = rng.uniform(1.6, 3.2)
        width = rng.uniform(1.4, 2.8) * (0.45 + 0.55 * envelope) * (1.0 if tier < 2 else 0.8)
        thick = rng.uniform(0.22, 0.45)
        lateral = rng.uniform(0.05, 0.45) + (0.55 if tier == 0 else 0.0)
        base = width * 0.5 * abs(math.sin(tilt)) - 0.25 + (0.85 * envelope if tier == 2 else 0.25 * envelope if tier == 1 else 0.0)
        center = line(t) + normal * side * lateral + UP * base
        yaw = math.atan2(tangent.y, tangent.x) + rng.uniform(-0.7, 0.7)
        ft.stone(p, center, (length, width, thick), ice, rng, yaw, rng.uniform(-0.3, 0.3), tilt, 0.1, 0.03)
    for _ in range(38):
        t = rng.uniform(0.02, 0.98)
        side = rng.choice((-1, 1))
        q = line(t) + Vector((0, side * rng.uniform(1.1, 3.0), 0.06))
        s = rng.uniform(0.25, 0.7) * (1.2 - abs(q.y - line(t).y) / 4)
        ft.stone(p, q, (s * rng.uniform(1.0, 1.6), s, s * rng.uniform(0.4, 0.9)), ice, rng, rng.uniform(0, 3), rng.uniform(-0.5, 0.5),
                 rng.uniform(-0.5, 0.5), 0.15, 0.04)

    def height(x, y):
        a, b = line(0.04), line(0.96)
        return max(dk.ridge(x, y, (a.x, a.y), (b.x, b.y), 0.9, 1.5, 0.9, 0.3), dk.ridge(x, y, (-6.0, 1.4), (5.6, 1.8), 0.5, 0.8, 2.0))

    dk.snowfield(p, -9.0, 9.0, -4.0, 4.6, 0.36, height, snow, ripple=0.02)
    obj, sockets = finish(p, ground_z=0.0, rust_height=0.2)
    return obj, {"sockets": sockets, "collision": "convex hull per 4 m run (box 15 × 4 × 2.2 m acceptable)",
                 "notes": "sits on the frozen sea surface (y=0); combine several with yaw variation along shorelines and around the trawler wreck"}
