"""灰港城郊、旧战场与荒野的世界装点资产共享构件。

核心职责：在 frontier_kit.Piece 之上补齐装点资产常用构件：任意角点六面体（墙块、楔块、断板）、截面拉伸（瓦楞板、型材、堤身）、
          角钢与扁钢杆件、圆环（阀轮、系船环、天线环）、导线出线段与挂线点、梯子、沙袋与沙袋墙、铁丝与蛇腹刺网、碎石、
          椭圆土/雪丘、闭合高度场、钢筋头、油桶、柴垛、钠灯灯头与履带总成。
交互契约：所有函数把几何写入同一 Piece 的 bmesh，由 frontier_finish.finish() 收尾；材质名由 slots() 登记为 mat.bld.<id>.<slot>
          （wall/roof/trim + 可选 glow），只引用材质库已有表面；导线挂点经 Piece.socket 记为 socket.cable.<w|e><序号>。
约束与禁忌：随机数一律由调用方传入固定种子的 random.Random；不使用负缩放；构件均为闭合体；六面体角点不得重合。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
from frontier_kit import FACETED, UP, Piece, place

BOX_FACES = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
MOUND = ((0.0, -0.25), (1.0, -0.25), (0.97, 0.05), (0.86, 0.3), (0.66, 0.62), (0.42, 0.86), (0.18, 0.98), (0.0, 1.0))


# ---------------------------------------------------------------------------
# 材质与坐标系
# ---------------------------------------------------------------------------

def slots(asset: str, wall, roof, trim=None, glow=None) -> list:
    """每项为 (surface, tint, uvMeters[, metallic[, 额外参数 dict]])；返回 [wall, roof, trim, glow] 材质名（缺省为 None）。"""
    names = []
    for slot, spec in (("wall", wall), ("roof", roof), ("trim", trim), ("glow", glow)):
        if spec is None:
            names.append(None)
            continue
        surface, tint, meters, *rest = spec
        metallic = rest[0] if rest else None
        extra = rest[1] if len(rest) > 1 else {}
        names.append(ft.bind(asset, slot, surface, tint, meters, metallic, **extra))
    return names


def piece(asset: str, names, name: str | None = None) -> Piece:
    wall, roof, trim, glow = names
    return Piece(name or f"bld.{asset}.lod0", wall, roof, trim or wall, glow=glow)


def axis(origin, direction) -> Matrix:
    """局部 +Z 指向 direction 的坐标系（回转体、圆环、灯头）。"""
    return Matrix.Translation(Vector(origin)) @ UP.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()


def basis(origin, along, up=UP) -> Matrix:
    """墙段坐标系：x 沿 along、y 为外法线（along × up）、z 向上。"""
    a = Vector(along).normalized()
    out = a.cross(Vector(up)).normalized()
    u = out.cross(a)
    o = Vector(origin)
    return Matrix(((a.x, out.x, u.x, o.x), (a.y, out.y, u.y, o.y), (a.z, out.z, u.z, o.z), (0, 0, 0, 1)))


# ---------------------------------------------------------------------------
# 六面体、拉伸、瓦楞板
# ---------------------------------------------------------------------------

def hexa(p: Piece, corners, slot: str, facet: bool = False):
    """任意角点六面体；角点顺序同 MeshBuilder.box（x 最快、其次 y、再次 z）。facet=True 时不倒角（细小件省面）。"""
    verts = [p.bm.verts.new(Vector(c)) for c in corners]
    index = p.builder.slot(slot)
    for f in BOX_FACES:
        face = p.bm.faces.new([verts[i] for i in f])
        face.material_index = index
        if facet:
            face[p.soft] = FACETED


def block(p: Piece, matrix: Matrix, size, slot: str, facet: bool = False):
    sx, sy, sz = (s / 2 for s in size)
    hexa(p, [matrix @ Vector((x, y, z)) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)], slot, facet)


def plank(p: Piece, center, size, slot: str, yaw: float = 0.0, pitch: float = 0.0, roll: float = 0.0, facet: bool = False):
    block(p, place(center, yaw, pitch, roll), size, slot, facet)


def frustum(p: Piece, center, bottom, top, z0: float, z1: float, slot: str, yaw: float = 0.0):
    """方台（基础墩、地锚块、台座）：底面尺寸 bottom=(sx, sy) 在 z0，顶面 top=(sx, sy) 在 z1。"""
    m = place((center[0], center[1], 0.0), yaw)
    corners = []
    for (sx, sy), z in ((bottom, z0), (top, z1)):
        for y in (-sy / 2, sy / 2):
            for x in (-sx / 2, sx / 2):
                corners.append(m @ Vector((x, y, z)))
    hexa(p, corners, slot)


def slab(p: Piece, m: Matrix, x0: float, x1: float, z0: float, top0: float, top1: float, depth: float, slot: str,
         y0: float = 0.0, base1: float | None = None, facet: bool = False):
    """墙段坐标系中的墙块：x0..x1、底 z0（右端 base1）、顶 top0→top1 斜切；外表面在 y=y0，向内（-y）厚 depth。"""
    b1 = z0 if base1 is None else base1
    top0, top1 = max(top0, z0 + 0.03), max(top1, b1 + 0.03)
    corners = []
    for left, right in ((z0, b1), (top0, top1)):
        for y in (y0 - depth, y0):
            corners += [m @ Vector((x0, y, left)), m @ Vector((x1, y, right))]
    hexa(p, corners, slot, facet)


def extrude(p: Piece, matrix: Matrix, polygon, length: float, slot: str, soft: bool = False, caps: bool = True):
    """局部 XZ 平面多边形沿局部 +Y 拉伸 length（瓦楞板、型材、堤身截面）。"""
    a = [p.bm.verts.new(matrix @ Vector((x, 0.0, z))) for x, z in polygon]
    b = [p.bm.verts.new(matrix @ Vector((x, length, z))) for x, z in polygon]
    n = len(polygon)
    for i in range(n):
        j = (i + 1) % n
        ft._face(p, (a[i], a[j], b[j], b[i]), slot, soft)
    if caps:
        ft._face(p, list(reversed(a)), slot, False)
        ft._face(p, b, slot, False)


def corrugation(width: float, pitch: float = 0.28, depth: float = 0.035, thick: float = 0.012, wave: str = "trapezoid"):
    """瓦楞截面（局部 x 为横截方向、z 为板法线）：梯形波用于集装箱壁，正弦波用于屋面铁皮。"""
    n = max(1, round(width / pitch))
    step = width / n
    top = []
    for i in range(n):
        x = -width / 2 + i * step
        if wave == "trapezoid":
            top += [(x, 0.0), (x + step * 0.18, depth), (x + step * 0.5, depth), (x + step * 0.68, 0.0)]
        else:
            top += [(x + step * k / 4, depth * 0.5 * (1 - math.cos(math.pi * k / 2))) for k in range(4)]
    top.append((width / 2, 0.0))
    return top + [(x, z - thick) for x, z in reversed(top)]


def sheet(p: Piece, matrix: Matrix, width: float, length: float, slot: str, pitch: float = 0.2, depth: float = 0.03,
          thick: float = 0.01, wave: str = "sine"):
    """瓦楞板：matrix 原点在板宽中线的起端，局部 x 为板宽、y 为板长（顺波纹）、z 为板面外法线。"""
    extrude(p, matrix, corrugation(width, pitch, depth, thick, wave), length, slot)


def frame3(origin, x_axis, y_axis) -> Matrix:
    """由两轴（自动正交化）组成右手系：z = x × y。"""
    x = Vector(x_axis).normalized()
    y = Vector(y_axis)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    o = Vector(origin)
    return Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1)))


# ---------------------------------------------------------------------------
# 杆件、圆环、线缆、梯
# ---------------------------------------------------------------------------

def angle_profile(size: float, thick: float, d1=(1.0, 0.0), d2=(0.0, 1.0)):
    a, b = Vector(d1), Vector(d2)
    pts = [Vector((0.0, 0.0)), a * size, a * size + b * thick, a * thick + b * thick, a * thick + b * size, b * size]
    return [(q.x, q.y) for q in pts]


def member(p: Piece, path, slot: str, profile, hint=None):
    ft.sweep(p, [Vector(q) for q in path], 1.0, slot, profile=profile, soft=False, normal_hint=hint)


def bar(p: Piece, start, end, slot: str, width: float = 0.07, thick: float = 0.012, hint=None):
    """扁钢：截面宽边沿副法线、厚度沿 hint（贴在哪个面就给哪个面的法线）。"""
    w, t = width / 2, thick / 2
    member(p, (start, end), slot, [(t, -w), (t, w), (-t, w), (-t, -w)], hint)


def ring(p: Piece, center, normal, radius: float, tube: float, slot: str, segments: int = 16, tube_segments: int = 6,
         arc=None):
    """圆环（阀轮、系船环、天线环）；arc=(a0, a1) 时为开口弧段。返回路径点。"""
    m = axis(center, normal)
    if arc is None:
        path = [m @ Vector((math.cos(2 * math.pi * i / segments) * radius, math.sin(2 * math.pi * i / segments) * radius, 0.0))
                for i in range(segments)]
        ft.sweep(p, path, tube, slot, tube_segments, closed=True)
    else:
        a0, a1 = arc
        path = [m @ Vector((math.cos(a0 + (a1 - a0) * i / segments) * radius, math.sin(a0 + (a1 - a0) * i / segments) * radius, 0.0))
                for i in range(segments + 1)]
        ft.sweep(p, path, tube, slot, tube_segments)
    return path


def handwheel(p: Piece, center, normal, radius: float, slot: str, spokes: int = 4):
    ring(p, center, normal, radius, radius * 0.09, slot, 14, 5)
    m = axis(center, normal)
    for k in range(spokes):
        a = 2 * math.pi * k / spokes + 0.4
        ft.tube(p, m @ Vector((0, 0, 0)), m @ Vector((math.cos(a) * radius, math.sin(a) * radius, 0)), radius * 0.06, slot, 5)
    ft.lathe(p, [(0.0, -0.05), (radius * 0.2, -0.05), (radius * 0.2, 0.05), (0.0, 0.05)], slot, 8, matrix=m, soft=False)


def cable_stub(p: Piece, clamp, direction, slot: str, length: float = 3.0, drop: float = 0.35, radius: float = 0.022,
               name: str | None = None, steps: int = 6):
    """导线出线段：自线夹沿 direction 伸出并按抛物线下垂；末端即引擎生成档距导线的挂点。返回末端点。"""
    c = Vector(clamp)
    d = Vector(direction).normalized()
    pts = [c + d * (length * i / steps) - UP * drop * (i / steps) ** 2 for i in range(steps + 1)]
    ft.sweep(p, pts, radius, slot, 6)
    if name:
        p.socket(name, pts[-1])
    return pts[-1]


def ladder(p: Piece, base, top, side, slot: str, width: float = 0.44, spacing: float = 0.3, radius: float = 0.022):
    base, top = Vector(base), Vector(top)
    s = Vector(side).normalized() * (width / 2)
    ft.tube(p, base - s, top - s, radius, slot, 6)
    ft.tube(p, base + s, top + s, radius, slot, 6)
    d = top - base
    for i in range(1, int(d.length / spacing) + 1):
        q = base + d * (i * spacing / d.length)
        ft.tube(p, q - s, q + s, radius * 0.75, slot, 5)


def wire(p: Piece, a, b, slot: str, sag: float = 0.06, radius: float = 0.008, steps: int = 6):
    ft.rope(p, a, b, slot, radius, sag, steps, 4)


def concertina(p: Piece, a, b, slot: str, rng: random.Random, radius: float = 0.34, pitch: float = 0.34, samples: int = 7):
    """蛇腹刺网：沿 a→b 的螺旋卷，线圈半径带抖动、卷体贴地。"""
    a, b = Vector(a), Vector(b)
    d = b - a
    t = d.normalized()
    side = t.cross(UP).normalized()
    up = side.cross(t)
    turns = max(1, int(d.length / pitch))
    total = turns * samples
    pts = []
    for i in range(total + 1):
        ang = 2 * math.pi * i / samples
        r = radius * (1 + rng.uniform(-0.1, 0.1))
        pts.append(a + t * (d.length * i / total) + (side * math.cos(ang) + up * math.sin(ang)) * r + up * radius * 0.92)
    ft.sweep(p, pts, 0.008, slot, 3)


# ---------------------------------------------------------------------------
# 沙袋、碎石、土丘、高度场
# ---------------------------------------------------------------------------

def sandbag(p: Piece, center, yaw: float, slot: str, size=(0.6, 0.34, 0.15), pitch: float = 0.0, roll: float = 0.0):
    length, width, height = size
    m = place(center, yaw, pitch, roll)
    ks = (0.5, 0.92, 1.0, 0.92, 0.5)
    path = [m @ Vector((x * length, 0.0, 0.0)) for x in (-0.5, -0.4, 0.0, 0.4, 0.5)]
    ft.sweep(p, path, [(height / 2 * k, width / 2 * (0.55 + 0.45 * k)) for k in ks], slot, 8, normal_hint=m.to_3x3() @ UP)


def sandbag_wall(p: Piece, start, end, rows: int, slot: str, rng: random.Random, size=(0.6, 0.34, 0.15), z: float = 0.0,
                 drop=None):
    """沿线错缝码放沙袋；drop(i, r) 返回 True 的位置缺袋（被打散或塌落）。"""
    a, b = Vector(start), Vector(end)
    d = b - a
    yaw = math.atan2(d.y, d.x)
    n = max(1, int(d.length / (size[0] * 0.92)))
    for r in range(rows):
        shift = 0.5 if r % 2 else 0.0
        for i in range(n - (1 if r % 2 else 0)):
            if drop is not None and drop(i, r):
                continue
            q = a.lerp(b, (i + 0.5 + shift) / n)
            sandbag(p, (q.x + rng.uniform(-0.03, 0.03), q.y + rng.uniform(-0.03, 0.03), q.z + z + size[2] * 0.45 + r * size[2] * 0.85),
                    yaw + rng.uniform(-0.08, 0.08), slot, size, rng.uniform(-0.04, 0.04), rng.uniform(-0.05, 0.05))


def rubble(p: Piece, center, radius: float, slot, rng: random.Random, count: int = 10, size=(0.25, 0.7), flat: float = 0.5,
           z: float = 0.0):
    """碎石：slot 可为单槽名或槽名列表（随机取）。"""
    c = Vector(center)
    choices = slot if isinstance(slot, (list, tuple)) else (slot,)
    for _ in range(count):
        a, d = rng.uniform(0, 2 * math.pi), radius * math.sqrt(rng.random())
        s = rng.uniform(*size)
        dims = (s * rng.uniform(0.9, 1.5), s * rng.uniform(0.6, 1.1), s * rng.uniform(0.35, 0.8) * flat * 2)
        q = c + Vector((math.cos(a) * d, math.sin(a) * d, z + dims[2] * 0.25))
        ft.stone(p, q, dims, rng.choice(choices), rng, rng.uniform(0, math.pi), rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35),
                 0.3, 0.06)


def mound(p: Piece, center, rx: float, ry: float, height: float, slot: str, rng: random.Random, yaw: float = 0.0,
          lumps: float = 0.1, segments: int = 16, profile=MOUND, skew: float = 0.0):
    """椭圆土丘/雪丘：轮廓以最大半径给出米制尺寸（锁定 UV 纹素一致），椭圆与起伏由 warp 实现；skew 让丘顶沿局部 x 偏移。"""
    big = max(rx, ry)
    ph = [rng.uniform(0, 2 * math.pi) for _ in range(3)]
    prof = [(r * big, z * height) for r, z in profile]

    def warp(a, i, r, z):
        e = (rx * ry) / math.sqrt((ry * math.cos(a)) ** 2 + (rx * math.sin(a)) ** 2) / big
        k = 1 + lumps * (0.6 * math.sin(2 * a + ph[0]) + 0.3 * math.sin(3 * a + ph[1]) + 0.2 * math.sin(5 * a + ph[2]))
        return r * e * k, z

    shear = Matrix(((1, 0, skew, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(yaw, 4, "Z") @ shear
    ft.lathe(p, prof, slot, segments, warp=warp, matrix=m)


def ridge(x: float, y: float, a, b, height: float, windward: float, lee: float, bend: float = 0.0) -> float:
    """风积雪脊在 (x, y) 处的高度：脊线 a→b（两端收尖），左侧（a→b 的左法线方向）为背风陡坡、右侧为迎风缓坡；
    迎风坡下凹渐缓、背风坡近脊处陡；bend 让脊线向背风侧弯成新月形。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    t = ((x - a[0]) * dx + (y - a[1]) * dy) / (length * length)
    if not 0.0 < t < 1.0:
        return 0.0
    d = ((x - a[0]) * -dy + (y - a[1]) * dx) / length - bend * (1 - (2 * t - 1) ** 2)
    taper = max(0.0, 1 - (2 * t - 1) ** 4) ** 0.6
    profile = max(0.0, 1 + d / windward) ** 1.4 if d <= 0 else max(0.0, 1 - d / lee) ** 2.2
    return height * taper * profile


