"""生产、防务与外围类建筑：仓库、热站、哨塔、工坊、泵房、温室、战前档案库、隘口营地构件与道路关卡。

核心职责：按剪影记忆点拼装（仓=拱形铁皮盒、热站=粗烟囱+橙色散热片、哨塔=细高+探照灯、温室=斜玻璃顶、
          档案库=无窗混凝土+通风帽+铁门、营地=帆布帐与木栅、关卡=路障与警示灯）。
交互契约：每个函数返回已收尾对象 bld.<type>.<tier>.lod0 或 prop.<group>.<name>.<variant>；材质登记到绑定表。
约束与禁忌：热站散热片与关卡警示灯的发光由引擎参数驱动，几何中只标记位置；不写任何可读文字。
"""

from __future__ import annotations

import math

import kit_architecture as kit
from buildings_civic import row, slots
from kit_architecture import Building, Opening


def warehouse():
    """仓库（公库）：2×2 地块，拱形铁皮顶、双开大门、装卸台与侧面扶壁。"""
    wall, roof, trim = slots("warehouse", ("trim.architecture.concrete", (0.66, 0.65, 0.62), 3.0),
                             ("trim.metal.corrugated", (0.64, 0.6, 0.56), 2.0, 1.0), ("trim.metal.rust-plate", (0.6, 0.52, 0.46), 1.5, 1.0))
    b = Building("bld.warehouse.t1.lod0", wall, roof, trim)
    width, depth = 13.0, 15.0
    side = [Opening(o.offset, 1.4, 2.4, 0.9, "window") for o in row(depth, 5)]
    top = kit.shell(b, width, depth, 1, 4.6, {"east": side, "west": side, "south": [Opening(width / 2, 4.0, 0.0, 3.8, "door")],
                                               "north": [Opening(width / 2, 1.0, 0.0, 2.1, "door")]}, plinth=0.5)
    kit.arched_roof(b, width, depth, top, 3.6, 16)
    for y in (-depth / 2 + 3.5, 0.0, depth / 2 - 3.5):
        for x in (-width / 2 - 0.25, width / 2 + 0.25):
            b.builder.box((x, y, 1.6), (0.5, 0.6, 3.2), wall)
    b.builder.box((0, -depth / 2 - 1.6, 0.55), (7.0, 3.2, 1.1), wall)
    kit.railing(b, [(-3.4, -depth / 2 - 3.1, 1.1), (3.4, -depth / 2 - 3.1, 1.1)], 0.9, 1.7)
    for x in (-1.3, 1.3):
        b.builder.box((x, -depth / 2 + 0.05, 2.3), (1.9, 0.08, 3.6), trim)
    kit.vent_cap(b, 0.0, 2.0, top + 3.4, 0.4, 0.8)
    kit.pipe_run(b, [(width / 2 + 0.1, depth / 2 - 1.0, top + 1.5), (width / 2 + 0.1, depth / 2 - 1.0, 0.5)], 0.08)
    return kit.finalize(b, uv_meters=3.0)


def heat_station():
    """热站：1×1 地块，粗烟囱与外挂橙色散热片；散热片在 trim 槽中由着色器按 emissiveHeat 发热光。"""
    wall, roof, trim = slots("heat-station", ("trim.architecture.stone-block", (0.62, 0.52, 0.46), 2.5),
                             ("trim.metal.corrugated", (0.55, 0.53, 0.5), 2.0, 1.0), ("trim.metal.rust", (0.78, 0.5, 0.34), 1.0, 1.0))
    b = Building("bld.heat-station.t1.lod0", wall, roof, trim)
    width, depth = 6.5, 6.0
    top = kit.shell(b, width, depth, 1, 4.2, {"south": [Opening(width / 2, 1.2, 0.0, 2.2, "door")], "east": row(depth, 1, kind="vent"),
                                               "west": row(depth, 1, kind="vent"), "north": row(width, 2, width=0.9)})
    kit.shed_roof(b, width, depth, top, 1.0)
    b.builder.cylinder((1.6, 1.4, top - 0.5), 0.75, 11.0, wall, 18, cap_top=False)
    b.builder.cylinder((1.6, 1.4, top + 10.3), 0.9, 0.5, trim, 18, cap_top=False)
    b.soot_points.append((1.6, 1.4, top + 10.8))
    for i in range(7):
        x = -width / 2 + 0.7 + i * 0.85
        b.builder.box((x, -depth / 2 - 0.45, 2.6), (0.08, 0.7, 2.6), trim)
    b.builder.box((0, -depth / 2 - 0.45, 1.25), (width - 0.6, 0.8, 0.12), trim)
    b.builder.box((0, -depth / 2 - 0.45, 3.95), (width - 0.6, 0.8, 0.12), trim)
    kit.pipe_run(b, [(-width / 2 - 0.3, 0.0, 1.0), (-width / 2 - 0.3, 0.0, 0.4), (-width / 2 - 3.0, 0.0, 0.4)], 0.18)
    kit.pipe_run(b, [(width / 2 + 0.3, -1.0, 1.0), (width / 2 + 0.3, -1.0, 0.4), (width / 2 + 3.0, -1.0, 0.4)], 0.18)
    return kit.finalize(b, uv_meters=2.5)


