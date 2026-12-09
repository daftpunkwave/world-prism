"""霜港城建第二批：收容所、隔离所，以及本批（含 buildings_civic2b / 2c）共享的细部构件助手。

核心职责：在 kit_architecture 的墙段/屋顶套件之上补充回转体、方梁、圆环、沙袋、货箱、木桶、吊灯、灯笼、垂索与占地自检，
          并按剪影记忆点拼装收容所（长条低矮营房 + 避风门斗 + 砖烟囱与炉管 + 补丁铁皮）、
          隔离所（混凝土下层 + 铁皮上层 + 消毒间 + 红白警示条 + 通风帽 + 栅栏小院）。
交互契约：每个类型函数返回已收尾的单个对象 bld.<id>.t1.lod0；材质名 mat.bld.<id>.<slot> 经 wp.bind_surface 登记到
          已有表面族；玻璃、灯罩与灯笼面以遮罩 B 通道标记，由引擎在夜间点亮为钠灯琥珀色。Blender 内 −Y 为正面。
约束与禁忌：不引入新贴图集与外部素材；不写任何可读文字（招牌只用图形）；几何不低于地面 z=0；
          雪、湿、锈由着色器参数驱动，不做进几何；本批三个模块各自保持 500 行以内。
"""

from __future__ import annotations

import math
import random
from contextlib import contextmanager
from typing import Sequence

from mathutils import Matrix, Vector

import kit_architecture as kit
import wp_blender as wp
from kit_architecture import Building, Opening


# ---------------------------------------------------------------------------
# 共享助手
# ---------------------------------------------------------------------------

def register(asset: str, *specs) -> list[str]:
    """登记材质槽；每个 spec 为 (slot, surface, tint, uvMeters[, metallic[, extra]])。"""
    names = []
    for spec in specs:
        slot, surface, tint, uv = spec[:4]
        metallic = spec[4] if len(spec) > 4 else None
        extra = spec[5] if len(spec) > 5 else {}
        names.append(wp.bind_surface(f"mat.bld.{asset}.{slot}", surface, tint, uv, metallic, **extra))
    return names


def new_building(asset: str, names: Sequence[str]) -> Building:
    """前三个槽映射到套件的 wall/roof/trim，第四个槽（若有）追加到网格槽表。"""
    b = Building(f"bld.{asset}.t1.lod0", names[0], names[1], names[2])
    b.builder.slots.extend(n for n in names[3:] if n not in b.builder.slots)
    return b


@contextmanager
def slots_as(b: Building, **mapping):
    """临时改写套件使用的槽（如让 wall_segment 用铁皮槽砌门斗），离开时恢复。"""
    saved = {key: getattr(b, key) for key in mapping}
    for key, value in mapping.items():
        setattr(b, key, value)
    try:
        yield b
    finally:
        for key, value in saved.items():
            setattr(b, key, value)


def _frame(at) -> Matrix:
    return at if isinstance(at, Matrix) else Matrix.Translation(Vector(at))


def beam(b: Building, a, c, width: float, height: float, slot: str, up=(0.0, 0.0, 1.0)):
    """两点之间的方截面构件（木梁、斜撑、帆布面）：width 沿 up×轴向，height 与之正交。"""
    a, c = Vector(a), Vector(c)
    axis = c - a
    z = axis.normalized()
    x = Vector(up).cross(z)
    if x.length < 1e-4:
        x = Vector((1.0, 0.0, 0.0)).cross(z)
    x.normalize()
    y = z.cross(x)
    mid = (a + c) / 2
    m = Matrix(((x.x, y.x, z.x, mid.x), (x.y, y.y, z.y, mid.y), (x.z, y.z, z.z, mid.z), (0.0, 0.0, 0.0, 1.0)))
    return b.builder.oriented_box(m, (width, height, axis.length), slot)