def snowfield(p: Piece, x0: float, x1: float, y0: float, y1: float, cell: float, height, slot: str, sink: float = 0.06,
              z0: float = 0.0, ripple: float = 0.025):
    """风积雪面：闭合高度场，高度 = height(x, y) - sink（低于 sink 的部分埋在地形下），边缘落在 z0 - sink，不露边。"""
    nx, ny = max(2, round((x1 - x0) / cell)), max(2, round((y1 - y0) / cell))

    def h(x, y):
        v = height(x, y)
        if v > 0.05:
            v += ripple * math.sin(x * 2.1 + y * 0.9) * math.sin(y * 1.7 - x * 0.4)
        return z0 + max(v, 0.0) - sink

    return heightfield(p, x0, x1, y0, y1, nx, ny, h, lambda c: slot, base=z0 - sink - 0.3)


def cornice(p: Piece, crest, lee_dir, slot: str, depth: float = 0.35, thick: float = 0.14):
    """雪檐：沿脊线向背风侧外挑的扁平卷唇，两端收细。"""
    n = len(crest)
    lee = Vector(lee_dir).normalized()
    path = [Vector(q) + lee * depth * 0.45 * math.sin(math.pi * i / (n - 1)) ** 0.5 - UP * thick * 0.3 for i, q in enumerate(crest)]
    radii = [(max(0.02, thick * math.sin(math.pi * i / (n - 1)) ** 0.7), max(0.03, depth * 0.55 * math.sin(math.pi * i / (n - 1)) ** 0.7))
             for i in range(n)]
    ft.sweep(p, path, radii, slot, 8, normal_hint=UP)


