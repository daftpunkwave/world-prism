"""泊星者残轨场：旧轨道桁架残骸 A/B、坠落轨段、打捞龙门吊。

核心职责：残骸=方/三角截面空间桁架（主弦、缀条、华伦式斜腹杆、节点毂）+ 起皱与撕裂的蒙皮板（局部卷起、单角悬挂）
          + 折弯外翻的断弦与垂落线缆 + 撞击碎片；A 斜插半埋，B 为自地下拱出并在高处折断的弧形肋。轨段=倒角箱梁沿微弯
          并扭转的路径扫掠、T 形导轨与两侧爬升轨、箍环与螺栓凸台、一端完整法兰、一端撕裂外翻。龙门吊=轨道台车、
          A 形箱型腿、双箱梁与等距加劲肋、走台栏杆、起升小车、滑轮组与电磁吸盘（吸着一块残片）、吊挂司机室。
交互契约：返回 (对象, extra)。残骸 A/B 共用材质 mat.bld.alien-wreck-truss.*（wall=锈蚀板、roof=原蒙皮深色甲板、trim=重锈、
          glow=技工夹在残骸上的打捞信标，role signal）；轨段与龙门吊各自一套材质。
约束与禁忌：残骸是旧物，不发冷青常亮光；仅打捞信标（signal）与龙门吊配件灯（anchor-light）发光。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_kit as ft
import kit_architecture as kit
from frontier_alien import alien_slots, axis_matrix, lamp
from frontier_finish import finish
from frontier_kit import UP, Piece, place


def wreck_slots():
    rust = ft.bind("alien-wreck-truss", "wall", "trim.metal.rust-plate", (0.56, 0.46, 0.4), 2.0, 1.0)
    hull = ft.bind("alien-wreck-truss", "roof", "trim.metal.dark-plates", (0.4, 0.43, 0.46), 2.0, 1.0)
    heavy = ft.bind("alien-wreck-truss", "trim", "trim.metal.rust", (0.58, 0.42, 0.32), 1.5, 1.0)
    beacon_mat = ft.bind("alien-wreck-truss", "glow", "trim.metal.composite", (0.55, 0.85, 1.0), 1.0, 1.0, role="signal")
    return rust, hull, heavy, beacon_mat


def frame_matrix(origin, t, b, n) -> Matrix:
    return Matrix(((t.x, b.x, n.x, origin.x), (t.y, b.y, n.y, origin.y), (t.z, b.z, n.z, origin.z), (0, 0, 0, 1)))


def truss(p: Piece, path, section, slots, rng: random.Random, ends=None, skip: float = 0.15, radii=(0.28, 0.14, 0.1), hub: float = 0.62,
          hint=UP):
    """沿中心线采样点搭空间桁架；section 为 (n, b) 截面顶点；ends[k] 为第 k 根主弦保留的节点数。返回节点与标架。"""
    rust, heavy = slots
    pts, ts, ns, bs = ft.frames(path, hint)
    count = len(pts)
    ends = ends or [count] * len(section)
    nodes = [[pts[i] + ns[i] * sn + bs[i] * sb for sn, sb in section] for i in range(count)]
    m = len(section)
    for k in range(m):
        ft.sweep(p, [nodes[i][k] for i in range(ends[k])], radii[0], rust, 10)
    for i in range(count):
        for k in range(m):
            k2 = (k + 1) % m
            alive = i < ends[k] and i < ends[k2]
            if alive and rng.random() > skip * 0.5:
                ft.tube(p, nodes[i][k], nodes[i][k2], radii[1], rust, 8)
            if i < ends[k]:
                p.builder.oriented_box(frame_matrix(nodes[i][k], ts[i], bs[i], ns[i]), (hub, hub, hub), heavy)
            if i + 1 < min(ends[k], ends[k2]):
                a, b = (nodes[i][k], nodes[i + 1][k2]) if i % 2 == 0 else (nodes[i][k2], nodes[i + 1][k])
                roll = rng.random()
                if roll < skip:
                    continue
                if roll < skip * 1.6:
                    mid = a.lerp(b, 0.5) + (ns[i] * rng.uniform(-1, 1) + bs[i] * rng.uniform(-1, 1)).normalized() * 0.5
                    ft.sweep(p, [a, mid, a.lerp(b, 0.8) + (mid - a.lerp(b, 0.5)) * 0.4], radii[2], rust, 8)
                else:
                    ft.tube(p, a, b, radii[2], rust, 8)
    return nodes, pts, ts, ns, bs


def plate(p: Piece, corners, slot: str, rng: random.Random, sag: float = 0.06, torn: float = 0.0, curl=None,
          thickness: float = 0.06, rows: int = 4, cols: int = 5):
    """蒙皮板：四角双线性插值、凹陷与噪声；torn 为边缘向内撕缺的最大比例（锯齿外轮廓，并缺一角）；curl(u, v) 为卷起位移。"""
    c00, c10, c11, c01 = [Vector(c) for c in corners]
    normal = (c10 - c00).cross(c01 - c00).normalized()
    middle = (c00 + c10 + c11 + c01) / 4
    grid = []
    for r in range(rows):
        v = r / (rows - 1)
        row = []
        for c in range(cols):
            u = c / (cols - 1)
            q = c00.lerp(c10, u).lerp(c01.lerp(c11, u), v)
            q -= normal * (sag * math.sin(math.pi * u) * math.sin(math.pi * v) + rng.uniform(-0.02, 0.02))
            if torn > 0 and (r in (0, rows - 1) or c in (0, cols - 1)):
                q = q.lerp(middle, rng.uniform(0.0, torn))
            if curl is not None:
                q += curl(u, v)
            row.append(q)
        grid.append(row)
    corner = rng.choice(((0, 0), (0, cols - 2), (rows - 2, 0), (rows - 2, cols - 2))) if torn > 0.2 else None
    ft.panel(p, grid, thickness, slot, soft=False, skip=lambda r, c: (r, c) == corner)


def cable(p: Piece, start, end, slot: str, rng: random.Random, radius: float = 0.05):
    start, end = Vector(start), Vector(end)
    mid = start.lerp(end, 0.5) + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), -0.6))
    ft.sweep(p, ft.curve([start, start.lerp(mid, 0.6) - Vector((0, 0, 0.3)), mid, end], 4), radius, slot, 6)


def beacon(p: Piece, where, housing: str, light: str, axis=(0, 0, 1)):
    m = axis_matrix(where, axis)
    p.builder.oriented_box(m @ Matrix.Translation((0, 0, 0.1)), (0.7, 0.5, 0.22), housing)
    lamp(p, m @ Vector((0, 0, 0.21)), housing, light, 1.0, axis)


def debris(p: Piece, center, count: int, radius: float, slots, rng: random.Random):
    for _ in range(count):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.3, 1.0) * radius
        q = Vector(center) + Vector((math.cos(a) * d, math.sin(a) * d, 0.05))
        size = (rng.uniform(1.0, 2.4), rng.uniform(0.6, 1.4), 0.08)
        p.builder.oriented_box(place(q, rng.uniform(0, 3.1), rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.3)), size, rng.choice(slots))


def wreck_truss_a():
    """残骸 A：26 米方截面桁架，以 19° 斜插入土、低端埋入约 3.5 米；高端主弦折弯外翻，顶面蒙皮起皱、撕裂、一块卷起，侧板单角悬挂。"""
    rust, hull, heavy, glow = wreck_slots()
    p = Piece("bld.alien-wreck-truss-a.lod0", rust, hull, heavy, glow=glow)
    rng = random.Random(9303)
    path = [Vector((i * 2.6, 0.0, 0.0)) for i in range(11)]
    section = [(-1.8, -1.8), (-1.8, 1.8), (1.8, 1.8), (1.8, -1.8)]
    nodes, pts, ts, ns, bs = truss(p, path, section, (rust, heavy), rng, ends=[11, 10, 9, 11])
    for k, bend in ((1, Vector((0.6, 1.3, -0.8))), (2, Vector((0.4, 0.9, 1.6)))):
        last = nodes[[11, 10, 9, 11][k] - 1][k]
        ft.sweep(p, ft.curve([last, last + Vector((1.2, 0, 0)), last + Vector((2.0, 0, 0)) + bend * 0.5, last + Vector((2.4, 0, 0)) + bend], 3),
                 [0.28, 0.28, 0.27, 0.26, 0.25, 0.24, 0.22, 0.2, 0.18, 0.15], rust, 10)
    for i in range(1, 7):
        top = [nodes[i][3], nodes[i + 1][3], nodes[i + 1][2], nodes[i][2]]
        corners = [q + ns[i] * 0.36 for q in top]
        if i == 4:
            plate(p, corners, hull, rng, curl=lambda u, v: Vector((0, 0, 1)) * (v ** 2.2) * 1.6 + Vector((0, 1, 0)) * (v ** 2) * 0.5)
        else:
            plate(p, corners, hull, rng, torn=0.25 if i in (2, 6) else 0.0)
    for i in (2, 3):
        side = [nodes[i][0], nodes[i + 1][0], nodes[i + 1][3], nodes[i][3]]
        corners = [q - bs[i] * 0.36 for q in side]
        if i == 3:
            pivot = corners[3]
            rot = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(38), 4, "X") @ Matrix.Translation(-pivot)
            corners = [rot @ q for q in corners]
        plate(p, corners, hull, rng, torn=0.15)
    beacon(p, nodes[4][3] + ns[4] * 0.3 + Vector((0.6, 0, 0)), heavy, glow, (0, 0, 1))
    beacon(p, nodes[7][0] - bs[7] * 0.35, heavy, glow, (0, 1, 0))
    tips = [nodes[9][1], nodes[8][2], nodes[10][0]]
    world = (Matrix.Translation((0, 0, 1.4)) @ Matrix.Rotation(math.radians(25), 4, "Z") @ Matrix.Rotation(math.radians(-19), 4, "Y")
             @ Matrix.Translation((-13.0, 0, 0)))
    p.transform(world)
    for tip in tips:
        start = world @ tip
        cable(p, start, Vector((start.x + rng.uniform(0.5, 2.0), start.y + rng.uniform(-1.5, 1.5), -0.2)), heavy, rng, 0.06)
    entry = world @ Vector((3.5, 0, 0))
    debris(p, (entry.x, entry.y, 0.0), 9, 4.5, (rust, hull), rng)
    obj, sockets = finish(p, ground_z=-0.5, rust_height=3.5)
    return obj, {"sockets": sockets, "collision": "box", "notes": "rests diagonally; the low end is buried ~3.5 m below ground"}


def wreck_truss_b():
    """残骸 B：弧形三角截面桁架肋自地下拱出、升至约 8 米后在高处折断；断口主弦外翻、线缆垂地，坠落的对接环舱半埋在断口下方。"""
    rust, hull, heavy, glow = wreck_slots()
    p = Piece("bld.alien-wreck-truss-b.lod0", rust, hull, heavy, glow=glow)
    rng = random.Random(9404)
    radius, cx, cz = 14.0, -3.0, -6.2
    path = [Vector((cx + radius * math.sin(t), 0.0, cz + radius * math.cos(t))) for t in (math.radians(-74 + 9 * i) for i in range(12))]
    section = [(2.25, -1.2), (-2.25, -1.2), (0.0, 2.4)]
    ends = [12, 11, 10]
    nodes, pts, ts, ns, bs = truss(p, path, section, (rust, heavy), rng, ends=ends, radii=(0.3, 0.15, 0.1), hub=0.66, hint=(0, 1, 0))
    for k, bend in ((0, Vector((1.4, 0.8, -1.8))), (1, Vector((0.9, -1.6, 0.6))), (2, Vector((0.4, 0.3, 1.9)))):
        last = nodes[ends[k] - 1][k]
        t = ts[ends[k] - 1]
        ft.sweep(p, ft.curve([last, last + t * 1.1, last + t * 1.8 + bend * 0.5, last + t * 2.2 + bend], 3),
                 [0.3 - 0.012 * i for i in range(10)], rust, 10)
    for i in range(2, 8):
        face = [nodes[i][2], nodes[i + 1][2], nodes[i + 1][0], nodes[i][0]]
        out = ((face[0] + face[3]) / 2 - pts[i]).normalized() * 0.38
        if i == 5:
            plate(p, [q + out for q in face], hull, rng, curl=lambda u, v, d=out.normalized(): d * (v ** 2.2) * 1.4)
        else:
            plate(p, [q + out for q in face], hull, rng, sag=0.12, torn=0.3 if i in (3, 7) else 0.08)
    for i in (1, 6):
        face = [nodes[i][1], nodes[i + 1][1], nodes[i + 1][2], nodes[i][2]]
        out = ((face[0] + face[3]) / 2 - pts[i]).normalized() * 0.38
        plate(p, [q + out for q in face], hull, rng, sag=0.1, torn=0.25)
    drum_axis = Vector((0.35, 1.0, 0.22)).normalized()
    drum_at = Vector((9.2, 2.6, 0.95)) - drum_axis * 1.5
    drum = [(0.0, 0.0), (2.3, 0.0), (2.3, 0.3), (2.0, 0.4), (2.0, 2.6), (2.3, 2.7), (2.3, 3.0), (0.0, 3.0)]
    ft.lathe(p, drum, [hull, heavy, heavy, hull, heavy, heavy, hull], 28, matrix=axis_matrix(drum_at, drum_axis), soft=False)
    side = drum_axis.cross(UP).normalized()
    for k in range(4):
        a = k * math.pi / 2 + 0.5
        out = side * math.cos(a) + drum_axis.cross(side) * math.sin(a)
        p.builder.oriented_box(frame_matrix(drum_at + drum_axis * 1.5 + out * 2.02, drum_axis, out.cross(drum_axis), out), (1.1, 0.9, 0.12),
                               heavy)
    for k in range(3):
        start = nodes[ends[k] - 1][k]
        cable(p, start, Vector((start.x + rng.uniform(0.5, 3.0), start.y + rng.uniform(-2.5, 2.5), -0.2)), heavy, rng, 0.05)
    beacon(p, drum_at + drum_axis * 1.5 + Vector((0, 0, 2.3)), heavy, glow, (0, 0, 1))
    beacon(p, nodes[2][2] + bs[2] * 0.35, heavy, glow, bs[2])
    debris(p, (path[0].x + 2.5, 0.0, 0.0), 6, 3.5, (rust, hull), rng)
    debris(p, (7.0, 0.5, 0.0), 6, 3.5, (rust, hull), rng)
    obj, sockets = finish(p, ground_z=-0.5, rust_height=2.5)
    return obj, {"sockets": sockets, "collision": "box", "notes": "curved rib arches out of the ground and breaks ~8 m up; fallen docking drum below"}


def rail_segment():
    """坠落轨段：24 米电梯爬升轨（高 2 米倒角箱梁），沿微弯并扭转的路径侧倒，一端埋入、一端搁在碎片垛上；
    顶部 T 形导轨、两侧爬升轨、等距箍环与螺栓凸台、侧托架、整齐法兰端与撕裂外翻端。"""
    asset = "alien-rail-segment"
    girder = ft.bind(asset, "wall", "trim.metal.dark-plates", (0.4, 0.44, 0.48), 2.0, 1.0)
    rails = ft.bind(asset, "roof", "trim.metal.rust-plate", (0.56, 0.47, 0.41), 1.5, 1.0)
    heavy = ft.bind(asset, "trim", "trim.metal.rust", (0.58, 0.42, 0.32), 1.0, 1.0)
    glow = ft.bind(asset, "glow", "trim.metal.composite", (0.55, 0.85, 1.0), 1.0, 1.0, role="signal")
    p = Piece(f"bld.{asset}.lod0", girder, rails, heavy, glow=glow)
    rng = random.Random(9505)
    path = ft.curve([(-12.0, 0.0, -0.4), (-6.0, 0.3, 0.75), (0.0, 0.0, 1.2), (6.0, -0.5, 1.45), (11.0, -0.45, 2.05)], 6)
    pts, ts, ns, bs = ft.frames(path, UP)
    roll, twist = 0.3, 0.55 / len(pts)
    for i in range(len(pts)):
        c, s_ = math.cos(roll + twist * i), math.sin(roll + twist * i)
        ns[i], bs[i] = ns[i] * c + bs[i] * s_, bs[i] * c - ns[i] * s_

    def chamfer_rect(hx, hy, c, ox=0.0, oy=0.0):
        """截面倒角矩形：x 沿 n（高）、y 沿 b（宽），并按初始滚转 roll 旋转，使截面与标架一致。"""
        pts2 = [(ox + hx, oy - hy + c), (ox + hx, oy + hy - c), (ox + hx - c, oy + hy), (ox - hx + c, oy + hy),
                (ox - hx, oy + hy - c), (ox - hx, oy - hy + c), (ox - hx + c, oy - hy), (ox + hx - c, oy - hy)]
        cr, sr = math.cos(roll), math.sin(roll)
        return [(x * cr - y * sr, x * sr + y * cr) for x, y in pts2]

    def run(points, slot, prof):
        ft.sweep(p, points, 1.0, slot, profile=prof, soft=False, normal_hint=UP, twist=twist)

    run(path, girder, chamfer_rect(1.0, 0.9, 0.25))
    tail = [pts[-1] + ts[-1] * d + ns[-1] * (0.3 * d * d) for d in (0.7, 1.4, 2.0)]
    run(path + tail, rails, chamfer_rect(0.2, 0.09, 0.02, 1.18))
    run(path + tail, rails, chamfer_rect(0.08, 0.28, 0.03, 1.44))
    for side in (-1, 1):
        run(path[:-2], rails, chamfer_rect(0.22, 0.14, 0.04, 0.25, side * 1.02))
        run(path[:-4], heavy, chamfer_rect(0.06, 0.06, 0.015, -0.62, side * 0.94))
    for i in range(4, len(pts) - 3, 4):
        m = frame_matrix(pts[i], ts[i], bs[i], ns[i])
        p.builder.oriented_box(m, (0.4, 2.5, 2.4), rails)
        for side in (-1, 1):
            for h in (-0.7, 0.7):
                ft.tube(p, m @ Vector((0, side * 1.25, h)), m @ Vector((0, side * 1.36, h)), 0.08, heavy, 8)
        if i % 8 == 4:
            for dt in (-0.4, 0.4):
                p.builder.oriented_box(m @ Matrix.Translation((dt, 1.75, -0.2)), (0.1, 1.0, 1.4), girder)
            p.builder.oriented_box(m @ Matrix.Translation((0, 2.2, -0.2)), (1.0, 0.2, 0.6), girder)
            ft.tube(p, m @ Vector((-0.5, 2.15, 0.1)), m @ Vector((0.5, 2.15, 0.1)), 0.1, heavy, 10)
    head = frame_matrix(pts[0], ts[0], bs[0], ns[0])
    p.builder.oriented_box(head @ Matrix.Translation((0.15, 0, 0)), (0.35, 2.4, 2.6), rails)
    for k in range(12):
        a = 2 * math.pi * k / 12
        q = head @ Vector((-0.04, math.cos(a) * 1.0, math.sin(a) * 1.1))
        ft.tube(p, q, q - ts[0] * 0.14, 0.08, heavy, 8)
    end = frame_matrix(pts[-1], ts[-1], bs[-1], ns[-1])
    for k in range(8):
        a = 2 * math.pi * (k + rng.uniform(-0.2, 0.2)) / 8
        n_off, b_off = math.sin(a) * 1.0, math.cos(a) * 0.9
        length = rng.uniform(0.4, 1.6)
        bend = Matrix.Rotation(rng.uniform(0.15, 0.5), 4, Vector((0, -math.sin(a), math.cos(a))))
        p.builder.oriented_box(end @ Matrix.Translation((length / 2, b_off, n_off)) @ bend @ Matrix.Rotation(a, 4, "X"),
                               (length, 0.07, rng.uniform(0.5, 0.9)), girder)
    p.builder.oriented_box(end @ Matrix.Translation((-0.5, 0, 0)), (0.06, 1.7, 1.9), heavy)
    for b_off in (-0.45, 0.45):
        p.builder.oriented_box(end @ Matrix.Translation((-0.1, b_off, 0)), (0.8, 0.05, 1.8), heavy)
    chock = pts[-5]
    for k in range(4):
        p.builder.oriented_box(place((chock.x + rng.uniform(-0.3, 0.3), chock.y + rng.uniform(-0.3, 0.3), 0.0 + k * 0.26),
                                     rng.uniform(0, 3), rng.uniform(-0.08, 0.08)), (2.2, 1.4, 0.24), heavy if k % 2 else girder)
    mid = len(pts) // 2 + 2
    beacon(p, pts[mid] + ns[mid] * 1.5, heavy, glow, ns[mid])
    debris(p, (0.0, 3.0, 0.0), 5, 3.0, (girder, heavy), rng)
    obj, sockets = finish(p, ground_z=-0.5, rust_height=2.0)
    return obj, {"sockets": sockets, "collision": "box", "notes": "flanged end at -X is buried; torn end at +X rests on a debris stack"}


def gantry_crane():
    """打捞龙门吊：跨 16 米、高约 18 米；轨道台车、A 形箱型腿、双箱梁与等距加劲肋、走台、起升小车、滑轮组、电磁吸盘与吸附残片、司机室。"""
    asset = "alien-gantry-crane"
    frame, hull, heavy, glow = alien_slots(asset, (0.6, 0.63, 0.66), ("trim.metal.rust", (0.58, 0.44, 0.34), 1.0))
    p = Piece(f"bld.{asset}.lod0", frame, hull, heavy, glow=glow)
    bb = p.builder
    rng = random.Random(9606)
    leg_profile = [(0.28, -0.18), (0.28, 0.18), (0.2, 0.26), (-0.2, 0.26), (-0.28, 0.18), (-0.28, -0.18), (-0.2, -0.26), (0.2, -0.26)]
    for x in (-8.0, 8.0):
        bb.box((x, 0.0, 0.09), (0.22, 9.0, 0.18), heavy)
        for i in range(8):
            bb.box((x, -3.9 + i * 1.12, 0.0), (1.3, 0.26, 0.14), hull)
        for y in (-2.8, 2.8):
            bb.box((x, y, 0.62), (0.9, 1.7, 0.6), hull)
            for dy in (-0.5, 0.5):
                ft.tube(p, (x - 0.14, y + dy, 0.38), (x + 0.14, y + dy, 0.38), 0.34, heavy, 14)
            ft.sweep(p, [Vector((x, y, 0.9)), Vector((x, y * 0.32, 15.4))], 1.0, frame, profile=leg_profile, soft=False)
            lamp(p, (x + 0.48, y, 0.75), hull, glow, 0.8, (1 if x > 0 else -1, 0, 0))
        bb.box((x, 0.0, 1.05), (0.5, 5.6, 0.4), hull)
        for z0, z1 in ((1.5, 6.0), (6.0, 10.5)):
            ya, yb = 2.8 - (2.8 - 0.9) * (z0 - 0.9) / 14.5, 2.8 - (2.8 - 0.9) * (z1 - 0.9) / 14.5
            ft.tube(p, (x, -ya, z0), (x, yb, z1), 0.08, frame, 6)
            ft.tube(p, (x, ya, z0), (x, -yb, z1), 0.08, frame, 6)
            ft.tube(p, (x, -yb, z1), (x, yb, z1), 0.12, frame, 8)
    for y in (-0.9, 0.9):
        bb.box((0.0, y, 16.1), (18.4, 0.6, 1.4), frame)
        bb.box((0.0, y, 16.86), (18.0, 0.12, 0.12), heavy)
        for i in range(16):
            bb.box((-8.4 + i * 1.12, y + (0.32 if y > 0 else -0.32), 16.1), (0.06, 0.05, 1.32), frame)
    for x in (-9.0, 9.0):
        bb.box((x, 0.0, 16.0), (0.8, 2.6, 1.2), hull)
        lamp(p, (x + (0.4 if x > 0 else -0.4), 0.0, 16.3), hull, glow, 1.0, (1 if x > 0 else -1, 0, 0))
    bb.box((0.0, -1.65, 15.43), (18.0, 0.8, 0.06), heavy)
    kit.railing(p, [(-9.0, -2.0, 15.46), (9.0, -2.0, 15.46)], 1.05, 1.5)
    for y in (-2.05, -2.55):
        ft.tube(p, (8.55, y, 0.0), (8.55, y, 15.5), 0.03, heavy, 6)
    for i in range(1, 52):
        ft.tube(p, (8.55, -2.05, i * 0.3), (8.55, -2.55, i * 0.3), 0.018, heavy, 4)
    tx = 2.4
    bb.box((tx, 0.0, 17.15), (2.4, 2.6, 0.5), hull)
    for dx in (-0.8, 0.8):
        for y in (-0.9, 0.9):
            ft.tube(p, (tx + dx, y - 0.1, 16.98), (tx + dx, y + 0.1, 16.98), 0.2, heavy, 12)
    ft.tube(p, (tx - 0.8, 0.0, 17.85), (tx + 0.8, 0.0, 17.85), 0.45, heavy, 16)
    bb.box((tx + 1.45, 0.0, 17.7), (0.8, 0.9, 0.8), hull)
    lamp(p, (tx, 0.0, 17.4), hull, glow, 1.0)
    for dx in (-0.35, 0.35):
        for dy in (-0.3, 0.3):
            ft.tube(p, (tx + dx, dy, 16.9), (tx + dx * 0.6, dy, 8.1), 0.03, heavy, 5)
    bb.box((tx, 0.0, 7.75), (0.9, 0.6, 0.7), hull)
    for dx in (-0.25, 0.25):
        ft.tube(p, (tx + dx, -0.32, 7.9), (tx + dx, 0.32, 7.9), 0.3, heavy, 12)
    for k in range(3):
        a = 2 * math.pi * k / 3
        ft.tube(p, (tx, 0.0, 7.4), (tx + math.cos(a) * 0.9, math.sin(a) * 0.9, 6.0), 0.04, heavy, 5)
    magnet = [(0.0, 5.2), (1.35, 5.2), (1.35, 5.75), (1.15, 5.9), (0.5, 5.95), (0.4, 6.2), (0.0, 6.2)]
    ft.lathe(p, magnet, hull, 28, (tx, 0.0, 0.0), soft=False)
    for k in range(12):
        a = 2 * math.pi * k / 12
        bb.oriented_box(place((tx + math.cos(a) * 0.85, math.sin(a) * 0.85, 6.02), a), (0.75, 0.07, 0.24), frame)
    bb.box((tx, 0.0, 6.35), (0.5, 0.5, 0.3), hull)
    ring = [Vector((tx + math.cos(t) * 1.37, math.sin(t) * 1.37, 5.28)) for t in (2 * math.pi * i / 32 for i in range(32))]
    ft.sweep(p, ring, 1.0, glow, profile=[(0.03, -0.025), (0.03, 0.025), (-0.03, 0.025), (-0.03, -0.025)], closed=True)
    plate(p, [(tx - 1.4, -1.0, 5.0), (tx + 1.3, -0.9, 4.85), (tx + 1.2, 1.0, 4.95), (tx - 1.3, 0.85, 5.1)], heavy, rng, sag=-0.35,
          torn=0.12, curl=lambda u, v: Vector((0, 0, -0.5 * (1 - u) ** 2)), thickness=0.08)
    cab = Vector((-6.5, 0.0, 13.9))
    bb.box(tuple(cab), (2.2, 2.0, 2.2), hull)
    bb.box(tuple(cab + Vector((0, -1.02, 0.35))), (1.9, 0.06, 0.9), frame)
    bb.box(tuple(cab + Vector((0, -1.06, -0.2))), (1.9, 0.04, 0.05), glow)
    for dx in (-0.7, 0.7):
        bb.box(tuple(cab + Vector((dx, 0, 1.45))), (0.25, 0.25, 0.8), frame)
    obj, sockets = finish(p, ground_z=0.0, rust_height=2.5)
    return obj, {"sockets": sockets, "collision": "box (legs only recommended; the portal is drive-through)",
                 "notes": "rails run along Z; portal span along X; hoist trolley and magnet are static in this asset"}