def watchtower():
    """哨塔：细高木构 + 铁皮瞭望室 + 探照灯座与风铃；陆沉驻守的边环哨塔。"""
    wall, roof, trim = slots("watchtower", ("trim.wood.planks", (0.52, 0.47, 0.42), 2.0),
                             ("trim.metal.corrugated", (0.58, 0.56, 0.54), 2.0, 1.0), ("trim.metal.rust-plate", (0.56, 0.5, 0.46), 1.0, 1.0))
    b = Building("bld.watchtower.t1.lod0", wall, roof, trim)
    h = 11.0
    feet = [(-1.8, -1.8), (1.8, -1.8), (1.8, 1.8), (-1.8, 1.8)]
    top_ring = [(x * 0.62, y * 0.62) for x, y in feet]
    for (x0, y0), (x1, y1) in zip(feet, top_ring):
        b.builder.tube_between((x0, y0, 0.0), (x1, y1, h), 0.14, wall, 8)
    for level in (2.5, 5.5, 8.5):
        t = level / h
        ring = [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, level) for (x0, y0), (x1, y1) in zip(feet, top_ring)]
        for p, q in zip(ring, ring[1:] + ring[:1]):
            b.builder.tube_between(p, q, 0.08, wall, 6)
    for i in range(4):
        (x0, y0), (x1, y1) = feet[i], feet[(i + 1) % 4]
        b.builder.tube_between((x0, y0, 0.2), ((x1 * 0.62 + x0 * 0.38), (y1 * 0.62 + y0 * 0.38), 5.4), 0.06, wall, 6)
    b.builder.box((0, 0, h + 0.1), (3.2, 3.2, 0.2), wall)
    for sx, sy, w, d in ((0, -1.5, 3.0, 0.1), (0, 1.5, 3.0, 0.1), (-1.5, 0, 0.1, 3.0), (1.5, 0, 0.1, 3.0)):
        b.builder.box((sx, sy, h + 0.75), (w, d, 1.1), trim)
    for x, y in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)):
        b.builder.tube_between((x, y, h + 0.2), (x, y, h + 2.4), 0.06, wall, 6)
    kit.gable_roof(b, 3.6, 3.6, h + 2.4, 30, overhang=0.25, thickness=0.08)
    b.builder.cylinder((1.0, -1.7, h + 1.3), 0.08, 0.5, trim, 8)
    kit.ladder(b, (0.0, -1.95, 0.0), h + 0.1, 0.0, 0.55)
    return kit.finalize(b, uv_meters=2.0)