def heightfield(p: Piece, x0: float, x1: float, y0: float, y1: float, nx: int, ny: int, height, slot_of, base: float = -0.4,
                skirt_slot: str | None = None):
    """闭合高度场：顶面 height(x, y)，slot_of(中心点) 选槽；四周裙边落到 base，底面外凸（无共线退化三角形）。"""
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    grid = [[p.bm.verts.new((x, y, height(x, y))) for x in xs] for y in ys]
    for j in range(ny):
        for i in range(nx):
            quad = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
            ft._face(p, quad, slot_of(sum((v.co for v in quad), Vector()) / 4), True)
    border = ([grid[0][i] for i in range(nx)] + [grid[j][nx] for j in range(ny)] + [grid[ny][i] for i in range(nx, 0, -1)]
              + [grid[j][0] for j in range(ny, 0, -1)])
    cx, cy, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    low = []
    for v in border:
        u, w = (v.co.x - cx) / hw, (v.co.y - cy) / hh
        low.append(p.bm.verts.new((cx + hw * u * (1 + 0.03 * (1 - w * w)), cy + hh * w * (1 + 0.03 * (1 - u * u)), base)))
    skirt = skirt_slot or slot_of(Vector((cx, cy, base)))
    for k in range(len(border)):
        k2 = (k + 1) % len(border)
        ft._face(p, (border[k], border[k2], low[k2], low[k]), skirt, False)
    ft._face(p, list(reversed(low)), skirt, False)
    return grid


