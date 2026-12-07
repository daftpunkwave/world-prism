"""泊星者残轨场：坠落的轨道电梯系索桁柱段（alien-wreck-truss-a）。

核心职责：一段 21.6 米、外接圆半径 2.1 米的六边形空间桁架柱——六根收分刀形主弦、每 1.8 米一道深色六角框（大刻度）、
          径向辐条托住中心系索芯（带深色刻度环）、外覆 0.6 米接缝的浅色夹层蒙皮板（板边露深色芯层）；一侧蒙皮被再入
          灼成深色；以 13° 倾角斜躺：−X 端犁进撞击土堤（前方新月形土脊、两侧犁起的土埂与土块），+X 撕裂端架在一段
          脱落的系索芯残块上，主弦参差折断外翻、芯体分层断开、线缆扇形垂落到地面；中段几块蒙皮被泊星者整齐切下
          （残留切边 + 编号牌），拆下的板码放在 −Y 侧的六角垫木上；右上侧残存一条暗淡的冷光状态灯带。
交互契约：wreck_truss_a() 返回 (obj, attachments)；挂点 socket.work.0（撕裂端旁地面，拆解点）、socket.work.1（板堆前
          地面）、socket.glow.0（残存灯带）；先在柱局部坐标（x 沿轴、六角在 yz）建柱，再整体变换到世界、裁掉 −1.45 米以下，
          最后建地面物件并把占地中心移到原点。
约束与禁忌：不用锈蚀/油漆材质；冷光只给一条灯带；随机数固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import dressing_kit as dk
import frontier_hd_alien_b_kit as ak
import frontier_hd_alien_c_kit as ck
import frontier_kit as ft
import kit_hd as hd

KEY = "alien-wreck-truss-a"
BAY = ck.MAJOR_PITCH          # 1.8 米一节
BAYS = 12
L = BAY * BAYS                # 21.6
R = 2.1                       # 六角外接圆半径（主弦中心）
FLAT = R * math.cos(math.pi / 6)
CORE_R = 0.7
TILT = math.radians(13.0)
ROLL = math.radians(-12.0)
YAW = math.radians(4.0)
END_Z = -0.35                 # 埋入端轴心高度
CLIP_Z = -1.45

# 各面（角点 k→k+1）逐节状态：o 完好、s 灼黑、l 完好带灯、x 撕掉（残一块）、p 卷起剥落、c 被整齐切走
STATES = ["oolllopoxxox", "oooooccoxxpx", "oosssoooxpxx", "ssssssssxsxx", "ssssssssssxx", "oooosoooxoxo"]
LONGERON_CUT = (0.0, 0.9, 2.2, 1.4, 0.4, 1.9)


def _corner(k: int, r: float = R) -> Vector:
    a = math.pi / 3 * k
    return Vector((0.0, r * math.cos(a), r * math.sin(a)))


def _face_frame(f: int, x: float, out: float = 0.0) -> Matrix:
    """面 f 的局部系：原点在面中线、柱轴 x 处（沿外法线外移 out），x=沿面切向（角 k→k+1）、y=柱轴、z=外法线。"""
    a, b = _corner(f), _corner(f + 1)
    mid = (a + b) / 2
    n = mid.normalized()
    return ck.frame(Vector((x, mid.y, mid.z)) + n * out, b - a, (1.0, 0.0, 0.0))


# ---------------------------------------------------------------------------
# 柱体（局部坐标）
# ---------------------------------------------------------------------------

def _longerons(p, cut_gap):
    """六根收分刀形主弦：节点处粗、节间收细；+X 端参差折断（末端收尖）；一根中段被整齐切走一截（两端平截）。"""
    hexa = ft.circle(6)
    for k in range(6):
        end = L - LONGERON_CUT[k]
        xs = []
        x = 0.0
        while x < end - 0.05:
            xs.append((x, 1.0))
            if x + BAY / 2 < end:
                xs.append((x + BAY / 2, 0.78))
            x += BAY
        xs.append((end, 0.45 if LONGERON_CUT[k] > 0 else 1.0))
        c = _corner(k)
        spans = [xs]
        if k == cut_gap[0]:
            lo, hi = cut_gap[1], cut_gap[1] + 0.6
            spans = [[q for q in xs if q[0] < lo] + [(lo, 0.9)], [(hi, 0.9)] + [q for q in xs if q[0] > hi]]
        for span in spans:
            path = [Vector((sx, c.y, c.z)) for sx, _ in span]
            radii = [(0.16 * s, 0.12 * s) for _, s in span]
            ft.sweep(p, path, radii, p.wall, profile=hexa, soft=False, normal_hint=c.normalized())
        if k in (1, 2):
            # 上方两根主弦外侧的标尺小刻度（0.6 米一道，节点处由深色六角框充当大刻度）。
            t = (_corner(k + 1) - _corner(k - 1)).normalized()
            for i in range(1, int(end / ck.PITCH)):
                if i % 3 and not (k == cut_gap[0] and cut_gap[1] - 0.1 < i * ck.PITCH < cut_gap[1] + 0.7):
                    m = ck.frame(Vector((i * ck.PITCH, c.y, c.z)), (1, 0, 0), t)
                    hd.oblock(p, m, (0.0, 0.0, 0.125), (0.05, 0.17, 0.05), p.roof, facet=True)
        if k == cut_gap[0]:
            # 整齐切口：两个平截端面各贴一片深色切割面。
            for x0, x1 in ((cut_gap[1] - 0.02, cut_gap[1] + 0.005), (cut_gap[1] + 0.595, cut_gap[1] + 0.62)):
                ft.sweep(p, [Vector((x0, c.y, c.z)), Vector((x1, c.y, c.z))], (0.15, 0.113), p.roof, profile=hexa, soft=False,
                         normal_hint=c.normalized())


def _ring_path(ks, r: float = R, cham: float = 0.18):
    """六角框路径（倒角角点），ks 为要经过的角点序列。"""
    pts = []
    for k in ks:
        c, prev, nxt = _corner(k, r), _corner(k - 1, r), _corner(k + 1, r)
        pts += [c + (prev - c).normalized() * cham, c + (nxt - c).normalized() * cham]
    return pts


def _frames(p):
    """每 1.8 米一道深色六角框（大刻度）+ 六根径向辐条托芯；撕裂端最外一道框只剩被扯开的三条边。"""
    prof = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    for n in range(BAYS + 1):
        x = BAY * n if n < BAYS else L - 0.45
        partial = n == BAYS
        ks = [4, 5, 0] if partial else range(6)
        path = [q + Vector((x, 0.0, 0.0)) for q in _ring_path(ks)]
        if partial:
            path = path[1:-1]
        ft.sweep(p, path, (0.15, 0.1), p.roof, profile=prof, soft=False, normal_hint=path[0] - Vector((x, 0, 0)),
                 closed=not partial)
        for k in (ks if not partial else ()):
            d = _corner(k).normalized()
            a = Vector((x, 0, 0)) + d * (CORE_R + 0.05)
            b = Vector((x, 0, 0)) + d * (R - 0.12)
            ft.sweep(p, [a, b], (0.07, 0.045), p.roof, profile=[(1, 0), (0, 1), (-1, 0), (0, -1)], soft=False,
                     normal_hint=(1, 0, 0))


def _core(p):
    """系索芯：浅色筒身 + 每 1.8 米一道深色凸环；+X 端分层断开（外壳 → 深色内衬 → 线缆出口）。"""
    x0, x1 = -0.6, L - 1.5
    x0 = -BAY
    prof, seg = ak.ruler_profile(lambda z: CORE_R, x0, x1, p.wall, p.roof, p.glow, pitch=BAY, major=1, proud=0.06, band_w=0.2,
                                 phase=1)
    prof = [(0.0, x0)] + prof + [(CORE_R * 0.86, x1), (CORE_R * 0.86, x1 + 0.45), (0.5, x1 + 0.45), (0.5, x1 + 0.85),
                                 (0.3, x1 + 0.85), (0.0, x1 + 0.8)]
    seg = [p.roof] + seg + [p.roof, p.roof, p.roof, p.roof, p.roof, p.roof]
    ft.lathe(p, prof, seg, 10, matrix=ak.axis((0, 0, 0), (1, 0, 0)), soft=True)
    return Vector((x1 + 0.8, 0.0, 0.0))


def _diagonal(p, a: Vector, b: Vector):
    mid = (a + b) / 2
    ft.sweep(p, [a, mid, b], [0.07, 0.045, 0.07], p.roof, 6, soft=True)


def _skin(p, rng):
    """蒙皮：按 STATES 逐面逐节放 0.6 米接缝夹层瓦板；灼黑面用深色；撕掉/切走/剥落处露出斜撑。返回灯带中点（局部）。"""
    glow_pts = []
    w = R / 2 - 0.17
    for f in range(6):
        for n in range(BAYS):
            state = STATES[f][n]
            y0, y1 = BAY * n + 0.11, BAY * (n + 1) - 0.11
            m = _face_frame(f, 0.0)
            if state in "osl":
                # 灼黑：逐块换深色顶面（约三成留浅色，像烧蚀斑而不是涂装）。
                burn = [p.roof if state == "s" and rng.random() < 0.7 else p.wall for _ in range(3)]
                pieces = ck.tiles(p, m, -w, w, y0, y1, 0.02, 0.1, p.wall, p.roof, top_of=lambda i, burn=burn: burn[i % 3])
                if state == "l":
                    for i, (a, b) in enumerate(pieces):
                        slot = p.roof if (n == 4 and i == 2) else p.glow
                        ck.slab(p, m, w - 0.2, w - 0.13, a + 0.06, b - 0.06, 0.095, 0.108, slot, p.roof)
                        if slot == p.glow:
                            glow_pts.append(m @ Vector((w - 0.16, (a + b) / 2, 0.12)))
                continue
            a, b = _corner(f) + Vector((BAY * n, 0, 0)), _corner(f + 1) + Vector((BAY * (n + 1), 0, 0))
            if (n + f) % 2:
                a, b = _corner(f + 1) + Vector((BAY * n, 0, 0)), _corner(f) + Vector((BAY * (n + 1), 0, 0))
            _diagonal(p, a, b)
            if state == "x":
                k = rng.randrange(3)
                ya = y0 + k * ck.PITCH
                bend = rng.uniform(0.15, 0.35)
                ck.slab(p, m, -w, w * rng.uniform(0.2, 0.9), ya, min(ya + 0.56, y1), 0.02, 0.1, p.wall, p.roof,
                        skew=lambda x, y, ya=ya, bend=bend: bend * max(0.0, (y - ya) / 0.56) ** 2)
            elif state == "p":
                mm = m @ Matrix.Translation((0.0, y0, 0.06))
                ck.curl_panel(p, mm, 2 * w, y1 - y0, 0.07, rng.uniform(1.1, 1.6), p.wall, p.roof, twist=rng.uniform(-0.5, 0.5))
            elif state == "c":
                # 整齐切口：沿两侧主弦留下 10 厘米切边条，节框上挂编号牌。
                for sx in (-1, 1):
                    ck.slab(p, m, sx * w - (0.1 if sx > 0 else 0.0), sx * w + (0.0 if sx > 0 else 0.1), y0, y1, 0.02, 0.1,
                            p.wall, p.roof)
                if n == 5:
                    ck.tag(p, m @ Matrix.Translation((-0.3, y0 - 0.02, 0.16)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    return glow_pts


def _deform_torn_end(p):
    """撕裂端：最后 3.2 米外框向外翻卷、末端下垂并轻微扭转；芯体只轻垂。"""
    xb = L - 3.2
    for v in p.bm.verts:
        x, y, z = v.co
        if x <= xb:
            continue
        t = min(1.0, (x - xb) / (L - xb))
        r = math.hypot(y, z)
        th = math.atan2(z, y)
        if r > CORE_R + 0.2:
            r *= 1.0 + 0.2 * t * t * (1.0 + 0.7 * math.sin(3 * th + 0.7))
            th += 0.1 * t * t
        v.co = Vector((x, r * math.cos(th), r * math.sin(th) - 0.35 * t * t))


# ---------------------------------------------------------------------------
# 地面（世界坐标）
# ---------------------------------------------------------------------------

def _world() -> Matrix:
    return (Matrix.Translation((-10.5, 0.0, END_Z)) @ Matrix.Rotation(YAW, 4, "Z") @ Matrix.Rotation(-TILT, 4, "Y")
            @ Matrix.Rotation(ROLL, 4, "X"))


def _berm(p, M, rng):
    """撞击土堤：埋入端前方新月形土脊 + 盖住端头的土 + 两侧犁起的土埂；四周散落冻土块。"""
    e = M @ Vector((0, 0, 0))
    d = Vector((math.cos(YAW), math.sin(YAW)))
    s = Vector((-d.y, d.x))
    x0, x1, y0, y1 = e.x - 2.6, e.x + 8.0, e.y - 6.0, e.y + 6.0

    def height(x, y):
        q = Vector((x - e.x, y - e.y))
        a, lat = q.dot(d), q.dot(s)
        front = 2.3 * math.exp(-((a + 0.4) / 1.15) ** 2) * math.exp(-(lat / 3.9) ** 2)
        cover = 2.4 * math.exp(-((a - 1.2) / 1.9) ** 2) * math.exp(-(lat / 3.2) ** 4)
        levee = 0.85 * math.exp(-((abs(lat) - 3.2) / 1.0) ** 2) * math.exp(-((a - 3.0) / 3.2) ** 2)
        # 犁沟：两侧土埂上顺着滑行方向的几道沟；整体叠加不规则起伏，四周 1.2 米内收到地面。
        furrow = 1.0 - 0.35 * max(0.0, math.sin(lat * 4.2)) ** 2 * min(1.0, max(0.0, a - 0.5) / 2.0)
        ripple = 0.16 * math.sin(1.7 * x + 0.6 * y) * math.sin(1.3 * y - 0.4 * x) + 0.08 * math.sin(3.1 * x - 2.3 * y)
        h = max(front, cover, levee * furrow)
        edge = min(x - x0, x1 - x, y - y0, y1 - y)
        fade = min(1.0, max(0.0, edge / 1.2)) ** 1.5
        return (h + ripple * min(1.0, h)) * fade - 0.03

    dk.heightfield(p, x0, x1, y0, y1, 20, 18, height, lambda c: p.trim, base=-0.5)
    # 冻土块与犁起的大土块：落在土堤表面（按高度场取高）与外缘。
    for k in range(16):
        a = rng.uniform(-2.0, 6.5)
        lat = rng.choice((-1, 1)) * rng.uniform(1.6, 4.4) if a > 0.8 else rng.uniform(-3.5, 3.5)
        q = Vector((e.x, e.y)) + d * a + s * lat
        sz = rng.uniform(0.3, 0.8)
        z = max(0.0, height(q.x, q.y)) + sz * 0.12
        ft.stone(p, (q.x, q.y, z), (sz, sz * rng.uniform(0.6, 0.9), sz * 0.5), p.trim, rng, yaw=rng.uniform(0, math.pi),
                 pitch=rng.uniform(-0.4, 0.4), chamfer=0.3)
    # 犁地时刮下的两块蒙皮碎片斜插在土堤里。
    w = R / 2 - 0.17
    for a, lat, tilt in ((-0.9, -2.2, 0.9), (2.4, 2.9, -0.7)):
        q = Vector((e.x, e.y)) + d * a + s * lat
        m = ft.place((q.x, q.y, height(q.x, q.y) - 0.3), YAW + rng.uniform(-0.6, 0.6), 0.0, tilt)
        ck.slab(p, m, -w * 0.7, w * 0.7, -0.4, 0.5, -0.04, 0.04, p.wall, p.roof, skew=lambda x, y: 0.1 * (x / w) ** 2)


def _support(p, M, rng):
    """撑起撕裂端的脱落节点块：横躺的六角截面短段（平面着地；浅色壳 + 深色大刻度环 + 粗深色节点套环，两端分层断口，
    一端炸出细光纤），高度正好托住柱底。"""
    xs = L - 3.9
    lows = [(M @ (_corner(k, R + 0.2) + Vector((xs, 0, 0)))).z for k in range(6)]
    top = min(lows)
    r = top / math.sqrt(3.0)
    c = M @ Vector((xs, 0, 0))
    c.z = top / 2
    yaw = YAW + math.radians(76.0)
    m = Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "Y") @ Matrix.Rotation(
        math.pi / 6, 4, "Z")
    h = 2.0
    prof = [(0.0, -h + 0.3), (r * 0.7, -h + 0.3), (r * 0.7, -h), (r * 0.9, -h), (r, -h + 0.1), (r, -1.0), (r + 0.06, -0.93),
            (r + 0.06, -0.73), (r, -0.66), (r, 0.2), (r + 0.2, 0.28), (r + 0.2, 0.95), (r, 1.03), (r, h - 0.1), (r * 0.88, h),
            (r * 0.6, h), (r * 0.6, h - 0.4), (0.0, h - 0.4)]
    slots = [p.roof, p.roof, p.roof, p.wall, p.wall, p.roof, p.roof, p.roof, p.wall, p.roof, p.roof, p.roof, p.wall, p.wall,
             p.roof, p.roof, p.roof]
    ft.lathe(p, prof, slots, 6, matrix=m, soft=False)
    ax = m.to_3x3() @ Vector((0, 0, 1))
    ck.fibre_fan(p, c + ax * (h - 0.4), ax, 9, rng, p.wall, length=(0.4, 0.9))
    # 另一端断口里还亮着的一点状态口。
    ak.light_dot(p, m @ Vector((0.0, 0.0, -h + 0.3)) - ax * 0.01, -ax, 0.12)
    return c, r


def _salvage(p, M, rng):
    """−Y 侧拆解点：拆下的蒙皮板两垛（编号牌）+ 一块斜靠的板；返回作业点。"""
    w = R / 2 - 0.17
    base = M @ Vector((10.8, 0, 0))
    base = Vector((base.x - 0.6, base.y - 5.2, 0.0))
    z1 = ck.panel_stack(p, base, YAW, (2 * w, 1.58), 6, rng, p.wall, p.roof)
    m0 = Matrix.Translation(base) @ Matrix.Rotation(YAW, 4, "Z")
    ck.tag(p, m0 @ Matrix.Translation((0.3, -0.8, z1 - 0.2)))
    b2 = base + Vector((2.6, 0.5, 0.0))
    z2 = ck.panel_stack(p, b2, YAW + 0.35, (2 * w, 1.58), 3, rng, p.wall, p.roof)
    ck.tag(p, Matrix.Translation(b2) @ Matrix.Rotation(YAW + 0.35, 4, "Z") @ Matrix.Translation((-0.1, -0.8, z2 - 0.12)), ticks=2)
    # 一块斜靠在板垛 −X 侧的板：底边落地，上缘搭在板垛顶边。
    ang = math.asin(min(0.95, (z1 - 0.05) / 1.58))
    foot = m0 @ Vector((-w - 1.58 * math.cos(ang) - 0.02, 0.0, 0.0))
    lean = ck.frame(foot, m0.to_3x3() @ Vector((0, -1, 0)), m0.to_3x3() @ Vector((math.cos(ang), 0, math.sin(ang))))
    ck.tiles(p, lean, -0.75, 0.75, 0.0, 1.58, -0.07, 0.0, p.roof, p.roof)
    return Vector((base.x + 1.0, base.y - 1.6, 0.0))


def _debris(p, M, rng):
    """地面散件：几块撕下的瓦板半埋在土里，一截断主弦落在撕裂端下。"""
    w = R / 2 - 0.17
    for k, (lx, off) in enumerate(((16.5, 3.6), (19.5, -3.8), (6.0, 4.2), (13.2, 3.9))):
        q = M @ Vector((lx, 0, 0))
        m = ft.place((q.x + rng.uniform(-0.5, 0.5), q.y + off, 0.05), rng.uniform(0, math.pi), rng.uniform(-0.15, 0.15),
                     rng.uniform(-0.25, 0.25))
        ck.slab(p, m, -w * 0.6, w * 0.6, -0.3, 0.28, -0.05, 0.03, p.wall if k % 2 else p.roof, p.roof,
                skew=lambda x, y: 0.12 * (x / w) ** 2)
    end = M @ Vector((L + 0.4, 0, 0))
    a = Vector((end.x - 0.8, end.y + 2.2, 0.14))
    b = a + Vector((2.6, -0.9, -0.06))
    ft.sweep(p, [a, (a + b) / 2, b], [(0.16, 0.12), (0.12, 0.09), (0.07, 0.05)], p.wall, profile=ft.circle(6), soft=False,
             normal_hint=(0, 0, 1))


def wreck_truss_a():
    """坠落的系索桁柱：局部建柱 → 撕裂端变形 → 世界变换 → 裁掉地下 → 土堤、托块、线缆扇、拆解板堆 → 居中收尾。"""
    rng = random.Random(4207)
    p = ck.new_piece(KEY)
    _longerons(p, (1, 9.0))
    _frames(p)
    exit_pt = _core(p)
    glow_pts = _skin(p, rng)
    _deform_torn_end(p)
    M = _world()
    p.transform(M)
    ck.clip_below(p, CLIP_Z)
    _berm(p, M, rng)
    _support(p, M, rng)
    tip = M @ Vector((exit_pt.x - 0.3, exit_pt.y, exit_pt.z - 0.15))
    d = M.to_3x3() @ Vector((1, 0, 0))
    ck.cable_drape(p, tip, d, 0.0, 9, rng, p.roof, slot_alt=p.wall, out=(0.3, 0.9), back=(0.4, 2.4))
    ck.fibre_fan(p, tip + d * 0.1, d, 16, rng, p.wall, length=(0.6, 1.4), spread=0.9)
    work1 = _salvage(p, M, rng)
    _debris(p, M, rng)
    ck.facet_all_small(p)
    end = M @ Vector((L, 0, 0))
    p.socket("socket.work.0", (end.x - 0.5, end.y - 2.6, 0.0))
    p.socket("socket.work.1", work1)
    g = M @ glow_pts[len(glow_pts) // 2]
    p.socket("socket.glow.0", (g.x, g.y, g.z + 0.15))
    ck.recenter(p)
    return hd.finish_hd(p, rust_height=0.5)
