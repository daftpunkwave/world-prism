"""泊星者残轨场：立着半埋的轨道环壳弧段（alien-wreck-truss-b）。

核心职责：一段外半径 14.5 米的轨道环舱壳体弧（截面 6 × 3 米的倒 U 形：带倒角的浅色外蒙皮 + 两侧侧壁），立在地上并
          向后倾 14°——左端扎进撞击土堤，右端撕裂、斜插地面；外蒙皮与侧壁每 0.6 米一道 V 形接缝、每 1.8 米一道凸起
          深色大刻度环；壳内每 1.8 米一道深色 U 形径向肋，内蒙皮只剩两段；正面侧壁上一扇倒角六边形检修舱门（门楣残存
          冷光）；弧顶附近两节外蒙皮被泊星者整齐切走（深色切面、下一块已划好切割线、挂编号牌），切下的弧板码放在正面
          地上；撕裂端分层参差、一块蒙皮外卷、线缆垂落并在地上盘绕。
交互契约：wreck_truss_b() 返回 (obj, attachments)；挂点 socket.work.0（板垛前地面）、socket.work.1（舱门下地面）、
          socket.glow.0（舱门门楣灯）。弧在局部 XZ 平面建（_arc），整体后倾、下沉到撕裂端入土 0.35 米，裁掉 −1.45 米以下，
          再建地面物件并把占地中心移到原点。
约束与禁忌：不用锈蚀/油漆材质；冷光只在舱门门楣与一个状态口；随机数固定种子；单文件 < 500 行。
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

KEY = "alien-wreck-truss-b"
RO = 14.5           # 外蒙皮外半径
W = 6.0             # 截面宽（沿环轴）
D = 3.0             # 截面径向深
SKIN = 0.3
TW = 0.2
CH = 0.25           # 外蒙皮两肩倒角
ZC = -5.1           # 环心高度（地下）
S_R, S_L = 6.0, RO * math.radians(176.0)
KINK = math.radians(55.0)   # 右腿被掰直的起点（环角）
FLAT = 1.6
CUT = (9.0, 12.6)   # 被切走的外蒙皮（外缘弧长）
CROWN = 0.4         # 外蒙皮截面隆起（两肩比中线低）
BAND = (RO - 1.95, RO - 1.45)   # 侧壁窗带（u 范围）
LIT = ((14.4, 16.2), (25.2, 26.1))   # 正面窗带残存冷光段（外缘弧长）
DENT = (28.0, -0.6)  # 撞击凹陷（弧长, v）
LEAN = math.radians(-9.0)
TWIST = math.radians(-24.0)
HOLE = (35.0, 37.4)  # 左腿上方一处撕破的外蒙皮
CLIP_Z = -1.45
HATCH_S = 8.1


def _arc(th: float, v: float, u: float) -> Vector:
    """弧坐标 → 局部：th=外缘弧长/RO、v 沿环轴（+v 为正面 −Y）、u 为到环心距离。环角 < KINK 的右腿撞击时被掰直：
    改沿半径 RO×FLAT 的圆继续（外缘弧长与法向连续，0.6 米接缝节距不变）。"""
    d = RO - u
    if th >= KINK:
        return Vector((u * math.cos(th), -v, ZC + u * math.sin(th)))
    r2 = RO * FLAT
    cx, cz = (RO - r2) * math.cos(KINK), ZC + (RO - r2) * math.sin(KINK)
    phi = KINK - (KINK - th) * RO / r2
    return Vector((cx + (r2 - d) * math.cos(phi), -v, cz + (r2 - d) * math.sin(phi)))


def _axes(th: float, v: float, u: float):
    """弧上一点及其切向（环角增大方向）与径向（向外）单位向量。"""
    q = _arc(th, v, u)
    e = 1e-3
    return q, (_arc(th + e, v, u) - _arc(th - e, v, u)).normalized(), (_arc(th, v, u + 1.0) - q).normalized()


def _stations(s0: float, s1: float):
    """标尺站位 [(s, 外表面偏移, 到下一站位的段类型)]：0.6 米一道 V 形浅缝，1.8 米一道凸起深色环。"""
    out = [(s0, 0.0, "hull")]
    k = math.ceil(s0 / ck.PITCH)
    while ck.PITCH * k < s1 - 0.12:
        s = ck.PITCH * k
        if s > s0 + 0.12:
            if k % 3 == 0:
                out += [(s - 0.08, 0.0, "alloy"), (s - 0.055, 0.05, "alloy"), (s + 0.055, 0.05, "alloy"), (s + 0.08, 0.0, "hull")]
            else:
                out += [(s - 0.03, 0.0, "hull"), (s, -0.025, "hull"), (s + 0.03, 0.0, "hull")]
        k += 1
    out.append((s1, 0.0, "hull"))
    return out


def _dent(s: float, v: float) -> float:
    """弧顶左侧一处撞击凹陷 + 右腿被掰直处一道横贯的折痕（向环心压下）。"""
    crease = 0.3 * math.exp(-((s - KINK * RO) / 0.7) ** 2)
    return 0.6 * math.exp(-((s - DENT[0]) / 1.6) ** 2) * math.exp(-((v - DENT[1]) / 1.9) ** 2) + crease


def _arc_beam(p, st, prof, outer, slot_of, jag=None, caps=(None, None), dent: bool = False):
    """沿弧的分槽棱柱：st 为 _stations 站位，prof=[(v, u)] 逆时针；outer={点序号: 法向 (dv, du)} 的点吃刻度偏移；
    slot_of(i, j, kind) 给站位段 i、截面边 j 的槽；jag(i, j) 给逐点环角扰动（撕裂端参差）；dent=True 时叠加撞击凹陷。"""
    def warp(i, j, q):
        v, u = prof[j]
        n = outer.get(j)
        if n:
            v, u = v + n[0] * st[i][1], u + n[1] * st[i][1]
        if dent:
            u -= _dent(st[i][0], v)
        return _arc(q.x + (jag(i, j) if jag else 0.0), v, u)

    stations = [(s / RO, 1.0) for s, _, _ in st]
    return ck.beam(p, Matrix(), stations, prof, lambda i, j: slot_of(i, j, st[i][2]), caps=caps, warp=warp)


def _crown(v: float) -> float:
    return RO - CROWN * (v / (W / 2)) ** 2


def _wall_profile(sign: int):
    """侧壁截面（逆时针）与逐边标签、外表面点：上部一道内凹的窗带（死窗，少数段残存冷光）。"""
    top = RO - CROWN - SKIN
    pts = [(W / 2 - TW, RO - D), (W / 2, RO - D), (W / 2, BAND[0]), (W / 2 - 0.07, BAND[0]), (W / 2 - 0.07, BAND[1]),
           (W / 2, BAND[1]), (W / 2, top), (W / 2 - TW, top)]
    tags = ["lip", "outer", "sill", "band", "sill", "outer", "top", "inner"]
    outer = {1, 2, 3, 4, 5, 6}
    if sign > 0:
        return pts, tags, {k: (1, 0) for k in outer}
    n = len(pts)
    mpts = [(-pts[n - 1 - k][0], pts[n - 1 - k][1]) for k in range(n)]
    mtags = [tags[(n - 2 - k) % n] for k in range(n)]
    return mpts, mtags, {n - 1 - k: (-1, 0) for k in outer}


def _hull(p, rng):
    """外蒙皮（隆起截面、两道纵缝分三条板带；中段被切走一截、弧顶左侧凹陷）+ 两侧侧壁（窗带）+ 两段内蒙皮 + U 形径向肋；
    右端分层参差撕裂。"""
    kinds = {"hull": p.wall, "alloy": p.roof}
    g = 0.03
    top = [(-W / 2, _crown(W / 2) - SKIN), (0.0, RO - SKIN), (W / 2, _crown(W / 2) - SKIN), (W / 2, _crown(W / 2)),
           (1.55, _crown(1.55)), (1.5, _crown(1.5) - g), (1.45, _crown(1.45)), (0.0, RO),
           (-1.45, _crown(1.45)), (-1.5, _crown(1.5) - g), (-1.55, _crown(1.55)), (-W / 2, _crown(W / 2))]
    top_outer = {0: (-1, 0), 2: (1, 0), 3: (1, 0), **{k: (0, 1) for k in range(4, 11)}, 11: (-1, 0)}
    tear = [rng.uniform(-0.045, 0.035) for _ in top]
    jag_top = lambda i, j: tear[j] if i == 0 else 0.0  # noqa: E731；局部参数化采样，不引入全局状态
    skin_slot = lambda i, j, kind: p.roof if j in (0, 1) else kinds[kind]  # noqa: E731；局部参数化采样，不引入全局状态
    _arc_beam(p, _stations(S_R, CUT[0]), top, top_outer, skin_slot, jag_top, caps=(p.roof, p.roof), dent=True)
    st = _stations(CUT[1], HOLE[0])
    hole_a = [rng.uniform(-0.05, 0.03) for _ in top]
    _arc_beam(p, st, top, top_outer, skin_slot, lambda i, j, n=len(st): hole_a[j] if i == n - 1 else 0.0,
              caps=(p.roof, p.roof), dent=True)
    hole_b = [rng.uniform(-0.03, 0.05) for _ in top]
    _arc_beam(p, _stations(HOLE[1], S_L), top, top_outer, skin_slot, lambda i, j: hole_b[j] if i == 0 else 0.0,
              caps=(p.roof, None), dent=True)
    # 侧壁：正面（+v）比外蒙皮短 0.5 米、背面短 1.1 米（层层撕开）；正面窗带两段残存冷光。
    for sign, s0 in ((1, S_R + 0.5), (-1, S_R + 1.1)):
        prof, tags, outer = _wall_profile(sign)
        st = _stations(s0, S_L)
        tw = [rng.uniform(-0.05, 0.05) for _ in prof]

        def slot(i, j, kind, tags=tags, st=st, sign=sign):
            tag = tags[j]
            if tag == "outer":
                return kinds[kind]
            if tag == "band" and sign > 0 and any(a <= st[i][0] < b for a, b in LIT):
                return p.glow
            return p.roof

        _arc_beam(p, st, prof, outer, slot, lambda i, j, tw=tw: tw[j] if i == 0 else 0.0, caps=(p.roof, None), dent=True)
    # 内蒙皮只剩两段（朝环心一面浅色），撕口参差。
    inner = [(-W / 2 + TW, RO - D), (W / 2 - TW, RO - D), (W / 2 - TW, RO - D + 0.18), (-W / 2 + TW, RO - D + 0.18)]
    for a, b in ((17.0, 22.7), (31.5, S_L)):
        st = [(a + (b - a) * k / 8, 0.0, "hull") for k in range(9)]
        jt = [rng.uniform(-0.04, 0.04) for _ in inner]
        _arc_beam(p, st, inner, {}, lambda i, j, kind: p.wall if j == 0 else p.roof,
                  lambda i, j, jt=jt, n=len(st): jt[j] if i in (0, n - 1) and not (i == n - 1 and b == S_L) else 0.0,
                  caps=(p.roof, p.roof))
    # 径向 U 形肋（每 1.8 米，伸到侧壁下缘）。
    a, t, band = W / 2 - TW, 0.28, 0.3
    edge, mid = _crown(a) - SKIN - 0.01, RO - SKIN - 0.01
    u0 = RO - D
    rib = [(-a, u0), (-a + t, u0), (-a + t, edge - band), (0.0, mid - band), (a - t, edge - band), (a - t, u0), (a, u0),
           (a, edge), (0.0, mid), (-a, edge)]
    k = math.ceil((S_R + 1.2) / ck.MAJOR_PITCH)
    while ck.MAJOR_PITCH * k < S_L:
        s = ck.MAJOR_PITCH * k
        st = [(s - 0.11, 0.0, "alloy"), (s + 0.11, 0.0, "alloy")]
        _arc_beam(p, st, rib, {}, lambda i, j, kind: p.roof, caps=(p.roof, p.roof), dent=True)
        k += 1


def _tw(q) -> Vector:
    """整段沿 X 渐增的后扭（左端 0 → 右端 TWIST），让弧像被扭弯的环而不是一座拱。"""
    x, y, z = q
    a = TWIST * min(1.0, max(0.0, (x + RO) / (2 * RO)))
    c, s = math.cos(a), math.sin(a)
    return Vector((x, y * c - z * s, y * s + z * c))


def _twist(p):
    for v in p.bm.verts:
        v.co = _tw(v.co)
    p.sockets = [(n, _tw(loc)) for n, loc in p.sockets]


def _hatch(p):
    """正面侧壁上的倒角六边形检修舱门（门楣冷光条残存）+ 舱门旁编号牌。返回 (门楣灯点, 门下地面点)（局部）。"""
    origin, tangent, _ = _axes(HATCH_S / RO, W / 2, RO - D + 0.3)
    m = ak.frame(origin, tangent, (0.0, -1.0, 0.0))
    clear = ak.portal(p, m, 1.3, 2.2, 0.1, 0.12, frame_w=0.17, recess=0.08)
    ck.tag(p, m @ Matrix.Translation((-0.95, 0.008, 1.5)) @ Matrix.Rotation(math.pi, 4, "Z"))
    light = m @ Vector((0.0, 0.3, clear))
    foot = m @ Vector((0.0, 0.0, 0.0))
    return light, foot


def _salvage_marks(p):
    """切口下一块已划好的切割线（深色细条横跨外蒙皮）+ 切口边挂编号牌。"""
    for s in (CUT[0] - ck.MAJOR_PITCH + 0.12, CUT[1] + ck.MAJOR_PITCH - 0.12):
        th = s / RO
        for vc in (-2.4, -1.2, 0.0, 1.2, 2.4):
            slope = -2 * CROWN * vc / (W / 2) ** 2
            q, tan, rad = _axes(th, vc, _crown(vc))
            m = ak.frame(q, Vector((0.0, -1.0, 0.0)) + rad * slope, -tan)
            ck.cut_line(p, m, 1.18)
    q, tan, _ = _axes((CUT[0] - 0.25) / RO, W / 2 + 0.01, RO - 0.6)
    ck.tag(p, ak.frame(q, tan, (0.0, -1.0, 0.0)) @ Matrix.Rotation(math.pi, 4, "Z"))


def _transform(p):
    """扭弯 → 后倾 LEAN → 整体下沉使撕裂端入土 0.35 米；返回局部弧坐标 → 世界的映射函数。"""
    _twist(p)
    lean = Matrix.Rotation(LEAN, 4, "X")
    p.transform(lean)
    x_tip = RO * math.cos(S_R / RO) - 1.6
    zmin = min(v.co.z for v in p.bm.verts if v.co.x > x_tip)
    M = Matrix.Translation((0.0, 0.0, -(zmin + 0.35))) @ lean
    p.transform(Matrix.Translation((0.0, 0.0, -(zmin + 0.35))))
    return lambda q: M @ _tw(q)


def _entry(wm) -> tuple[Vector, float]:
    """左端外蒙皮顶线入土点（世界）与该处的环角。"""
    th = S_L / RO
    while th > math.radians(120):
        q = wm(_arc(th, 0.0, RO))
        if q.z > 0.2:
            return q, th
        th -= math.radians(0.5)
    return wm(_arc(th, 0.0, RO)), th


def _berm(p, wm, rng):
    """左端撞击土堤：入土点外侧被推起的土脊 + 两侧土肩，四周收到地面；表面散冻土块。"""
    e, _ = _entry(wm)
    x0, x1, y0, y1 = e.x - 2.6, e.x + 4.2, e.y - 5.2, e.y + 5.2

    def height(x, y):
        a, lat = x - e.x, y - e.y
        push = 1.9 * math.exp(-((a + 0.6) / 1.3) ** 2) * math.exp(-(lat / 4.0) ** 2)
        shoulder = 1.3 * math.exp(-((a - 0.9) / 1.4) ** 2) * math.exp(-((abs(lat) - 3.4) / 1.1) ** 2)
        fill = 1.6 * math.exp(-((a - 0.3) / 1.5) ** 2) * math.exp(-(lat / 3.2) ** 4)
        ripple = 0.15 * math.sin(1.9 * x + 0.7 * y) * math.sin(1.4 * y - 0.5 * x) + 0.07 * math.sin(3.3 * x - 2.1 * y)
        h = max(push, shoulder, fill)
        edge = min(x - x0, x1 - x, y - y0, y1 - y)
        return (h + ripple * min(1.0, h)) * min(1.0, max(0.0, edge / 1.1)) ** 1.5 - 0.03

    dk.heightfield(p, x0, x1, y0, y1, 14, 18, height, lambda c: p.trim, base=-0.5)
    for _ in range(12):
        q = Vector((e.x + rng.uniform(-1.8, 3.4), e.y + rng.uniform(-4.4, 4.4)))
        sz = rng.uniform(0.3, 0.75)
        ft.stone(p, (q.x, q.y, max(0.0, height(q.x, q.y)) + sz * 0.12), (sz, sz * rng.uniform(0.6, 0.9), sz * 0.5), p.trim,
                 rng, yaw=rng.uniform(0, math.pi), pitch=rng.uniform(-0.4, 0.4), chamfer=0.3)


def _torn_end(p, wm, rng):
    """右端：翻卷的一块外蒙皮、垂落盘地的线缆、断口细纤维、地面刮起的土与碎片。"""
    th = S_R / RO + 0.03
    hinge = wm(_arc(th, -0.6, _crown(0.6)))
    tan = (wm(_arc(th - 0.05, -0.6, _crown(0.6))) - hinge).normalized()
    radial = (wm(_arc(th, -0.6, RO + 1.0)) - hinge).normalized()
    side = tan.cross(radial).normalized()
    # 外蒙皮从撕口处向上、向弧顶方向翻卷（香蕉皮式）。
    m = Matrix.Translation(hinge) @ ak.frame((0, 0, 0), -side, -tan)
    ck.curl_panel(p, m, 2.2, 2.0, 0.08, 1.3, p.wall, p.roof, twist=0.4)
    core = wm(_arc(th + 0.07, 0.3, RO - D * 0.55))
    ck.cable_drape(p, core, tan + Vector((0, 0, -0.4)), 0.0, 7, rng, p.roof, slot_alt=p.wall, out=(0.2, 0.6),
                   back=(0.5, 1.6), radius=(0.04, 0.08))
    ck.fibre_fan(p, core + tan * 0.2, tan, 12, rng, p.wall, length=(0.5, 1.1))
    tip = wm(_arc(S_R / RO, 0.0, RO - D / 2))
    for k, off in enumerate((-2.6, 2.4)):
        ck.berm(p, (tip.x - 0.6, tip.y + off, 0.0), 1.6, 1.0, 0.55, rng, yaw=0.3 * k)
    for k in range(4):
        q = (tip.x - 2.5 - 1.6 * k + rng.uniform(-0.4, 0.4), tip.y + rng.choice((-1, 1)) * rng.uniform(3.2, 4.4), 0.04)
        mm = ft.place(q, rng.uniform(0, math.pi), rng.uniform(-0.12, 0.12), rng.uniform(-0.2, 0.2))
        ck.slab(p, mm, -0.45, 0.45, -0.3, 0.3, -0.05, 0.03, p.wall if k % 2 else p.roof, p.roof,
                skew=lambda x, y: 0.1 * (x / 0.45) ** 2)


def _stacks(p, wm, rng):
    """切下的弧板：正面两垛（编号牌）+ 一垛六角垫木；返回作业点。"""
    # 拆解分拣点设在弧下中央（有遮挡、离切口不远）。
    top = wm(_arc(math.pi / 2, 0.0, RO))
    base = Vector((top.x + 2.4, top.y - 2.6, 0.0))
    z1 = ck.panel_stack(p, base, 0.08, (2.5, 1.7), 5, rng, p.wall, p.roof, thick=0.09)
    m0 = Matrix.Translation(base) @ Matrix.Rotation(0.08, 4, "Z")
    ck.tag(p, m0 @ Matrix.Translation((0.5, -0.86, z1 - 0.22)))
    b2 = base + Vector((-3.0, 0.3, 0.0))
    z2 = ck.panel_stack(p, b2, -0.25, (2.5, 1.7), 3, rng, p.wall, p.roof, thick=0.09)
    ck.tag(p, Matrix.Translation(b2) @ Matrix.Rotation(-0.25, 4, "Z") @ Matrix.Translation((-0.4, -0.86, z2 - 0.15)), ticks=2)
    ck.crib(p, (base.x - 5.5, base.y + 0.1, 0.0), 0.5, 3, p.roof, length=1.4, end_slot=p.wall)
    return Vector((base.x - 0.6, base.y - 1.5, 0.0))


def wreck_truss_b():
    """环壳弧段：建壳（局部弧坐标）→ 舱门、切割线 → 后倾下沉 → 裁地下 → 土堤、撕裂端、板垛 → 居中收尾。"""
    rng = random.Random(5311)
    p = ck.new_piece(KEY)
    _hull(p, rng)
    light, foot = _hatch(p)
    _salvage_marks(p)
    wm = _transform(p)
    ck.clip_below(p, CLIP_Z)
    _berm(p, wm, rng)
    _torn_end(p, wm, rng)
    work0 = _stacks(p, wm, rng)
    ck.facet_all_small(p)
    foot_w = wm(foot)
    p.socket("socket.work.0", work0)
    p.socket("socket.work.1", (foot_w.x, foot_w.y - 1.0, 0.0))
    p.socket("socket.glow.0", wm(light))
    ck.recenter(p)
    return hd.finish_hd(p, rust_height=0.5)