def jagged(rng: random.Random, x0: float, x1: float, h0: float, h1: float, step: float = 0.6, rough: float = 0.35):
    """断墙顶线：x0→x1 自 h0 过渡到 h1，按 step 取样并加锯齿噪声；返回 [(x, h)]。"""
    n = max(1, round((x1 - x0) / step))
    out = []
    for i in range(n + 1):
        t = i / n
        h = h0 + (h1 - h0) * (t * t * (3 - 2 * t))
        out.append((x0 + (x1 - x0) * t, h + (rng.uniform(-rough, rough) if 0 < i < n else 0.0)))
    return out


def rebar(p: Piece, start, direction, length: float, slot: str, rng: random.Random, radius: float = 0.012):
    a = Vector(start)
    d = Vector(direction).normalized()
    bend = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.7, 0.2)))
    ft.sweep(p, [a - d * 0.08, a + d * length * 0.55, a + d * length + bend * length * 0.4], radius, slot, 4)


# ---------------------------------------------------------------------------
# 器物：油桶、柴垛、灯头、履带
# ---------------------------------------------------------------------------

def drum(p: Piece, center, slot: str, radius: float = 0.29, height: float = 0.88, direction=(0, 0, 1)):
    r, h = radius, height
    prof = [(0.0, 0.0), (r * 0.96, 0.0), (r, 0.025), (r, 0.3 * h), (r * 1.03, 0.315 * h), (r, 0.33 * h), (r, 0.67 * h),
            (r * 1.03, 0.685 * h), (r, 0.7 * h), (r, h - 0.025), (r * 0.96, h), (r * 0.9, h - 0.015), (0.0, h - 0.015)]
    ft.lathe(p, prof, slot, 12, matrix=axis(center, direction), soft=False)


