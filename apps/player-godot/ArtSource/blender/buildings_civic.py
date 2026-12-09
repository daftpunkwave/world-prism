"""民生与行政类建筑：居所、密集居所、议事厅、医务所、公库食堂、广播站。

核心职责：用 kit_architecture 的构件按剪影记忆点拼装各类建筑（居所=坡顶带烟囱与晾衣绳、议事厅=四坡顶+钟楼+五面旗、
          医务所=病床大窗与屋顶水箱、食堂=长雨棚与排队栏、广播站=三节铁塔与喇叭阵）。
交互契约：每个函数返回已收尾的 Blender 对象，名称为 bld.<type>.<tier>.lod0；材质名为 mat.bld.<type>.<slot> 并登记表面族与色调。
约束与禁忌：升级不做整体放大；文字不可读；尺寸遵守门 1×2.1、窗 1.2×1.4、层高 3–3.2 米与 1 米网格。
"""

from __future__ import annotations

import math

import kit_architecture as kit
import wp_blender as wp
from kit_architecture import Building, Opening


def slots(asset: str, wall: tuple, roof: tuple, trim: tuple) -> tuple[str, str, str]:
    """登记三个材质槽：每个参数为 (surface, tint, uvMeters[, metallic])。"""
    names = []
    for slot, spec in (("wall", wall), ("roof", roof), ("trim", trim)):
        surface, tint, uv = spec[:3]
        metallic = spec[3] if len(spec) > 3 else None
        names.append(wp.bind_surface(f"mat.bld.{asset}.{slot}", surface, tint, uv, metallic))
    return names[0], names[1], names[2]


def row(length: float, count: int, width: float = 1.2, sill: float = 0.9, height: float = 1.4, kind: str = "window",
        door_index: int | None = None) -> list[Opening]:
    spacing = length / count
    openings = []
    for i in range(count):
        offset = spacing * (i + 0.5)
        if door_index is not None and i == door_index:
            openings.append(Opening(offset, 1.0, 0.0, 2.1, "door"))
        else:
            openings.append(Opening(offset, width, sill, height, kind))
    return openings


def housing(variant: str = "a", tier: int = 1):
    """居所：1×1 地块（8×8 米）内的坡顶小屋；二级加一层与外梯，三级加阁楼窗与第二根烟囱。"""
    asset = "housing"
    if variant == "a":
        wall, roof, trim = slots(f"{asset}-{variant}", ("trim.architecture.plaster", (0.74, 0.71, 0.66), 2.5),
                                 ("trim.architecture.roof-slate", (0.62, 0.64, 0.68), 2.0), ("trim.wood.planks", (0.46, 0.4, 0.34), 1.5))
    else:
        wall, roof, trim = slots(f"{asset}-{variant}", ("trim.wood.planks", (0.55, 0.52, 0.48), 2.0),
                                 ("trim.metal.corrugated", (0.72, 0.66, 0.6), 2.0, 1.0), ("trim.metal.painted", (0.42, 0.5, 0.48), 1.5, 1.0))
    b = Building(f"bld.{asset}-{variant}.t{tier}.lod0", wall, roof, trim)
    width, depth = 6.4, 5.6
    floors = 1 if tier == 1 else 2
    openings = {
        "south": row(width, 3, door_index=1),
        "east": row(depth, 2, width=1.0),
        "north": row(width, 2),
        "west": row(depth, 1, kind="shutter"),
    }
    top = kit.shell(b, width, depth, floors, 3.2, openings)
    ridge = kit.gable_roof(b, width, depth, top, 38 if variant == "a" else 28)
    kit.chimney(b, width / 2 - 1.1, 0.9, top - 0.4, ridge + 0.9, 0.62, pots=2 if tier >= 3 else 1)
    if tier >= 3:
        kit.chimney(b, -width / 2 + 1.0, -0.8, top - 0.4, ridge + 0.6, 0.5)
    kit.awning(b, (0.0, -depth / 2, 0), 2.2, 1.0, 2.6, math.pi, 0.3)
    kit.clothesline(b, (-width / 2 - 0.2, -depth / 2 - 1.6, 2.2), (-width / 2 - 3.2, depth / 2 - 0.4, 2.3), cloths=4)
    b.builder.box((-width / 2 - 3.2, depth / 2 - 0.4, 1.15), (0.1, 0.1, 2.3), trim)
    b.builder.box((-width / 2 - 0.2, -depth / 2 - 1.6, 1.1), (0.1, 0.1, 2.2), trim)
    if tier >= 2:
        kit.ladder(b, (width / 2 + 0.35, -1.0, 0.35), 3.4, math.pi / 2)
        kit.railing(b, [(width / 2 + 0.1, -2.2, 3.55), (width / 2 + 1.2, -2.2, 3.55), (width / 2 + 1.2, 0.6, 3.55)])
        b.builder.box((width / 2 + 0.65, -0.8, 3.5), (1.1, 2.9, 0.1), trim)
    kit.pipe_run(b, [(width / 2 + 0.08, -depth / 2 + 0.3, top + 0.1), (width / 2 + 0.08, -depth / 2 + 0.3, 0.3)], 0.06)
    return kit.finalize(b, uv_meters=2.5)