def workshop():
    """工坊：2×1 地块，锯齿顶、外挂皮带轮、烟囱与料架。"""
    wall, roof, trim = slots("workshop", ("trim.architecture.stone-block", (0.6, 0.55, 0.52), 2.5),
                             ("trim.metal.corrugated", (0.6, 0.58, 0.56), 2.0, 1.0), ("trim.metal.rust-plate", (0.58, 0.5, 0.44), 1.5, 1.0))
    b = Building("bld.workshop.t1.lod0", wall, roof, trim)
    width, depth = 14.0, 8.0
    top = kit.shell(b, width, depth, 1, 4.4, {"south": [Opening(3.0, 3.0, 0.0, 3.2, "door")] + [Opening(x, 1.4, 1.2, 1.6) for x in (7.0, 9.5, 12.0)],
                                               "north": row(width, 5), "east": row(depth, 2), "west": row(depth, 2)})
    # 锯齿顶：沿进深方向排列三道单坡，陡面朝北开天窗。
    teeth = 3
    for i in range(teeth):
        cy = -depth / 2 + depth / teeth * (i + 0.5)
        kit.shed_roof(b, width, depth / teeth - 0.05, top, 1.5, overhang=0.15, origin=(0, cy))
        glass = b.builder.box((0, cy + depth / teeth / 2 - 0.08, top + 0.75), (width - 0.4, 0.06, 1.3), b.trim)
        b.mark_glass(glass)
    kit.chimney(b, -width / 2 + 1.0, depth / 2 - 1.0, top - 0.2, top + 5.0, 0.8)
    b.builder.cylinder((width / 2 + 0.35, -1.0, 2.2), 1.0, 0.18, trim, 20)
    b.builder.tube_between((width / 2 + 0.35, -1.0, 2.3), (width / 2 - 0.2, -1.0, 2.3), 0.08, trim, 8)
    for i in range(3):
        y = depth / 2 + 1.2
        b.builder.box((-3.0 + i * 3.0, y, 0.9), (2.6, 1.2, 0.08), trim)
        b.builder.box((-3.0 + i * 3.0, y, 1.8), (2.6, 1.2, 0.08), trim)
        for x in (-4.2 + i * 3.0, -1.8 + i * 3.0):
            b.builder.tube_between((x, y - 0.55, 0.0), (x, y - 0.55, 2.2), 0.04, trim, 6)
            b.builder.tube_between((x, y + 0.55, 0.0), (x, y + 0.55, 2.2), 0.04, trim, 6)
    return kit.finalize(b, uv_meters=2.5)


def pump_house():
    """泵房（水闸控制）：半地下混凝土体量、粗管与闸阀轮、水痕；谷寻值守的地方。"""
    wall, roof, trim = slots("pump-house", ("trim.architecture.concrete", (0.62, 0.63, 0.62), 2.5),
                             ("trim.architecture.concrete", (0.46, 0.47, 0.47), 2.5), ("trim.metal.rust", (0.62, 0.46, 0.36), 1.0, 1.0))
    b = Building("bld.pump-house.t1.lod0", wall, roof, trim)
    width, depth = 7.5, 6.0
    top = kit.shell(b, width, depth, 1, 3.4, {"south": [Opening(2.0, 1.0, 0.0, 2.1, "door"), Opening(5.0, 1.2, 1.2, 1.0)],
                                               "east": row(depth, 1, kind="vent"), "north": row(width, 2, width=1.0)}, plinth=0.6)
    kit.flat_roof(b, width, depth, top, parapet=0.4)
    for y in (-1.2, 1.2):
        kit.pipe_run(b, [(-width / 2 - 0.1, y, 1.0), (-width / 2 - 4.0, y, 1.0), (-width / 2 - 4.0, y, -1.0)], 0.32, 1.5)
    for x in (-width / 2 - 2.0,):
        b.builder.cylinder((x, -1.2, 1.35), 0.08, 0.9, trim, 8)
        b.builder.cylinder((x, -1.2, 2.25), 0.5, 0.06, trim, 18, radius_top=0.5)
    kit.vent_cap(b, 1.5, 1.2, top + 0.2, 0.35, 0.7)
    kit.ladder(b, (width / 2 + 0.3, 1.0, 0.0), top + 0.4, math.pi / 2)
    return kit.finalize(b, uv_meters=2.5, rust_height=2.6)