def log_stack(p: Piece, origin, yaw: float, length: float, rows: int, cols: int, radius: float, slot: str, rng: random.Random):
    """柴垛：端面朝局部 ±y，逐层错半根码放。"""
    m = place(origin, yaw)
    for r in range(rows):
        for c in range(cols - (r % 2)):
            x = (c + 0.5 + 0.5 * (r % 2)) * radius * 2.05 - cols * radius
            z = radius + r * radius * 1.75
            a = m @ Vector((x, -length / 2 + rng.uniform(-0.06, 0.06), z))
            b = m @ Vector((x, length / 2 + rng.uniform(-0.06, 0.06), z))
            ft.tube(p, a, b, radius * rng.uniform(0.78, 1.08), slot, 7)


def lamp_head(p: Piece, at, housing: str, lens: str, size: float = 1.0, direction=(0, 0, -1)):
    """钠灯灯头：扁锥灯罩 + 出光面的发光灯碗；direction 为出光方向。"""
    m = axis(at, -Vector(direction))
    s = size
    ft.lathe(p, [(0.0, 0.0), (0.3 * s, 0.0), (0.33 * s, 0.05 * s), (0.18 * s, 0.2 * s), (0.06 * s, 0.26 * s), (0.0, 0.27 * s)],
             housing, 12, matrix=m, soft=False)
    ft.lathe(p, [(0.0, -0.09 * s), (0.15 * s, -0.065 * s), (0.22 * s, -0.01 * s), (0.22 * s, 0.01 * s), (0.0, 0.01 * s)], lens, 12,
             matrix=m)