def lathe(b: Building, at, profile, slot: str, segments: int = 12, phase: float = 0.0) -> list:
    """回转体：剖面 [(半径, 高度)] 绕局部 Z 旋转；端点半径为 0 收成尖点，否则封口，保证闭合流形。"""
    m = _frame(at)
    bm = b.builder.bm
    index = b.builder.slot(slot)
    angles = [phase + 2 * math.pi * i / segments for i in range(segments)]
    rings = [[bm.verts.new(m @ Vector((0.0, 0.0, h)))] if r < 1e-4 else
             [bm.verts.new(m @ Vector((r * math.cos(t), r * math.sin(t), h))) for t in angles] for r, h in profile]
    faces = []

    def add(verts):
        face = bm.faces.new(verts)
        face.material_index = index
        faces.append(face)

    for r0, r1 in zip(rings[:-1], rings[1:]):
        if len(r0) == 1 and len(r1) == 1:
            continue
        for i in range(segments):
            j = (i + 1) % segments
            if len(r0) == 1:
                add((r0[0], r1[i], r1[j]))
            elif len(r1) == 1:
                add((r0[i], r0[j], r1[0]))
            else:
                add((r0[i], r0[j], r1[j], r1[i]))
    if len(rings[0]) > 1:
        add(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        add(rings[-1])
    return faces


def torus(b: Building, at, major: float, minor: float, slot: str, segments: int = 24, sides: int = 8) -> None:
    """圆环（线圈冠、阀轮、纪念徽环）：局部 Z 为环轴。"""
    m = _frame(at)
    bm = b.builder.bm
    index = b.builder.slot(slot)
    rings = []
    for i in range(segments):
        a = 2 * math.pi * i / segments
        rings.append([bm.verts.new(m @ Vector(((major + minor * math.cos(t)) * math.cos(a), (major + minor * math.cos(t)) * math.sin(a),
                                               minor * math.sin(t)))) for t in (2 * math.pi * k / sides for k in range(sides))])
    for i in range(segments):
        r0, r1 = rings[i], rings[(i + 1) % segments]
        for k in range(sides):
            n = (k + 1) % sides
            bm.faces.new((r0[k], r0[n], r1[n], r1[k])).material_index = index


def facing(origin, yaw: float = 0.0, axis: str = "Y", sign: float = -1.0) -> Matrix:
    """把局部 Z 轴转到水平朝向的矩阵：默认朝 −Y（正面），yaw 绕 Z 再转。"""
    tilt = Matrix.Rotation(-sign * math.pi / 2, 4, "X") if axis == "Y" else Matrix.Rotation(sign * math.pi / 2, 4, "Y")
    return Matrix.Translation(Vector(origin)) @ Matrix.Rotation(yaw, 4, "Z") @ tilt


_BAG = ((0.5, 0.15), (0.3, 0.5), (-0.3, 0.5), (-0.5, 0.15), (-0.42, -0.5), (0.42, -0.5))


def sandbag(b: Building, x: float, y: float, z: float, yaw: float, slot: str, rng: random.Random,
            length: float = 0.6, width: float = 0.34, height: float = 0.17) -> None:
    """沙袋：六边圆角截面沿长轴放样四环，两端扎口收窄（收口斜面小于倒角阈值，不增面）；z 为袋底。"""
    length *= rng.uniform(0.94, 1.06)
    height *= rng.uniform(0.88, 1.1)
    m = Matrix.Translation((x, y, z + height / 2)) @ Matrix.Rotation(yaw + rng.uniform(-0.07, 0.07), 4, "Z")
    bm = b.builder.bm
    index = b.builder.slot(slot)
    rings = []
    for u, sw, sh in ((-length / 2, 0.5, 0.55), (-length / 2 + 0.09, 1.0, 1.0), (length / 2 - 0.09, 1.0, 1.0), (length / 2, 0.5, 0.55)):
        rings.append([bm.verts.new(m @ Vector((u, sy * width * sw, sz * height * sh))) for sy, sz in _BAG])
    count = len(_BAG)
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for i in range(count):
            j = (i + 1) % count
            bm.faces.new((r0[i], r0[j], r1[j], r1[i])).material_index = index
    bm.faces.new(list(reversed(rings[0]))).material_index = index
    bm.faces.new(rings[-1]).material_index = index


def crate(b: Building, x: float, y: float, z: float, size, yaw: float, slot: str) -> None:
    """木货箱：箱体 + 上下两道外箍板。"""
    sx, sy, sz = size
    m = Matrix.Translation((x, y, z + sz / 2)) @ Matrix.Rotation(yaw, 4, "Z")
    b.builder.oriented_box(m, (sx, sy, sz), slot)
    for dz in (-sz / 2 + 0.07, sz / 2 - 0.07):
        b.builder.oriented_box(m @ Matrix.Translation((0, 0, dz)), (sx + 0.03, sy + 0.03, 0.07), slot)


def barrel(b: Building, x: float, y: float, z: float, radius: float, height: float, slot: str, hoop: str) -> None:
    """鼓腹木桶/铁桶：回转桶身 + 两道桶箍。"""
    lathe(b, (x, y, z), ((radius * 0.86, 0.0), (radius, height * 0.5), (radius * 0.86, height)), slot, 12)
    for h in (height * 0.18, height * 0.82):
        b.builder.cylinder((x, y, z + h - 0.03), radius * 0.95 + 0.015, 0.06, hoop, 12)


def hanging_lamp(b: Building, x: float, y: float, z_top: float, drop: float, slot: str) -> None:
    """钠灯吊灯：吊链 + 锥形灯罩 + 玻璃灯泡（标记为玻璃，夜间发琥珀光）。"""
    b.builder.tube_between((x, y, z_top), (x, y, z_top - drop), 0.012, slot, 4, caps=False)
    z = z_top - drop
    lathe(b, (x, y, z), ((0.0, 0.02), (0.06, 0.02), (0.24, -0.15), (0.25, -0.18), (0.0, -0.18)), slot, 12)
    b.mark_glass(lathe(b, (x, y, z), ((0.0, -0.18), (0.1, -0.2), (0.08, -0.3), (0.0, -0.32)), slot, 10))


def lantern(b: Building, x: float, y: float, z_top: float, radius: float, height: float, body: str, cap: str) -> None:
    """纸灯笼：上下铜/木托 + 鼓形灯身（标记为玻璃以便夜间透光）+ 下坠流苏。"""
    b.builder.tube_between((x, y, z_top), (x, y, z_top - 0.08), 0.008, cap, 4, caps=False)
    z = z_top - 0.08
    lathe(b, (x, y, z), ((radius * 0.45, 0.0), (radius * 0.6, -0.04)), cap, 10)
    b.mark_glass(lathe(b, (x, y, z), ((radius * 0.55, -0.04), (radius * 0.9, -height * 0.22), (radius, -height * 0.5),
                                      (radius * 0.9, -height * 0.78), (radius * 0.55, -height + 0.04)), body, 10))
    lathe(b, (x, y, z), ((radius * 0.6, -height + 0.04), (radius * 0.45, -height)), cap, 10)
    b.builder.tube_between((x, y, z - height), (x, y, z - height - 0.16), 0.02, body, 4)


def catenary(a, c, sag: float, count: int) -> list[Vector]:
    a, c = Vector(a), Vector(c)
    return [a.lerp(c, t) - Vector((0.0, 0.0, 4 * sag * t * (1 - t))) for t in (i / count for i in range(count + 1))]


def cable(b: Building, points, radius: float, slot: str) -> None:
    for p, q in zip(points[:-1], points[1:]):
        b.builder.tube_between(p, q, radius, slot, 4, caps=False)


def check_bounds(obj, size_x: float, size_y: float) -> None:
    """自检：底面不低于 0，占地不超出规格 0.3 米；超出时直接报错，避免带病导出。"""
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    if min(zs) < -1e-3:
        raise ValueError(f"{obj.name}: geometry below ground ({min(zs):.3f})")
    if max(xs) - min(xs) > size_x + 0.3 or max(ys) - min(ys) > size_y + 0.3:
        raise ValueError(f"{obj.name}: footprint {max(xs) - min(xs):.2f}x{max(ys) - min(ys):.2f} exceeds {size_x}x{size_y}")


# ---------------------------------------------------------------------------
# 收容所
# ---------------------------------------------------------------------------

def shelter():
    """收容所：外环流民临时营房（14.5×6.5）。长条低矮体量、0.5 米加厚保温墙、16° 铁皮顶带补丁、成排高窗、
    正门避风门斗（侧开门）、西端砖烟囱与两根炉管、檐下柴垛与雨水桶。"""
    wall, roof, trim = register("shelter", ("wall", "trim.architecture.plaster", (0.66, 0.63, 0.58), 2.5),
                                ("roof", "trim.metal.corrugated", (0.58, 0.54, 0.49), 2.0, 1.0),
                                ("trim", "trim.wood.planks", (0.47, 0.41, 0.35), 1.5))
    b = new_building("shelter", (wall, roof, trim))
    bb = b.builder
    rng = random.Random(11)
    width, depth, oy, plinth, height = 13.2, 4.4, 0.6, 0.45, 2.7
    hw, half, front_y = width / 2, depth / 2, oy - depth / 2
    openings = {
        "south": [Opening(o, 0.9, 1.45, 0.75) for o in (1.0, 2.4, 3.8, 9.4, 10.8, 12.2)] + [Opening(hw, 1.0, 0.0, 2.1, "door")],
        "north": [Opening(0.85 + i * 1.64, 0.9, 1.45, 0.75) for i in range(8)],
        "east": [Opening(1.3, 0.9, 1.45, 0.75, "shutter"), Opening(3.3, 0.7, 1.75, 0.45, "vent")],
        "west": [Opening(2.6, 1.0, 0.0, 2.1, "door"), Opening(1.0, 0.7, 1.75, 0.45, "vent")],
    }
    top = kit.shell(b, width, depth, 1, height, openings, thickness=0.5, plinth=plinth, origin=(0, oy))
    bb.box((0, oy, top - 0.12), (width + 0.14, depth + 0.14, 0.24), trim)
    # 保温墙外的木护条：把长立面分成开间，压住抹灰保温层。
    for x in (-4.9, -3.5, -2.1, 2.1, 3.5, 4.9):
        bb.box((x, front_y - 0.03, (plinth + top) / 2), (0.12, 0.06, top - plinth - 0.24), trim)
    for i in range(7):
        bb.box((hw - 0.85 - 1.64 * i - 0.82, oy + half + 0.03, (plinth + top) / 2), (0.12, 0.06, top - plinth - 0.24), trim)
    pitch, overhang, thick = 16.0, 0.4, 0.14
    angle = math.radians(pitch)
    ridge = kit.gable_roof(b, width, depth, top, pitch, overhang=overhang, thickness=thick, origin=(0, oy))
    eave_z = top - overhang * math.tan(angle)

    def on_roof(x, side, f, lift=0.0):
        """坡面点：side −1 前坡 / +1 后坡，f 自檐口(0)到屋脊(1)。"""
        rot = Matrix.Rotation(-side * angle, 4, "X")
        eave = Vector((x, oy + side * (half + overhang), eave_z))
        return eave.lerp(Vector((x, oy, ridge)), f) + rot @ Vector((0, 0, thick + lift)), rot

    # 补丁铁皮：几块斜放的新旧铁皮压在坡面上（漏雨处的补修）。
    for x, side, f, yaw in ((-4.8, -1, 0.42, 0.05), (0.9, -1, 0.3, -0.04), (4.6, -1, 0.62, 0.03), (-1.6, 1, 0.5, -0.05), (3.3, 1, 0.35, 0.04)):
        p, rot = on_roof(x, side, f, 0.015)
        bb.oriented_box(Matrix.Translation(p) @ rot @ Matrix.Rotation(yaw, 4, "Z"), (1.4, 1.1, 0.03), roof)
    for x in (-2.6, 2.0):
        bb.box((x, oy, ridge + 0.32), (0.9, 0.5, 0.22), roof)
        bb.box((x, oy, ridge + 0.47), (1.05, 0.66, 0.06), roof)
    with slots_as(b, trim=roof):
        kit.chimney(b, -5.5, oy + 1.0, top - 0.3, ridge + 0.95, 0.64)
    # 炉管：每间宿舍一只铁炉，管口带防雨帽与拉线。
    for x in (-1.2, 3.6):
        p, _ = on_roof(x, 1, 0.55)
        pipe_top = 5.0
        bb.cone_between((p.x, p.y, p.z - 0.12), (p.x, p.y, p.z + 0.2), 0.3, 0.15, roof, 12)
        bb.cylinder((p.x, p.y, p.z - 0.3), 0.12, pipe_top - p.z + 0.3, roof, 12)
        for z in (p.z + 0.6, pipe_top - 0.35):
            bb.cylinder((p.x, p.y, z), 0.145, 0.06, roof, 12)
        for k in range(3):
            a = 2 * math.pi * k / 3
            bb.tube_between((p.x + math.cos(a) * 0.1, p.y + math.sin(a) * 0.1, pipe_top - 0.02),
                            (p.x + math.cos(a) * 0.22, p.y + math.sin(a) * 0.22, pipe_top + 0.15), 0.015, roof, 4)
        lathe(b, (p.x, p.y, pipe_top + 0.14), ((0.32, 0.0), (0.0, 0.16)), roof, 12)
        for q in (on_roof(x - 0.9, 1, 0.3)[0], on_roof(x + 0.9, 1, 0.3)[0], on_roof(x, 1, 0.97)[0]):
            bb.tube_between((p.x, p.y, pipe_top - 0.4), q, 0.008, roof, 4, caps=False)
        b.soot_points.append((p.x, p.y, pipe_top + 0.2))
    # 避风门斗：铁皮包木骨小间，门开在东侧，避开迎面风。
    vx, vy0, vy1 = 1.3, front_y, -3.0
    bb.box((0, (vy0 + vy1) / 2 - 0.05, plinth / 2), (2 * vx + 0.2, vy0 - vy1 + 0.3, plinth), wall)
    with slots_as(b, wall=roof):
        kit.wall_segment(b, (-vx, vy1), (vx, vy1), plinth, 2.05, 0.12, [Opening(vx, 0.6, 1.1, 0.55)])
        kit.wall_segment(b, (vx, vy1), (vx, vy0), plinth, 2.05, 0.12, [Opening(0.75, 0.9, 0.0, 1.9, "door")])
        kit.wall_segment(b, (-vx, vy0), (-vx, vy1), plinth, 2.05, 0.12)
    for x in (-vx, vx):
        bb.box((x, vy1, plinth + 1.02), (0.14, 0.14, 2.05), trim)
    kit.shed_roof(b, 2 * vx, vy0 - vy1, plinth + 2.05, 0.3, overhang=0.2, origin=(0, (vy0 + vy1) / 2))
    beam(b, (vx, -2.3, 2.15), (vx + 0.35, -2.3, 2.15), 0.05, 0.05, roof)
    hanging_lamp(b, vx + 0.32, -2.3, 2.15, 0.12, roof)
    bb.box((vx + 0.35, -2.3, 0.08), (0.6, 1.0, 0.16), wall)
    # 西侧门雨棚、前檐天沟与落水管、墙面拉杆锚板。
    kit.awning(b, (-hw, oy + half - 2.6, 0), 1.6, 0.55, plinth + 2.3, math.pi / 2, 0.25)
    bb.tube_between((-hw - 0.3, front_y - 0.46, eave_z - 0.06), (hw + 0.3, front_y - 0.46, eave_z - 0.06), 0.07, roof, 8)
    for x in (-hw - 0.22, hw + 0.22):
        bb.tube_between((x, front_y - 0.46, eave_z - 0.06), (x, front_y - 0.46, 0.25), 0.05, roof, 8)
        bb.tube_between((x, front_y - 0.46, 0.25), (x, front_y - 0.66, 0.12), 0.05, roof, 8)
    for x in (-4.95, -1.65, 1.65, 4.95):
        for y in (front_y - 0.02, oy + half + 0.02):
            for tilt in (math.pi / 4, -math.pi / 4):
                bb.oriented_box(Matrix.Translation((x, y, top - 0.5)) @ Matrix.Rotation(tilt, 4, "Y"), (0.36, 0.04, 0.07), roof)
    # 檐下柴垛（炉子的燃料）、长凳、雨水桶。
    for x in (-6.25, -4.75):
        bb.box((x, front_y - 0.42, 0.05), (0.12, 0.6, 0.1), trim)
    for row, count in enumerate((9, 9, 8, 7)):
        z = 0.2 + row * 0.19
        for i in range(count):
            r = rng.uniform(0.085, 0.105)
            x = -6.4 + (row % 2) * 0.1 + i * 0.21 + rng.uniform(-0.02, 0.02)
            bb.tube_between((x, front_y - 0.66 + rng.uniform(-0.04, 0.04), z), (x, front_y - 0.18, z), r, trim, 8)
    bb.box((4.2, front_y - 0.35, 0.42), (2.0, 0.36, 0.06), trim)
    for x in (3.4, 5.0):
        bb.box((x, front_y - 0.35, 0.2), (0.08, 0.3, 0.4), trim)
    barrel(b, hw + 0.25, front_y - 0.95, 0.0, 0.3, 0.85, trim, roof)
    obj = kit.finalize(b, uv_meters=2.5)
    check_bounds(obj, 14.5, 6.5)
    return obj


# ---------------------------------------------------------------------------
# 隔离所
# ---------------------------------------------------------------------------

def _stripes(b: Building, origin, along, count: int, size, colors) -> None:
    """红白相间警示条：沿 along 方向排 count 块，颜色在 colors 两槽间交替。"""
    origin, along = Vector(origin), Vector(along)
    for i in range(count):
        b.builder.box(tuple(origin + along * i), size, colors[i % 2])


def quarantine():
    """隔离所：外环疾病隔离（6.5×14.5，短边朝街）。混凝土下层 + 铁皮上层的封闭长楼、前置消毒间、红白警示条、
    屋面通风帽与负压排风管、带倒刺铁丝的栅栏小院与警示灯门柱。"""
    wall, roof, trim, warn = register("quarantine", ("wall", "trim.architecture.concrete", (0.6, 0.61, 0.6), 2.5),
                                      ("roof", "trim.metal.corrugated", (0.56, 0.61, 0.64), 2.0, 1.0),
                                      ("trim", "trim.metal.painted", (0.76, 0.77, 0.74), 1.5, 1.0),
                                      ("warn", "trim.metal.painted", (0.62, 0.16, 0.13), 1.0, 1.0))
    b = new_building("quarantine", (wall, roof, trim, warn))
    bb = b.builder
    width, y0, y1, plinth, ground_h, upper_h = 5.6, -3.9, 7.0, 0.4, 3.0, 2.7
    depth, oy, hw = y1 - y0, (y0 + y1) / 2, width / 2
    window_y = (-2.3, 0.1, 2.5, 4.9)
    east = [o - y0 for o in window_y]
    west = [y1 - o for o in window_y]
    top0 = kit.shell(b, width, depth, 1, ground_h, {
        "south": [Opening(hw, 1.2, 0.0, 2.2, "door")],
        "east": [Opening(o, 0.9, 1.5, 0.9) for o in east] + [Opening(10.0, 1.0, 0.0, 2.1, "door")],
        "north": [Opening(hw, 0.9, 1.6, 0.6, "vent")],
        "west": [Opening(o, 0.9, 1.5, 0.9) for o in west],
    }, thickness=0.3, plinth=plinth, origin=(0, oy))
    bb.box((0, oy, top0 + 0.05), (width + 0.18, depth + 0.18, 0.22), wall)
    z_up = top0 + 0.16
    upper_y = (-2.3, 1.3, 4.9)
    with slots_as(b, wall=roof):
        corners = [(-hw, y0), (hw, y0), (hw, y1), (-hw, y1)]
        sides = [[Opening(hw, 1.0, 0.9, 0.8)], [Opening(o - y0, 0.7, 0.9, 0.9) for o in upper_y],
                 [], [Opening(y1 - o, 0.7, 0.9, 0.9) for o in upper_y]]
        for i in range(4):
            kit.wall_segment(b, corners[i], corners[(i + 1) % 4], z_up, upper_h, 0.2, sides[i])
        top = z_up + upper_h
        ridge = kit.gable_roof(b, width, depth, top, 14, overhang=0.25, thickness=0.12, ridge_along_x=False, origin=(0, oy))
    for cx, cy in corners:
        bb.box((cx, cy, z_up + upper_h / 2), (0.16, 0.16, upper_h), trim)
    # 下层窗加竖向铁栅（封闭隔离）。
    for side in (1, -1):
        for y in window_y:
            for d in (-0.28, 0.0, 0.28):
                bb.tube_between((side * (hw + 0.06), y + d, plinth + 1.5), (side * (hw + 0.06), y + d, plinth + 2.4), 0.018, trim, 6)
    # 红白警示条：上层正立面横带、四角护角。
    _stripes(b, (-hw + 0.25, y0 - 0.03, top - 0.55), (0.5, 0, 0), 11, (0.5, 0.05, 0.3), (warn, trim))
    for cx, cy in corners[:2]:
        _stripes(b, (cx + math.copysign(0.02, cx), cy + math.copysign(0.02, cy), plinth + 0.15), (0, 0, 0.3), 4, (0.4, 0.4, 0.3), (warn, trim))
    # 消毒间：混凝土小间，门框红白警示，顶上药液罐与喷淋管，门前脚踏消毒槽。
    dy = -4.9
    top_d = kit.shell(b, 3.4, 2.0, 1, 2.6, {"south": [Opening(1.7, 1.2, 0.0, 2.1, "door")]}, thickness=0.25, plinth=plinth, origin=(0, dy))
    kit.flat_roof(b, 3.4, 2.0, top_d, parapet=0.3, origin=(0, dy))
    for x in (-0.82, 0.82):
        _stripes(b, (x, -5.93, plinth + 0.15), (0, 0, 0.3), 7, (0.2, 0.05, 0.3), (warn, trim))
    _stripes(b, (-0.75, -5.93, plinth + 2.25), (0.3, 0, 0), 6, (0.3, 0.05, 0.22), (trim, warn))
    bb.box((0, -6.35, 0.05), (1.6, 0.7, 0.1), trim)
    bb.box((0, -6.35, 0.1), (1.4, 0.5, 0.02), roof)
    tank = Matrix.Translation((0.3, dy + 0.1, top_d + 0.75)) @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -0.8))
    lathe(b, tank, ((0.0, 0.0), (0.3, 0.06), (0.4, 0.2), (0.4, 1.4), (0.3, 1.54), (0.0, 1.6)), roof, 14)
    for x in (-0.25, 0.85):
        bb.box((x, dy + 0.1, top_d + 0.42), (0.12, 0.7, 0.5), trim)
    kit.pipe_run(b, [(-0.6, dy + 0.1, top_d + 0.75), (-1.2, dy + 0.1, top_d + 0.75), (-1.2, -5.95, top_d + 0.2), (-1.2, -6.05, plinth + 2.3)], 0.05)
    bb.tube_between((-1.2, -6.05, plinth + 2.3), (1.0, -6.05, plinth + 2.3), 0.04, trim, 8)
    for x in (-0.6, 0.0, 0.6):
        bb.cone_between((x, -6.05, plinth + 2.27), (x, -6.05, plinth + 2.14), 0.03, 0.07, trim, 8)
    bb.cylinder((1.85, dy, 1.0), 0.05, 0.2, trim, 8)
    lathe(b, Matrix.Translation((1.95, dy, 1.1)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), ((0.32, 0.0), (0.32, 0.04), (0.16, 0.06), (0.16, 0.26),
                                                                                       (0.32, 0.28), (0.32, 0.32)), warn, 14)
    # 屋面：蘑菇形通风帽 + 两根负压排风管 + 外墙方风管。
    for y in (-2.2, -0.2, 1.8, 3.8):
        lathe(b, (0, y, ridge), ((0.2, 0.0), (0.2, 0.42), (0.36, 0.47), (0.36, 0.59), (0.22, 0.72), (0.0, 0.77)), roof, 12)
    stack_top = ridge + 0.75
    for x, y in ((-1.4, 5.6), (1.4, 5.6)):
        bb.cylinder((x, y, top + 0.2), 0.24, stack_top - top - 0.2, roof, 14)
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.5
            bb.tube_between((x + math.cos(a) * 0.2, y + math.sin(a) * 0.2, stack_top - 0.05), (x + math.cos(a) * 0.36, y + math.sin(a) * 0.36, stack_top + 0.18), 0.015, trim, 4)
        lathe(b, (x, y, stack_top + 0.15), ((0.5, 0.0), (0.5, 0.03), (0.0, 0.26)), roof, 14)
        b.soot_points.append((x, y, stack_top + 0.3))
    duct_x = hw + 0.2
    bb.box((duct_x, 5.5, (z_up + 0.4 + top + 0.93) / 2), (0.36, 0.36, top + 0.53 - z_up), roof)
    for z in (z_up + 0.5, z_up + 1.4, z_up + 2.3):
        bb.box((duct_x, 5.5, z), (0.44, 0.44, 0.06), trim)
    bb.box(((duct_x + 1.4) / 2, 5.5, top + 0.75), (duct_x - 1.4 + 0.36, 0.36, 0.36), roof)
    # 警示灯（红色灯罩，夜间亮）。
    bb.cylinder((1.3, -5.6, top_d + 0.3), 0.12, 0.12, warn, 10)
    b.mark_glass(lathe(b, (1.3, -5.6, top_d + 0.42), ((0.1, 0.0), (0.1, 0.12), (0.0, 0.2)), warn, 10))
    # 栅栏小院：方钢立柱 + 三道横杆 + 密竖条网 + 内倾倒刺铁丝；中间双开门与红白门柱。
    fy, fx, fh = -7.08, 3.1, 2.1
    bb.box((0, (fy + y0) / 2, 0.03), (2 * fx, y0 - fy, 0.06), wall)
    runs = [((-fx, y0 - 0.1), (-fx, fy)), ((-fx, fy), (-0.85, fy)), ((0.85, fy), (fx, fy)), ((fx, fy), (fx, y0 - 0.1))]
    for (ax, ay), (cx, cy) in runs:
        a, c = Vector((ax, ay, fh)), Vector((cx, cy, fh))
        inward = Vector((-math.copysign(0.25, ax) if ax == cx else 0.0, 0.25 if ay == cy else 0.0, 0.3))
        length = (c - a).length
        posts = max(1, round(length / 1.1))
        for i in range(posts + 1):
            p = a.lerp(c, i / posts)
            bb.box((p.x, p.y, fh / 2), (0.08, 0.08, fh), trim)
            bb.tube_between(p, p + inward, 0.015, trim, 4)
        for z in (0.15, fh * 0.5, fh - 0.05):
            bb.tube_between((ax, ay, z), (cx, cy, z), 0.025, trim, 6)
        bars = int(length / 0.24)
        for t in range(bars):
            p = a.lerp(c, (t + 0.5) / bars)
            bb.tube_between((p.x, p.y, 0.15), (p.x, p.y, fh - 0.05), 0.007, trim, 4, caps=False)
        for k in (0.55, 0.9):
            bb.tube_between(a + inward * k, c + inward * k, 0.006, trim, 4, caps=False)
    for x in (-0.85, 0.85):
        _stripes(b, (x, fy, 0.25), (0, 0, 0.5), 5, (0.16, 0.16, 0.5), (warn, trim))
        bb.box((x, fy, 2.55), (0.2, 0.2, 0.1), trim)
    for side in (-1, 1):
        x0, x1 = side * 0.78, side * 0.04
        for z in (0.2, 1.9):
            bb.tube_between((x0, fy, z), (x1, fy, z), 0.025, trim, 6)
        bb.tube_between((x1, fy, 0.2), (x1, fy, 1.9), 0.025, trim, 6)
        bb.tube_between((x0, fy, 0.2), (x1, fy, 1.9), 0.02, trim, 6)
        for t in range(1, 6):
            x = x0 + (x1 - x0) * t / 6
            bb.tube_between((x, fy, 0.2), (x, fy, 1.9), 0.007, trim, 4, caps=False)
    bb.cylinder((-0.85, fy, 2.6), 0.1, 0.1, warn, 10)
    b.mark_glass(lathe(b, (-0.85, fy, 2.7), ((0.09, 0.0), (0.09, 0.1), (0.0, 0.17)), warn, 10))
    # 院内：长凳、两只封口药桶。
    bb.box((-2.2, -6.3, 0.45), (0.4, 1.6, 0.06), trim)
    for y in (-6.9, -5.7):
        bb.box((-2.2, y, 0.22), (0.36, 0.06, 0.44), trim)
    for x, y in ((2.45, -6.6), (2.45, -5.95)):
        barrel(b, x, y, 0.06, 0.28, 0.85, warn, trim)
    obj = kit.finalize(b, uv_meters=2.5, rust_height=2.2)
    check_bounds(obj, 6.5, 14.5)
    return obj