def greenhouse():
    """温室：2×1 地块，混凝土矮墙 + 斜玻璃顶 + 补光灯杆；玻璃在夜里由着色器点亮成运转读数。"""
    wall, roof, trim = slots("greenhouse", ("trim.architecture.concrete", (0.6, 0.6, 0.58), 2.5),
                             ("trim.metal.painted", (0.36, 0.46, 0.4), 1.5, 1.0), ("trim.metal.painted", (0.4, 0.5, 0.44), 1.5, 1.0))
    b = Building("bld.greenhouse.t1.lod0", wall, roof, trim)
    width, depth = 14.0, 7.0
    kit.shell(b, width, depth, 1, 0.9, {"south": [Opening(width / 2, 1.0, 0.0, 0.9, "door")]}, plinth=0.25)
    base_z = 1.15
    rise = 3.2
    bays = 7
    for i in range(bays + 1):
        x = -width / 2 + i * width / bays
        b.builder.tube_between((x, -depth / 2, base_z), (x, depth / 2 - 0.6, base_z + rise), 0.05, trim, 6)
        b.builder.tube_between((x, depth / 2 - 0.6, base_z + rise), (x, depth / 2, base_z + rise - 0.5), 0.05, trim, 6)
        b.builder.tube_between((x, depth / 2, base_z), (x, depth / 2, base_z + rise - 0.5), 0.05, trim, 6)
    angle = math.atan2(rise, depth - 0.6)
    length = math.hypot(rise, depth - 0.6)
    from mathutils import Matrix
    pane = b.builder.oriented_box(Matrix.Translation((0, -0.3, base_z + rise / 2)) @ Matrix.Rotation(angle, 4, "X"), (width, length, 0.03), trim)
    b.mark_glass(pane)
    back = b.builder.box((0, depth / 2, base_z + (rise - 0.5) / 2), (width, 0.03, rise - 0.5), trim)
    b.mark_glass(back)
    for sx in (-1, 1):
        side = b.builder.box((sx * width / 2, 0.0, base_z + rise / 3), (0.03, depth, rise * 0.66), trim)
        b.mark_glass(side)
    for x in (-4.5, 0.0, 4.5):
        b.builder.tube_between((x, -depth / 2 - 0.6, 0.0), (x, -depth / 2 - 0.6, 3.4), 0.05, trim, 6)
        b.builder.box((x, -depth / 2 - 0.3, 3.4), (0.7, 0.6, 0.12), trim)
    kit.pipe_run(b, [(width / 2 + 0.3, depth / 2 - 0.5, 0.6), (width / 2 + 3.5, depth / 2 - 0.5, 0.6)], 0.12)
    return kit.finalize(b, uv_meters=2.5)


def archive_vault():
    """战前档案库：半埋入山体的无窗混凝土体量、通风帽群、厚重铁门与下沉坡道。"""
    wall, roof, trim = slots("archive-vault", ("trim.architecture.concrete", (0.6, 0.61, 0.6), 3.0),
                             ("trim.nature.moss", (0.5, 0.56, 0.46), 3.0), ("trim.metal.rust-plate", (0.5, 0.44, 0.4), 1.5, 1.0))
    b = Building("bld.archive-vault.t1.lod0", wall, roof, trim)
    width, depth, height = 18.0, 14.0, 5.5
    b.builder.box((0, 0, height / 2 - 1.0), (width, depth, height), wall)
    b.builder.box((0, 0.6, height - 0.6), (width - 1.2, depth - 2.4, 1.4), roof)
    for x in (-width / 2 + 0.6, width / 2 - 0.6):
        b.builder.box((x, -depth / 2 - 1.5, 0.6), (1.2, 3.0, 3.2), wall)
    b.builder.box((0, -depth / 2 - 0.5, 3.9), (8.0, 1.6, 0.6), wall)
    b.builder.box((0, -depth / 2 + 0.05, 1.2), (4.6, 0.3, 3.6), trim)
    for x in (-1.15, 1.15):
        b.builder.box((x, -depth / 2 - 0.12, 1.2), (2.2, 0.12, 3.4), trim)
    b.builder.cylinder((1.6, -depth / 2 - 0.25, 1.6), 0.38, 0.1, trim, 18)
    for i in range(6):
        b.builder.box((0, -depth / 2 - 2.0 - i * 0.7, -0.75 + i * 0.28), (4.4, 0.7, 0.28), wall)
    for x, y in ((-5.0, 2.0), (-1.0, 4.0), (4.0, 1.5), (6.0, 4.5)):
        kit.vent_cap(b, x, y, height - 1.0 + 0.7, 0.55, 1.2)
    b.builder.cylinder((-7.0, 5.0, height - 0.3), 0.05, 6.0, trim, 6)
    kit.railing(b, [(-2.2, -depth / 2 - 6.0, 0.9), (-2.2, -depth / 2 - 1.0, 0.9)], 0.9, 1.3)
    kit.railing(b, [(2.2, -depth / 2 - 6.0, 0.9), (2.2, -depth / 2 - 1.0, 0.9)], 0.9, 1.3)
    return kit.finalize(b, uv_meters=3.0, bevel_width=0.03, ground_z=-1.0, rust_height=3.0)