def hull2d(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


def track_unit(p: Piece, wheels, y: float, width: float, track: str, wheel: str, thick: float = 0.07, lug_every: float = 0.24,
               matrix: Matrix | None = None, skip=None, broken=None):
    """履带总成：wheels 为 [(x, z, r)]（XZ 平面内的主动轮、诱导轮、负重轮）；履带为各轮外包络的闭合带 + 履齿。
    skip(s) 对沿带弧长比例 s 返回 True 时省去该处履齿；broken=(s0, s1) 时该段履带断开缺失。返回闭合带路径。"""
    m = matrix or Matrix()
    outward = (0, 1 if y >= 0 else -1, 0)
    for x, z, r in wheels:
        prof = [(0.0, -width * 0.42), (r * 0.82, -width * 0.42), (r, -width * 0.36), (r, width * 0.36), (r * 0.82, width * 0.42),
                (0.0, width * 0.42)]
        ft.lathe(p, prof, wheel, 14, matrix=m @ axis((x, y, z), outward), soft=False)
        ft.lathe(p, [(0.0, width * 0.42), (r * 0.3, width * 0.42), (r * 0.22, width * 0.5), (0.0, width * 0.5)], track, 8,
                 matrix=m @ axis((x, y, z), outward), soft=False)
    samples = []
    for x, z, r in wheels:
        rr = r + thick / 2
        samples += [(round(x + math.cos(a) * rr, 4), round(z + math.sin(a) * rr, 4)) for a in (2 * math.pi * k / 20 for k in range(20))]
    hull = hull2d(samples)
    path = []
    for i, (x0, z0) in enumerate(hull):
        x1, z1 = hull[(i + 1) % len(hull)]
        steps = max(1, int(math.hypot(x1 - x0, z1 - z0) / 0.35))
        path += [m @ Vector((x0 + (x1 - x0) * k / steps, y, z0 + (z1 - z0) * k / steps)) for k in range(steps)]
    w, t = width / 2, thick / 2
    side = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
    profile = [(w, -t), (w, t), (-w, t), (-w, -t)]
    cum = [0.0]
    for i in range(len(path)):
        cum.append(cum[-1] + (path[(i + 1) % len(path)] - path[i]).length)
    total = cum[-1]
    if broken is None:
        ft.sweep(p, path, 1.0, track, profile=profile, soft=False, normal_hint=side, closed=True)
    else:
        after = [q for q, c in zip(path, cum) if c / total > broken[1]]
        before = [q for q, c in zip(path, cum) if c / total < broken[0]]
        ft.sweep(p, after + before, 1.0, track, profile=profile, soft=False, normal_hint=side)
    centre = sum(path, Vector()) / len(path)
    run, nxt = 0.0, 0.0
    for i in range(len(path)):
        a, b = path[i], path[(i + 1) % len(path)]
        seg = (b - a).length
        while nxt <= run + seg:
            q = a.lerp(b, (nxt - run) / max(seg, 1e-6))
            gap = broken is not None and broken[0] <= nxt / total <= broken[1]
            if not gap and (skip is None or not skip(nxt / total)):
                tangent = (b - a).normalized()
                out = q - centre
                out = (out - tangent * out.dot(tangent) - side * out.dot(side)).normalized()
                block(p, frame3(q + out * t, tangent, side), (0.08, width * 1.04, 0.05), track, facet=True)
            nxt += lug_every
        run += seg
    return path
