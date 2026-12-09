"""三处地标：灰港中继炉、旧堤水闸坝体（含可升降闸门）、泊星者降落锚。

核心职责：中继炉=石基八角鼓座 + 铆接铜炉身 + 一圈散热片 + 两层环形检修廊 + 桁架天线桅与天线环 + 输热铜管束；
          水闸=重力坝 + 中段四孔闸门（闸门为独立对象，可由引擎按分水读数升降）+ 启闭机房 + 渗漏第三段 + 果园引水闸；
          降落锚=半截轨道电梯塔柱 + 三足锚座 + 系缆 + 冷青光缝。
交互契约：地标材质槽上限 4；中继炉的 radiator 槽与 antenna 槽、锚区的 signal 槽由引擎按读数驱动发光；
          挂点空物体 socket.* 用于蒸汽、灯光与粒子附着。输出到 Assets/buildings/<asset>/ 与 Assets/environments/。
约束与禁忌：功率与分水状态只由服务端投影读数驱动显示，几何中不固化任何状态；不写可读文字。
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_architecture as kit  # noqa: E402；脚本先设置导入目录，再加载构建模块
import world_layout as wl  # noqa: E402；脚本先设置导入目录，再加载构建模块
import wp_blender as wp  # noqa: E402；脚本先设置导入目录，再加载构建模块
from kit_architecture import Building  # noqa: E402；脚本先设置导入目录，再加载构建模块


def socket(name: str, location, parent=None):
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "SPHERE"
    empty.empty_display_size = 0.5
    empty.location = location
    wp.link(empty)
    if parent is not None:
        empty.parent = parent
    return empty


def relay_furnace():
    names = [
        wp.bind_surface("mat.bld.relay-furnace.wall", "trim.architecture.stone-block", (0.66, 0.64, 0.6), 3.0),
        wp.bind_surface("mat.bld.relay-furnace.trim", "trim.metal.copper", (0.5, 0.7, 0.62), 2.0, 1.0, patina=0.65),
        wp.bind_surface("mat.bld.relay-furnace.radiator", "trim.metal.rust-plate", (0.62, 0.5, 0.42), 1.5, 1.0, role="radiator"),
        wp.bind_surface("mat.bld.relay-furnace.antenna", "trim.metal.painted", (0.7, 0.74, 0.76), 1.0, 1.0, role="signal"),
    ]
    wall, trim, radiator, antenna = names
    b = Building("bld.relay-furnace.t1.lod0", wall, trim, trim)
    bb = b.builder
    bb.slots.extend([radiator, antenna])
    # 八角石基与南向台阶。
    bb.cylinder((0, 0, 0), 10.0, 1.2, wall, 8)
    bb.cylinder((0, 0, 1.2), 9.0, 2.0, wall, 8)
    for i in range(4):
        bb.box((0, -10.2 - i * 0.55, 1.05 - i * 0.3), (6.0, 0.6, 0.3 + (3 - i) * 0.3 + 0.3), wall)
    # 鼓座：八边形墙体、转角扶壁、炉门拱洞。
    bb.cylinder((0, 0, 3.2), 7.2, 7.0, wall, 8, cap_top=False)
    for k in range(8):
        a = (k + 0.5) * math.pi / 4
        bb.oriented_box(Matrix.Translation((math.cos(a) * 7.3, math.sin(a) * 7.3, 6.2)) @ Matrix.Rotation(a, 4, "Z"), (1.4, 1.0, 6.0), wall)
        bb.oriented_box(Matrix.Translation((math.cos(a) * 7.6, math.sin(a) * 7.6, 3.6)) @ Matrix.Rotation(a, 4, "Z"), (1.8, 1.4, 0.8), wall)
    door_angle = -math.pi / 2
    door = Matrix.Translation((math.cos(door_angle) * 6.6, math.sin(door_angle) * 6.6, 5.2)) @ Matrix.Rotation(door_angle - math.pi / 2, 4, "Z")
    bb.oriented_box(door, (3.0, 1.4, 4.0), trim)
    bb.oriented_box(door @ Matrix.Translation((0, -0.7, 0)), (2.4, 0.2, 3.4), radiator)
    bb.box((0, 0, 10.3), (15.8, 15.8, 0.4), wall)
    # 下层检修廊。
    ring = [(math.cos(t) * 8.6, math.sin(t) * 8.6, 10.5) for t in (2 * math.pi * i / 24 for i in range(25))]
    kit.railing(b, ring, 1.1, 2.4)
    # 炉身：铆接铜壳 + 环箍；散热片一圈。
    bb.cylinder((0, 0, 10.5), 5.4, 14.0, trim, 32)
    for z in range(11, 25, 2):
        bb.cylinder((0, 0, z), 5.55, 0.22, trim, 32)
    for k in range(28):
        a = 2 * math.pi * k / 28
        m = Matrix.Translation((math.cos(a) * 6.1, math.sin(a) * 6.1, 17.0)) @ Matrix.Rotation(a, 4, "Z")
        bb.oriented_box(m, (1.3, 0.14, 11.0), radiator)
    bb.cylinder((0, 0, 24.5), 6.6, 0.5, trim, 32)
    ring2 = [(math.cos(t) * 6.4, math.sin(t) * 6.4, 25.0) for t in (2 * math.pi * i / 24 for i in range(25))]
    kit.railing(b, ring2, 1.0, 2.2)
    bb.cylinder((0, 0, 25.0), 5.0, 2.2, trim, 32, radius_top=3.2)
    # 四个排汽口（蒸汽挂点），颜色与量由引擎按中继稳定度驱动。
    steam_points = []
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        x, y = math.cos(a) * 3.6, math.sin(a) * 3.6
        bb.cylinder((x, y, 25.5), 0.55, 4.5, trim, 14, cap_top=False)
        bb.cylinder((x, y, 30.0), 0.75, 0.35, trim, 14, cap_top=False)
        steam_points.append((x, y, 30.4))
        b.soot_points.append((x, y, 30.3))
    # 桁架天线桅与天线环。
    base_r, top_r = 2.6, 0.5
    levels = [27.2, 31.0, 35.0, 39.0, 43.0]
    corners = 3
    for z0, z1 in zip(levels[:-1], levels[1:]):
        r0 = base_r + (top_r - base_r) * (z0 - levels[0]) / (levels[-1] - levels[0])
        r1 = base_r + (top_r - base_r) * (z1 - levels[0]) / (levels[-1] - levels[0])
        for c in range(corners):
            a = 2 * math.pi * c / corners
            an = 2 * math.pi * (c + 1) / corners
            p0 = (math.cos(a) * r0, math.sin(a) * r0, z0)
            p1 = (math.cos(a) * r1, math.sin(a) * r1, z1)
            q1 = (math.cos(an) * r1, math.sin(an) * r1, z1)
            bb.tube_between(p0, p1, 0.16, antenna, 8)
            bb.tube_between(p0, q1, 0.07, antenna, 6)
            bb.tube_between(p1, q1, 0.08, antenna, 6)
    bb.tube_between((0, 0, 43.0), (0, 0, 49.0), 0.12, antenna, 8)
    for z, radius in ((33.0, 6.5), (40.5, 3.2)):
        segments = 40
        pts = [(math.cos(2 * math.pi * i / segments) * radius, math.sin(2 * math.pi * i / segments) * radius, z) for i in range(segments + 1)]
        for p, q in zip(pts[:-1], pts[1:]):
            bb.tube_between(p, q, 0.22 if radius > 5 else 0.14, antenna, 8, caps=False)
        for c in range(6):
            a = 2 * math.pi * c / 6
            r_in = base_r + (top_r - base_r) * (z - levels[0]) / (levels[-1] - levels[0])
            bb.tube_between((math.cos(a) * r_in, math.sin(a) * r_in, z), (math.cos(a) * radius, math.sin(a) * radius, z), 0.08, antenna, 6)
    # 输热铜管束：自鼓座伸向四环（热网读数的来源）。
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 8
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-out.y, out.x, 0))
        for lane in (-0.7, 0.0, 0.7):
            start = out * 7.4 + side * lane + Vector((0, 0, 5.0 + lane * 0.4))
            mid = out * 13.0 + side * lane + Vector((0, 0, 5.0 + lane * 0.4))
            down = out * 16.0 + side * lane + Vector((0, 0, 0.6))
            kit.pipe_run(b, [tuple(start), tuple(mid), tuple(down), tuple(out * 22.0 + side * lane + Vector((0, 0, 0.6)))], 0.32, 3.0)
        support = out * 13.0 + Vector((0, 0, 2.4))
        bb.box(tuple(support), (1.2, 1.2, 4.8), wall)
    kit.ladder(b, (0, -7.35, 3.2), 7.3, 0.0, 0.6)
    kit.ladder(b, (0, -5.65, 10.5), 14.5, 0.0, 0.5)
    obj = kit.finalize(b, uv_meters=3.0, bevel_width=0.02, rust_height=3.0)
    sockets = [socket(f"socket.steam.{i}", p, obj) for i, p in enumerate(steam_points)]
    sockets.append(socket("socket.antenna.ring", (0, 0, 33.0), obj))
    sockets.append(socket("socket.antenna.top", (0, 0, 49.0), obj))
    sockets.append(socket("socket.furnace-door", (0, -7.4, 5.0), obj))
    sockets.append(socket("socket.radiator", (0, 0, 17.0), obj))
    return obj, sockets


def watergate_dam():
    """坝体按世界布局放在 DAM_Y，以坝轴中心为原点导出；闸门与引水闸为独立对象。"""
    wall = wp.bind_surface("mat.env.watergate.dam-concrete", "trim.architecture.concrete", (0.62, 0.63, 0.62), 4.0)
    trim = wp.bind_surface("mat.env.watergate.dam-steel", "trim.metal.rust-plate", (0.56, 0.5, 0.46), 1.5, 1.0)
    roof = wp.bind_surface("mat.env.watergate.dam-roof", "trim.metal.corrugated", (0.6, 0.58, 0.55), 2.0, 1.0)
    b = Building("env.watergate.dam", wall, roof, trim)
    bb = b.builder
    crest = wl.RESERVOIR["level"] + 2.0
    half_len = 74.0
    floor_z = -3.0
    # 重力坝断面：上游面竖直，下游面斜坡；中段 24 米为闸孔段。
    for x0, x1 in ((-half_len, -12.0), (12.0, half_len)):
        length = x1 - x0
        cx = (x0 + x1) / 2
        bb.box((cx, 0.0, (crest + floor_z) / 2), (length, 4.4, crest - floor_z), wall)
        slope = Matrix.Translation((cx, -4.6, (crest + floor_z) / 2 - 1.4)) @ Matrix.Rotation(math.radians(-32), 4, "X")
        bb.oriented_box(slope, (length, 2.2, (crest - floor_z) * 1.05), wall)
        bb.box((cx, 0.0, crest + 0.55), (length, 4.8, 0.3), wall)
        for side in (-1, 1):
            bb.box((cx, side * 2.2, crest + 0.95), (length, 0.28, 0.6), wall)
    # 闸孔段：五个闸墩 + 四孔闸门（闸门另建对象）+ 启闭机工作桥与机房。
    pier_xs = [-12.0, -6.0, 0.0, 6.0, 12.0]
    for x in pier_xs:
        bb.box((x, -1.0, (crest + floor_z) / 2 + 0.6), (1.6, 8.4, crest - floor_z + 1.2), wall)
        bb.box((x, -1.0, crest + 4.2), (1.2, 2.0, 6.0), wall)
    bb.box((0.0, -1.0, crest + 7.4), (26.0, 3.0, 0.5), wall)
    house = Matrix.Translation((0.0, -1.0, crest + 9.2))
    bb.oriented_box(house, (14.0, 3.6, 3.2), wall)
    kit.gable_roof(b, 14.6, 4.0, crest + 10.8, 18, overhang=0.4, thickness=0.12, origin=(0.0, -1.0))
    for i in range(5):
        bb.box((-6.0 + i * 3.0, -2.85, crest + 9.4), (1.0, 0.1, 1.2), trim)
    bb.box((0.0, -7.0, floor_z + 1.2), (28.0, 10.0, 0.6), wall)
    for x in (-14.5, 14.5):
        bb.box((x, -6.0, floor_z + 2.5), (1.0, 12.0, 3.2), wall)
    kit.railing(b, [(-half_len, -2.2, crest + 0.7), (half_len, -2.2, crest + 0.7)], 1.0, 3.0)
    kit.railing(b, [(-half_len, 2.2, crest + 0.7), (half_len, 2.2, crest + 0.7)], 1.0, 3.0)
    for x in range(-60, 61, 20):
        bb.tube_between((x, -2.4, crest + 0.7), (x, -2.4, crest + 5.0), 0.08, trim, 8)
        bb.box((x, -2.75, crest + 5.0), (0.25, 0.8, 0.12), trim)
    dam = kit.finalize(b, uv_meters=4.0, bevel_width=0.03, ground_z=floor_z, rust_height=6.0)

    gates = []
    for i in range(4):
        gb = Building(f"env.watergate.gate.{i}", wall, roof, trim)
        x = -9.0 + i * 6.0
        gb.builder.box((x, -0.4, (floor_z + crest) / 2), (4.3, 0.5, crest - floor_z - 1.0), trim)
        for z in range(int(floor_z) + 1, int(crest), 2):
            gb.builder.box((x, -0.75, z), (4.3, 0.2, 0.25), trim)
        gb.builder.tube_between((x - 1.5, -0.4, crest - 1.0), (x - 1.5, -0.4, crest + 6.5), 0.12, trim, 8)
        gb.builder.tube_between((x + 1.5, -0.4, crest - 1.0), (x + 1.5, -0.4, crest + 6.5), 0.12, trim, 8)
        gates.append(kit.finalize(gb, uv_meters=1.5, bevel_width=0.01, ground_z=floor_z, rust_height=8.0))

    ib = Building("env.watergate.canal-gate", wall, roof, trim)
    cx, cy = wl.CANAL[0]
    lx, ly = cx - 0.0, cy - wl.DAM_Y
    for side in (-1, 1):
        ib.builder.box((lx, ly + side * 3.2, 3.5), (3.0, 0.8, 7.0), wall)
    ib.builder.box((lx, ly, 7.2), (3.4, 7.2, 0.4), wall)
    ib.builder.box((lx, ly, 4.6), (0.3, 5.4, 4.6), trim)
    ib.builder.tube_between((lx, ly - 1.5, 4.0), (lx, ly - 1.5, 9.0), 0.1, trim, 8)
    ib.builder.cylinder((lx, ly - 1.5, 9.0), 0.6, 0.08, trim, 18)
    canal_gate = kit.finalize(ib, uv_meters=2.0, bevel_width=0.02, ground_z=0.0, rust_height=4.0)
    return dam, gates, canal_gate


def landing_anchor():
    """降落锚：半截轨道电梯塔柱（约 96 米，顶部断裂）+ 三足锚座 + 系缆 + 冷青光缝挂点。"""
    hull = wp.bind_surface("mat.bld.landing-anchor.hull", "trim.metal.dark-plates", (0.42, 0.46, 0.5), 3.0, 1.0)
    pad = wp.bind_surface("mat.bld.landing-anchor.pad", "trim.architecture.concrete", (0.4, 0.4, 0.4), 4.0)
    frame = wp.bind_surface("mat.bld.landing-anchor.frame", "trim.metal.composite", (0.56, 0.6, 0.64), 2.0, 0.6)
    signal = wp.bind_surface("mat.bld.landing-anchor.signal", "trim.metal.composite", (0.5, 0.9, 1.0), 1.0, 0.6, role="anchor-light")
    b = Building("bld.landing-anchor.t1.lod0", hull, pad, frame)
    bb = b.builder
    bb.slots.append(signal)
    bb.cylinder((0, 0, -0.5), 26.0, 1.2, pad, 48)
    bb.cylinder((0, 0, 0.7), 18.0, 1.4, hull, 6)
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 6
        out = Vector((math.cos(a), math.sin(a), 0))
        foot = out * 34.0
        bb.cylinder((foot.x, foot.y, -0.5), 6.5, 2.4, pad, 6)
        # 支腿从塔柱 18 米高处斜落到锚墩：外端向下，倾角由两端点决定。
        top_point = out * 7.5 + Vector((0, 0, 18.0))
        foot_point = foot + Vector((0, 0, 1.6))
        span = foot_point - top_point
        pitch = math.atan2(-span.z, Vector((span.x, span.y, 0)).length)
        leg = Matrix.Translation(tuple((top_point + foot_point) / 2)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(pitch, 4, "Y")
        bb.oriented_box(leg, (span.length + 1.0, 3.4, 4.2), hull)
        bb.oriented_box(leg @ Matrix.Translation((0, 0, 2.2)), (28.0, 0.5, 0.3), signal)
        tether_top = Vector((0, 0, 62.0)) + out * 3.0
        bb.tube_between(tuple(foot + Vector((0, 0, 1.8))), tuple(tether_top), 0.28, frame, 8)
    sections = [(1.6, 9.0, 7.5), (14.0, 7.6, 6.8), (30.0, 6.8, 6.0), (46.0, 6.0, 5.2), (62.0, 5.2, 4.6), (78.0, 4.6, 4.0)]
    for z, r0, r1 in sections:
        bb.cylinder((0, 0, z), r0, 15.4, hull, 6, radius_top=r1)
        bb.cylinder((0, 0, z + 15.4), r1 + 0.5, 0.6, frame, 6)
        for k in range(6):
            a = 2 * math.pi * k / 6 + math.pi / 6
            seam = Matrix.Translation((math.cos(a) * (r0 + r1) / 2 * 0.93, math.sin(a) * (r0 + r1) / 2 * 0.93, z + 7.7)) @ Matrix.Rotation(a, 4, "Z")
            bb.oriented_box(seam, (0.25, 0.4, 13.0), signal)
    # 顶部断口：参差的残片与外挂桁架，读作“半截电梯”。
    for k in range(6):
        a = 2 * math.pi * k / 6
        height = 2.0 + (k * 37 % 7) * 1.2
        shard = Matrix.Translation((math.cos(a) * 3.2, math.sin(a) * 3.2, 94.0 + height / 2)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(0.12 * (k % 3 - 1), 4, "X")
        bb.oriented_box(shard, (0.6, 3.6, height), hull)
    # 中段观测舱与顶部断裂环梁。
    for z, a in ((36.0, 0.6), (58.0, 2.8)):
        pod = Matrix.Translation((math.cos(a) * 9.0, math.sin(a) * 9.0, z)) @ Matrix.Rotation(a, 4, "Z")
        bb.oriented_box(pod, (5.0, 4.0, 3.2), hull)
        bb.oriented_box(pod @ Matrix.Translation((2.55, 0, 0.2)), (0.1, 3.0, 1.2), signal)
        bb.tube_between((math.cos(a) * 5.6, math.sin(a) * 5.6, z), (math.cos(a) * 7.0, math.sin(a) * 7.0, z), 0.6, frame, 8)
    arc = [(math.cos(t) * 16.0, math.sin(t) * 16.0, 90.0 + 2.0 * math.sin(t * 3)) for t in [i * 0.16 for i in range(14)]]
    for p0, p1 in zip(arc[:-1], arc[1:]):
        bb.tube_between(p0, p1, 0.9, hull, 8)
    for t in (0.0, 1.1, 2.08):
        bb.tube_between((math.cos(t) * 4.2, math.sin(t) * 4.2, 88.0), (math.cos(t) * 16.0, math.sin(t) * 16.0, 90.0 + 2.0 * math.sin(t * 3)), 0.35, frame, 8)
    for z in range(10, 90, 8):
        bb.tube_between((9.5, -2.0, z), (9.5, 2.0, z + 8.0), 0.18, frame, 6)
        bb.tube_between((9.5, 2.0, z), (9.5, -2.0, z + 8.0), 0.18, frame, 6)
    for y in (-2.0, 2.0):
        bb.tube_between((9.5, y, 2.0), (9.5, y, 92.0), 0.3, frame, 8)
    obj = kit.finalize(b, uv_meters=4.0, bevel_width=0.04, ground_z=-0.5, rust_height=4.0)
    sockets = [socket("socket.signal.top", (0, 0, 96.0), obj), socket("socket.signal.mid", (0, 0, 48.0), obj),
               socket("socket.signal.base", (0, 0, 6.0), obj)]
    return obj, sockets


def main() -> None:
    # 中继炉已由 build_buildings_hd.py（buildings_hd_relay）重建为高精度版本；这里的旧版 relay_furnace() 只留作对照，不再导出。
    out = wp.GODOT_ASSETS_DIR / "buildings"
    counts = {}
    wp.reset_scene()
    dam, gates, canal_gate = watergate_dam()
    counts["dam"] = wp.triangle_count(dam)
    env_dir = wp.GODOT_ASSETS_DIR / "environments" / "watergate"
    wp.export_glb([dam, *gates, canal_gate], env_dir / "env.watergate.dam.glb")
    wp.write_model_json(env_dir / "model.json", {"assetId": "env.watergate.dam", "triangles": {o.name: wp.triangle_count(o) for o in [dam, *gates, canal_gate]},
                                                 "pivot": "dam axis center at world (0, DAM_Y)", "movableParts": [g.name for g in gates] + [canal_gate.name],
                                                 "license": "original work", "source": "ArtSource/blender/build_landmarks.py"})

    wp.reset_scene()
    anchor, anchor_sockets = landing_anchor()
    counts["landing-anchor"] = wp.triangle_count(anchor)
    wp.export_glb([anchor, *anchor_sockets], out / "landing-anchor" / "bld.landing-anchor.t1.lod0.glb")
    wp.write_model_json(out / "landing-anchor" / "model.json", {"assetId": "bld.landing-anchor", "triangles": wp.triangle_count(anchor),
                                                               "materials": [m.name for m in anchor.data.materials], "sockets": [s.name for s in anchor_sockets],
                                                               "pivot": "base center", "license": "original work", "source": "ArtSource/blender/build_landmarks.py"})
    wp.write_material_bindings()
    print("landmarks exported", counts)


if __name__ == "__main__":
    main()