def housing_dense(tier: int = 1):
    """密集居所：2×1 地块，三层平顶与外挂铁廊；二级加第四层。"""
    asset = "housing-dense"
    wall, roof, trim = slots(asset, ("trim.architecture.concrete", (0.7, 0.69, 0.66), 3.0),
                             ("trim.architecture.concrete", (0.45, 0.45, 0.45), 3.0), ("trim.metal.rust-plate", (0.62, 0.55, 0.5), 1.5, 1.0))
    b = Building(f"bld.{asset}.t{tier}.lod0", wall, roof, trim)
    width, depth = 14.0, 6.4
    floors = 3 if tier == 1 else 4
    per_floor = [row(width, 4, door_index=1 if f == 0 else None) for f in range(floors)]
    openings = {"south": per_floor, "north": [row(width, 4) for _ in range(floors)], "east": row(depth, 1, width=0.9), "west": row(depth, 1, width=0.9)}
    top = kit.shell(b, width, depth, floors, 3.0, openings)
    kit.flat_roof(b, width, depth, top)
    for f in range(1, floors):
        z = 0.35 + f * 3.0
        b.builder.box((0, -depth / 2 - 0.75, z - 0.05), (width + 0.6, 1.5, 0.12), trim)
        kit.railing(b, [(-width / 2 - 0.3, -depth / 2 - 1.5, z), (width / 2 + 0.3, -depth / 2 - 1.5, z)], 1.0, 2.4)
        for x in (-width / 2 - 0.2, width / 2 + 0.2):
            b.builder.tube_between((x, -depth / 2 - 1.45, 0.3), (x, -depth / 2 - 1.45, z), 0.06, trim, 8)
    kit.ladder(b, (-width / 2 - 0.35, -depth / 2 - 1.1, 0.3), 3.0 * (floors - 1) + 0.2, math.pi / 2, 0.6)
    for x in (-4.0, 4.5):
        kit.chimney(b, x, 1.6, top - 0.2, top + 2.2, 0.55)
    kit.vent_cap(b, 0.5, 1.0, top + 0.2)
    return kit.finalize(b, uv_meters=3.0)