def tent(variant: str = "a"):
    """帆布帐（隘口营地、果园医疗点）：A 字帐带拉绳与地钉。"""
    wall, roof, trim = slots(f"tent-{variant}", ("trim.fabric.canvas", (0.62, 0.58, 0.5) if variant == "a" else (0.5, 0.52, 0.46), 1.5),
                             ("trim.fabric.canvas", (0.58, 0.54, 0.46) if variant == "a" else (0.46, 0.5, 0.44), 1.5),
                             ("trim.wood.planks", (0.46, 0.4, 0.34), 1.0))
    b = Building(f"prop.life.tent.{variant}", wall, roof, trim)
    width, depth, height = 4.2, 3.4, 2.4
    kit.gable_roof(b, width, depth, 0.15, math.degrees(math.atan2(height, depth / 2)), overhang=0.15, thickness=0.04)
    for x in (-width / 2, width / 2):
        b.builder.tube_between((x, 0, 0), (x, 0, height + 0.2), 0.04, trim, 6)
    for x in (-width / 2 - 0.2, width / 2 + 0.2):
        for y in (-depth / 2 - 0.9, depth / 2 + 0.9):
            b.builder.tube_between((x * 0.9, y * 0.6, height * 0.5), (x, y, 0.0), 0.01, trim, 4, caps=False)
            b.builder.box((x, y, 0.05), (0.06, 0.06, 0.2), trim)
    return kit.finalize(b, uv_meters=1.5, bevel_width=0.0)


def palisade(length: float = 10.0):
    """木栅墙段（隘口前哨）：削尖原木 + 横撑。"""
    wall, roof, trim = slots("palisade", ("trim.nature.bark", (0.55, 0.5, 0.44), 1.5), ("trim.wood.planks", (0.5, 0.44, 0.38), 1.0),
                             ("trim.metal.rust", (0.5, 0.42, 0.36), 1.0, 1.0))
    b = Building("prop.military.palisade.a", wall, roof, trim)
    count = int(length / 0.36)
    for i in range(count):
        x = -length / 2 + i * 0.36
        h = 3.0 + 0.35 * math.sin(i * 2.3)
        b.builder.cylinder((x, 0, -0.3), 0.17, h, wall, 8, cap_top=False)
        b.builder.cylinder((x, 0, h - 0.3), 0.17, 0.45, wall, 8, radius_top=0.02, cap_bottom=False)
    for z in (0.8, 2.1):
        b.builder.box((0, 0.22, z), (length, 0.16, 0.2), roof)
    return kit.finalize(b, uv_meters=1.5, bevel_width=0.0)


def checkpoint(faction_tint=(0.55, 0.62, 0.66)):
    """受控道路关卡：混凝土路障、横杆闸与警示灯柱；灯色由引擎按道路状态驱动。"""
    wall, roof, trim = slots("checkpoint", ("trim.architecture.concrete", (0.64, 0.64, 0.62), 2.0),
                             ("trim.metal.painted", faction_tint, 1.0, 1.0), ("trim.metal.rust-plate", (0.56, 0.5, 0.46), 1.0, 1.0))
    b = Building("prop.military.checkpoint.a", wall, roof, trim)
    for x in (-4.6, 4.6):
        b.builder.prism([(x - 0.9, -0.35), (x + 0.9, -0.35), (x + 0.9, 0.35), (x - 0.9, 0.35)], 0.0, 0.25, wall)
        b.builder.prism([(x - 0.8, -0.3), (x + 0.8, -0.3), (x + 0.8, 0.3), (x - 0.8, 0.3)], 0.25, 0.9, wall)
    b.builder.box((-3.4, 0, 0.8), (0.4, 0.4, 1.6), trim)
    b.builder.tube_between((-3.4, 0, 1.3), (3.6, 0, 1.3), 0.07, roof, 8)
    for x in (-5.8, 5.8):
        b.builder.tube_between((x, 0.6, 0.0), (x, 0.6, 3.2), 0.07, trim, 8)
        b.builder.cylinder((x, 0.6, 3.2), 0.22, 0.4, roof, 12)
    return kit.finalize(b, uv_meters=2.0)