def council_hall():
    """议事厅：3×2 地块（24×16 米），四坡主屋顶 + 钟楼 + 五面旗 + 柱廊与台阶；唯一暖色室内场景的外壳。"""
    asset = "council-hall"
    wall, roof, trim = slots(asset, ("trim.architecture.stone-block", (0.78, 0.74, 0.68), 3.0),
                             ("trim.architecture.roof-slate", (0.5, 0.53, 0.58), 2.2), ("trim.metal.copper", (0.52, 0.72, 0.62), 1.5, 1.0))
    b = Building("bld.council-hall.t1.lod0", wall, roof, trim)
    width, depth = 20.0, 12.0
    tall = [Opening(o.offset, 1.6, 1.2, 3.6, "window") for o in row(width, 6)]
    tall[2] = Opening(tall[2].offset + 1.6, 2.2, 0.0, 3.2, "door")
    tall[3] = Opening(tall[3].offset - 1.6, 1.6, 1.2, 3.6, "window")
    openings = {"south": tall, "north": [Opening(o.offset, 1.6, 1.2, 3.6) for o in row(width, 6)],
                "east": [Opening(o.offset, 1.6, 1.2, 3.6) for o in row(depth, 3)], "west": [Opening(o.offset, 1.6, 1.2, 3.6) for o in row(depth, 3)]}
    top = kit.shell(b, width, depth, 1, 6.2, openings, thickness=0.5, plinth=0.8)
    b.builder.box((0, 0, top + 0.2), (width + 0.6, depth + 0.6, 0.4), trim)
    kit.hip_roof(b, width + 0.4, depth + 0.4, top + 0.4, 42, overhang=0.9)
    # 钟楼：方塔贯出屋顶，顶部尖顶与钟洞。
    tower_x, tower_y = width / 2 - 3.0, depth / 2 - 2.5
    b.builder.box((tower_x, tower_y, 9.5), (3.4, 3.4, 19.0), wall)
    for side in range(4):
        angle = side * math.pi / 2
        cx = tower_x + math.cos(angle) * 1.72
        cy = tower_y + math.sin(angle) * 1.72
        b.builder.box((cx, cy, 16.6), (0.9 if side % 2 else 0.12, 0.12 if side % 2 else 0.9, 2.2), trim)
    b.builder.box((tower_x, tower_y, 19.15), (3.9, 3.9, 0.3), trim)
    b.builder.cylinder((tower_x, tower_y, 19.3), 2.55, 4.6, roof, 4, radius_top=0.05)
    b.builder.cylinder((tower_x, tower_y, 23.8), 0.06, 1.6, trim, 6)
    b.builder.cylinder((tower_x, tower_y, 15.6), 0.75, 1.0, trim, 14, radius_top=0.45)
    # 柱廊：门前四柱、檐与三级台阶。
    portico_y = -depth / 2 - 2.4
    for i, x in enumerate((-3.6, -1.2, 1.2, 3.6)):
        b.builder.cylinder((x + 1.6, portico_y, 0.8), 0.32, 5.4, wall, 16)
        b.builder.box((x + 1.6, portico_y, 6.3), (0.85, 0.85, 0.3), wall)
    b.builder.box((1.6, portico_y + 0.9, 6.6), (9.4, 3.6, 0.5), wall)
    kit.gable_roof(b, 9.4, 3.6, 6.85, 24, overhang=0.3, ridge_along_x=False, origin=(1.6, portico_y + 0.9))
    for step in range(3):
        b.builder.box((1.6, portico_y - 0.9 - step * 0.45, 0.8 - (step + 1) * 0.26 + 0.13), (9.0 + step * 0.9, 1.4, 0.26), wall)
    # 五面旗：门前一排旗杆，旗面由引擎替换为五派旗布。
    for i in range(5):
        x = -8.0 + i * 4.0
        y = portico_y - 4.6
        b.builder.cylinder((x, y, 0.0), 0.5, 0.5, wall, 10)
        b.builder.cylinder((x, y, 0.5), 0.07, 9.5, trim, 8)
        b.builder.cylinder((x, y, 10.0), 0.12, 0.2, trim, 8)
    b.soot_points.append((tower_x, tower_y, 20.0))
    return kit.finalize(b, uv_meters=3.0, bevel_width=0.02)


def clinic(tier: int = 1):
    """医务所（野战医院）：2×1 地块长条楼，大面积病房窗、屋顶水箱、洗手池雨棚与帆布附棚。"""
    asset = "clinic"
    wall, roof, trim = slots(asset, ("trim.architecture.plaster", (0.82, 0.82, 0.8), 2.5),
                             ("trim.metal.corrugated", (0.7, 0.7, 0.7), 2.0, 1.0), ("trim.metal.painted", (0.78, 0.8, 0.8), 1.5, 1.0))
    b = Building(f"bld.{asset}.t{tier}.lod0", wall, roof, trim)
    width, depth = 15.0, 7.0
    ward = [Opening(o.offset, 1.8, 0.8, 1.7) for o in row(width, 5)]
    ward[2] = Opening(ward[2].offset, 1.6, 0.0, 2.3, "door")
    openings = {"south": ward, "north": [Opening(o.offset, 1.8, 0.8, 1.7) for o in row(width, 5)], "east": row(depth, 2), "west": row(depth, 1, door_index=0)}
    top = kit.shell(b, width, depth, 1, 3.6, openings)
    ridge = kit.gable_roof(b, width, depth, top, 20, overhang=0.6)
    # 屋顶水箱：钢架抬起的圆罐，是这栋楼的剪影记忆点。
    tx, ty, tz = 4.0, 0.8, ridge - 0.2
    for dx in (-0.9, 0.9):
        for dy in (-0.9, 0.9):
            b.builder.tube_between((tx + dx, ty + dy, top + 0.4), (tx + dx, ty + dy, tz + 1.4), 0.07, trim, 6)
    b.builder.box((tx, ty, tz + 1.45), (2.3, 2.3, 0.12), trim)
    b.builder.cylinder((tx, ty, tz + 1.5), 1.1, 2.0, trim, 18)
    b.builder.cylinder((tx, ty, tz + 3.5), 1.15, 0.35, trim, 18, radius_top=0.3)
    kit.pipe_run(b, [(tx - 1.0, ty, tz + 1.6), (width / 2 + 0.2, ty, tz + 1.6), (width / 2 + 0.2, ty, 1.2)], 0.07)
    # 门前洗手池雨棚。
    kit.awning(b, (0, -depth / 2, 0), 5.0, 2.2, 3.0, math.pi, 0.45)
    b.builder.box((-1.6, -depth / 2 - 1.2, 0.45), (2.2, 0.6, 0.9), trim)
    b.builder.box((-1.6, -depth / 2 - 1.2, 0.95), (2.0, 0.5, 0.1), trim)
    # 帆布附棚（伤员分诊）。
    b.builder.box((-width / 2 - 2.6, 0, 0.1), (5.0, 6.0, 0.2), wall)
    for x in (-width / 2 - 0.3, -width / 2 - 4.9):
        for y in (-2.8, 2.8):
            b.builder.tube_between((x, y, 0.2), (x, y, 2.6), 0.05, trim, 6)
    kit.gable_roof(b, 5.0, 6.0, 2.6, 25, overhang=0.2, thickness=0.04, ridge_along_x=False, origin=(-width / 2 - 2.6, 0))
    kit.chimney(b, -width / 2 + 2.0, -1.5, top - 0.3, ridge + 0.6, 0.45)
    return kit.finalize(b, uv_meters=2.5)


def canteen():
    """公库食堂：2×1 地块，长雨棚下的排队栏、粗烟囱与蒸汽口；“看谁在挨饿”的地方。"""
    asset = "canteen"
    wall, roof, trim = slots(asset, ("trim.architecture.plaster", (0.7, 0.66, 0.6), 2.5),
                             ("trim.architecture.roof-slate", (0.56, 0.56, 0.58), 2.0), ("trim.wood.planks", (0.5, 0.42, 0.34), 1.5))
    b = Building("bld.canteen.t1.lod0", wall, roof, trim)
    width, depth = 15.0, 7.5
    openings = {"south": row(width, 5, width=1.6, door_index=2), "north": row(width, 4), "east": row(depth, 2, door_index=1), "west": row(depth, 2)}
    top = kit.shell(b, width, depth, 1, 3.8, openings)
    ridge = kit.gable_roof(b, width, depth, top, 30)
    kit.chimney(b, 4.5, 1.2, top - 0.3, ridge + 2.2, 1.0, pots=2)
    kit.vent_cap(b, -3.0, 1.6, ridge - 1.5, 0.45, 1.1)
    kit.awning(b, (0, -depth / 2, 0), 12.0, 3.2, 3.2, math.pi, 0.6)
    for x in range(-5, 6, 2):
        b.builder.tube_between((x, -depth / 2 - 3.0, 0.0), (x, -depth / 2 - 3.0, 2.7), 0.06, trim, 6)
    for i in range(3):
        y = -depth / 2 - 4.5 - i * 1.0
        kit.railing(b, [(-5.5, y, 0.0), (5.5, y, 0.0)], 1.0, 2.2)
    b.builder.box((3.5, -depth / 2 - 1.2, 0.5), (2.4, 0.8, 1.0), trim)
    return kit.finalize(b, uv_meters=2.5)


def radio_station():
    """广播站：1×1 地块小屋 + 三节铁塔 + 喇叭阵；伊诺发布广播的地方。"""
    asset = "radio-station"
    wall, roof, trim = slots(asset, ("trim.architecture.concrete", (0.66, 0.66, 0.64), 2.5),
                             ("trim.metal.corrugated", (0.6, 0.6, 0.6), 2.0, 1.0), ("trim.metal.painted", (0.62, 0.36, 0.3), 1.0, 1.0))
    b = Building("bld.radio-station.t1.lod0", wall, roof, trim)
    width, depth = 4.8, 4.0
    top = kit.shell(b, width, depth, 1, 3.0, {"south": row(width, 2, door_index=0), "east": row(depth, 1), "west": row(depth, 1, kind="vent")})
    kit.shed_roof(b, width, depth, top, 0.6)
    base = (width / 2 + 2.4, 0.0)
    levels = [(0.0, 2.2), (8.0, 1.5), (15.0, 0.9), (21.0, 0.4)]
    for (z0, r0), (z1, r1) in zip(levels[:-1], levels[1:]):
        for k in range(4):
            a0 = math.pi / 4 + k * math.pi / 2
            a1 = a0
            p0 = (base[0] + math.cos(a0) * r0, base[1] + math.sin(a0) * r0, z0)
            p1 = (base[0] + math.cos(a1) * r1, base[1] + math.sin(a1) * r1, z1)
            b.builder.tube_between(p0, p1, 0.09, trim, 6)
            n0 = (base[0] + math.cos(a0 + math.pi / 2) * r0, base[1] + math.sin(a0 + math.pi / 2) * r0, z0)
            n1 = (base[0] + math.cos(a0 + math.pi / 2) * r1, base[1] + math.sin(a0 + math.pi / 2) * r1, z1)
            b.builder.tube_between(p0, n1, 0.045, trim, 6)
            b.builder.tube_between(p1, n0, 0.045, trim, 6)
        ring = [(base[0] + math.cos(math.pi / 4 + k * math.pi / 2) * r1, base[1] + math.sin(math.pi / 4 + k * math.pi / 2) * r1, z1) for k in range(5)]
        for p, q in zip(ring[:-1], ring[1:]):
            b.builder.tube_between(p, q, 0.05, trim, 6)
    b.builder.cylinder((base[0], base[1], 21.0), 0.06, 4.0, trim, 6)
    for k in range(4):
        angle = k * math.pi / 2
        hx, hy = base[0] + math.cos(angle) * 0.7, base[1] + math.sin(angle) * 0.7
        mouth = (base[0] + math.cos(angle) * 1.6, base[1] + math.sin(angle) * 1.6, 18.0)
        b.builder.tube_between((base[0], base[1], 18.4), (hx, hy, 18.25), 0.05, trim, 6)
        b.builder.cone_between((hx, hy, 18.25), mouth, 0.16, 0.42, trim, 12)
    return kit.finalize(b, uv_meters=2.5)
