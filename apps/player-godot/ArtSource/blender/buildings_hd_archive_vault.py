"""战前档案库（城外节点）HD 模型：半埋在土堤里的战前混凝土门户 + 半开的防爆门 + 2964 年拾荒营地。

核心职责：土堤为闭合高度场（中部台地、两翼贴着八字挡土墙的土坡、门前通道清空、边缘沉入地面以下）；
          混凝土门户为阶梯式端墙（中段高、两侧低）、压顶檐、门框线脚、两道导爆翼板、八字挡土墙与压顶、断角露筋；
          防爆门两扇（左扇关闭带三道锁杆与锁轮，右扇外开 35°），肋格、铆钉、铰链筒，门洞内衬隧道与端墙；
          门前开裂的混凝土坪；通风竖井、倒塌天线阵、测量标志与拾荒营地见 buildings_hd_archive_vault_camp。
交互契约：archive_vault() 返回 kit_hd.finish_hd(..., ground_z=-1.0) 的 (对象, 挂点)；对象 bld.archive-vault.t1.lod0；
          槽 wall=混凝土（门户、挡墙、碎块）、roof=苔藓（土堤、营地橄榄色苫布与铺盖）、trim=锈铁（门、天线、绞车、货箱、梯、灯杆）；
          挂点 socket.smoke.0（营地烧火桶口）、socket.door（门缝前坪地面）。Blender 内 −Y 为正面。
约束与禁忌：几何 z ≥ −1.0（仅本资产允许下沉）、占地 ≤ 22.5×22.5；不写文字；随机数只用固定种子；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import buildings_hd_archive_vault_camp as camp
import dressing_kit as dk
import frontier_kit as ft
import kit_hd as hd
from buildings_hd_stonework import box, cols, soften_small
from frontier_kit import UP

HEAD_Y0, HEAD_Y1, HALF_W, DOOR_W, DOOR_H = -1.5, 0.6, 6.0, 5.2, 4.6
Z_MID, Z_SIDE = 6.2, 4.6
WING_Y0, WING_Y1 = -1.5, -6.5
DOOR_Y = -0.9


def wing_in(y: float) -> float:
    """八字挡土墙内侧面 x（随 y 向前外撇）。"""
    t = min(1.0, max(0.0, (WING_Y0 - y) / (WING_Y0 - WING_Y1)))
    return HALF_W + 1.6 * t


def wing_top(y: float) -> float:
    t = min(1.0, max(0.0, (WING_Y0 - y) / (WING_Y0 - WING_Y1)))
    return 4.4 + (0.9 - 4.4) * t


def berm_h(x: float, y: float) -> float:
    """土堤高度：中部台地（椭圆、平顶缓肩）与贴墙土坡取大值；门前通道与挡墙以内清空到地面以下。"""
    if y < HEAD_Y0 + 0.05:
        if y >= WING_Y1 - 0.1 and abs(x) < wing_in(y) + 0.35:
            return -0.6
        if y < WING_Y1 - 0.1 and abs(x) < 7.9:
            return -0.6
    elif abs(x) < DOOR_W / 2 + 0.45 and y <= HEAD_Y1 + 0.05:
        return Z_MID + 0.35
    t = math.hypot(x / 10.6, (y - 1.8) / 8.6)
    u = min(1.0, max(0.0, (t - 0.3) / 0.7))
    h = 7.3 * (1 - u * u * (3 - 2 * u)) if t <= 1.0 else -3.0 * (t - 1.0)
    # 贴墙土坡：沿挡墙外侧向外衰减，前后两端淡出；与台地以多项式平滑取大，避免折痕。
    fade = min(1.0, max(0.0, (HEAD_Y0 + 0.9 - y) / 0.9)) * min(1.0, max(0.0, (y - WING_Y1 + 0.6) / 0.5))
    d = abs(x) - (wing_in(y) + 0.7)
    if fade > 0.0 and d > -0.4:
        reach = max(d, 0.0) / 4.2
        lobe = (wing_top(y) - 0.1) * max(0.0, 1 - reach) ** (0.7 + reach) * fade
        k = 1.0
        h = max(h, lobe) + max(k - abs(h - lobe), 0.0) ** 2 / (4 * k)
    if h > 0.05:
        h += min(1.0, h / 1.5) * (0.24 * math.sin(0.9 * x + 0.4 * y) * math.cos(0.7 * y - 0.3 * x)
                                  + 0.1 * math.sin(2.3 * x + 1.1) * math.sin(1.9 * y))
    return max(-0.6, h - 0.12)


def berm(p, slot: str, x0: float = -11.0, x1: float = 11.0, y0: float = -7.5, y1: float = 10.5, cell: float = 0.2):
    """土堤表面：规则网格高度场（软面平滑），只保留露出地面的格子；端墙门洞上方一排过渡格挖空（藏在压顶下），
    避免高度突变的过渡面穿过门洞。外缘平滑沉到地面以下、通道格子沉在 −0.6 米，由地形遮住。"""
    nx, ny = round((x1 - x0) / cell), round((y1 - y0) / cell)
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    hs = [[berm_h(x, y) for x in xs] for y in ys]
    verts = {}

    def vert(i, j):
        key = (i, j)
        if key not in verts:
            verts[key] = p.bm.verts.new((xs[i], ys[j], hs[j][i]))
        return verts[key]

    for j in range(ny):
        for i in range(nx):
            corners = (hs[j][i], hs[j][i + 1], hs[j + 1][i + 1], hs[j + 1][i])
            if max(corners) < -0.5:
                continue
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if abs(cx) < DOOR_W / 2 + 0.4 and HEAD_Y0 < cy < HEAD_Y0 + cell:
                continue
            ft._face(p, (vert(i, j), vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1)), slot, True)


# ---------------------------------------------------------------------------
# 门户
# ---------------------------------------------------------------------------

def portal(p, concrete, rust, rng: random.Random):
    """阶梯式端墙、压顶、门框线脚、导爆翼板、八字挡土墙与压顶、门洞钢衬、门内隧道、旧灯具与线管、断角露筋。"""
    y0, y1 = HEAD_Y0, HEAD_Y1
    yc, d = (y0 + y1) / 2, y1 - y0
    half = DOOR_W / 2
    for s in (-1, 1):
        box(p, (s * (HALF_W + 3.6) / 2, yc, (Z_SIDE - 0.4) / 2), (HALF_W - 3.6, d, Z_SIDE + 0.4), concrete, facet=False)
        box(p, (s * (3.6 + half) / 2, yc, (Z_MID - 0.4) / 2), (3.6 - half, d, Z_MID + 0.4), concrete, facet=False)
        box(p, (s * (HALF_W + 3.55) / 2, yc - 0.12, Z_SIDE + 0.17), (HALF_W - 3.5 + 0.1, d + 0.3, 0.34), concrete, facet=False)
        box(p, (s * (half + 0.33), y0 - 0.15, DOOR_H / 2), (0.66, 0.3, DOOR_H), concrete, facet=False)
        # 导爆翼板：上窄下宽的斜面肋。
        fx0 = s * 4.75
        hd.faces_hexa(p, [Vector((fx0 + dx, y0 - dy, z)) for z, depth in ((-0.3, 0.95), (Z_SIDE - 0.1, 0.35))
                          for dy in (0.0, depth) for dx in (-0.26, 0.26)], concrete)
        # 八字挡土墙：内侧面外撇、顶面前低后高，带压顶。
        corners = []
        for z_of in (lambda y: -0.6, wing_top):
            for y in (WING_Y0, WING_Y1):
                for off in (0.0, 0.7):
                    corners.append(Vector((s * (wing_in(y) + off), y, z_of(y))))
        hd.faces_hexa(p, corners, concrete)
        cap = []
        for z_add in (0.0, 0.22):
            for y in (WING_Y0 + 0.1, WING_Y1 - 0.12):
                for off in (-0.08, 0.78):
                    cap.append(Vector((s * (wing_in(y) + off), y, wing_top(y) + z_add)))
        hd.faces_hexa(p, cap, concrete)
        box(p, (s * (wing_in(WING_Y1) + 0.35), WING_Y1 - 0.25, 0.25), (1.2, 0.5, 0.5), concrete, facet=False)
    box(p, (0, yc, (DOOR_H + Z_MID) / 2), (DOOR_W, d, Z_MID - DOOR_H), concrete, facet=False)
    box(p, (0, yc - 0.15, Z_MID + 0.24), (7.6, d + 0.4, 0.48), concrete, facet=False)
    box(p, (0, y0 - 0.15, DOOR_H + 0.33), (DOOR_W + 1.32, 0.3, 0.66), concrete, facet=False)
    for s in (-1, 1):
        for z in (1.6, 3.2):
            box(p, (s * 5.3, y0 - 0.01, z), (1.0, 0.04, 0.03), concrete)
    # 门洞钢衬与门内隧道（地坪、侧墙、顶、尽端墙）。
    for s in (-1, 1):
        box(p, (s * (half - 0.05), (y0 + DOOR_Y) / 2, DOOR_H / 2), (0.1, DOOR_Y - y0 + 0.4, DOOR_H), rust)
    box(p, (0, (y0 + DOOR_Y) / 2, DOOR_H - 0.05), (DOOR_W, DOOR_Y - y0 + 0.4, 0.1), rust)
    box(p, (0, 1.8, -0.15), (DOOR_W + 0.6, 6.0, 0.3), concrete)
    for s in (-1, 1):
        box(p, (s * (half + 0.15), 1.9, DOOR_H / 2), (0.3, 5.0, DOOR_H + 0.6), concrete)
    box(p, (0, 1.9, DOOR_H + 0.2), (DOOR_W + 0.6, 5.0, 0.4), concrete)
    box(p, (0, 4.5, DOOR_H / 2), (DOOR_W, 0.3, DOOR_H), concrete)
    # 端墙上旧灯具（一盏灯罩尚存，另一盏碎了）与锈蚀线管。
    for s, intact in ((-1, True), (1, False)):
        x = s * 1.9
        box(p, (x, y0 - 0.42, DOOR_H + 0.95), (0.55, 0.32, 0.3), rust)
        box(p, (x, y0 - 0.25, DOOR_H + 1.12), (0.12, 0.2, 0.12), rust)
        if intact:
            p.mark_glass(box(p, (x, y0 - 0.42, DOOR_H + 0.78), (0.45, 0.24, 0.05), rust))
    for x0, x1, z in ((-5.6, -2.8, 5.55), (2.8, 5.6, 5.0)):
        ft.tube(p, (x0, y0 - 0.08, z), (x1, y0 - 0.08, z), 0.045, rust, 6)
        for x in (x0 + 0.4, (x0 + x1) / 2, x1 - 0.4):
            box(p, (x, y0 - 0.05, z), (0.06, 0.1, 0.14), rust)
    ft.sweep(p, [Vector((5.6, y0 - 0.08, 5.0)), Vector((5.7, y0 - 0.08, 4.9)), Vector((5.7, y0 - 0.08, 0.4))], 0.045, rust, 6)
    box(p, (5.7, y0 - 0.18, 1.3), (0.45, 0.25, 0.6), rust)
    # 右上断角：缺块、露筋、掉落碎块。
    for k in range(5):
        dk.rebar(p, (HALF_W - 0.2 - k * 0.22, y0 + 0.1 + (k % 2) * 0.3, Z_SIDE + 0.32), (0.3, -0.6, 0.6), 0.5 + 0.1 * k, rust, rng)
    dk.rubble(p, (HALF_W - 0.6, y0 - 0.9, 0.0), 1.1, concrete, rng, count=7, size=(0.25, 0.6), flat=0.45)


# ---------------------------------------------------------------------------
# 防爆门
# ---------------------------------------------------------------------------

def _leaf(p, hinge, angle: float, direction: int, rust, locked: bool):
    """一扇防爆门：厚钢板 + 外侧肋格 + 周边铆钉 + 铰链筒；locked 时带三道锁杆、导座与锁轮。"""
    w, h, t = DOOR_W / 2 - 0.06, DOOR_H - 0.1, 0.42
    m = Matrix.Translation(Vector(hinge)) @ Matrix.Rotation(angle, 4, "Z")
    cx = direction * w / 2
    hd.oblock(p, m, (cx, 0, h / 2 + 0.05), (w, t, h), rust)
    face = -t / 2 - 0.05
    for k in range(4):
        x = direction * (0.18 + (w - 0.36) * k / 3)
        hd.oblock(p, m, (x, face, h / 2 + 0.05), (0.16, 0.1, h - 0.2), rust, facet=True)
    for k in range(5):
        hd.oblock(p, m, (cx, face, 0.2 + (h - 0.3) * k / 4), (w - 0.1, 0.1, 0.14), rust, facet=True)
    for k in range(9):
        x = direction * (0.27 + (w - 0.54) * (k + 0.5) / 9)
        for z in (0.42, h - 0.22):
            hd.oblock(p, m, (x, -t / 2 - 0.02, z), (0.05, 0.04, 0.05), rust, facet=True)
    for z in (0.7, h / 2, h - 0.6):
        ft.lathe(p, [(0.0, z - 0.32), (0.2, z - 0.32), (0.2, z + 0.32), (0.0, z + 0.32)], rust, 10,
                 matrix=m @ Matrix.Translation((direction * -0.08, -t / 2 - 0.05, 0)), soft=True)
    for z in (0.9, h / 2 + 0.05, h - 0.75):
        if locked:
            hd.oblock(p, m, (direction * (w - 0.8), face - 0.12, z), (1.4, 0.14, 0.16), rust)
            for x in (w - 1.35, w - 0.3):
                hd.oblock(p, m, (direction * x, face - 0.1, z), (0.12, 0.2, 0.3), rust, facet=True)
        else:
            hd.oblock(p, m, (direction * (w - 0.12), t / 2 + 0.1, z), (0.24, 0.2, 0.36), rust, facet=True)
    if locked:
        dk.handwheel(p, m @ Vector((direction * w * 0.45, face - 0.15, h / 2 + 0.05)), m.to_3x3() @ Vector((0, -1, 0)), 0.42, rust)


def blast_door(p, concrete, rust):
    """左扇关闭（锁杆插入门框受座），右扇外开约 35°；门框两侧锁杆受座。"""
    half = DOOR_W / 2
    _leaf(p, (-half + 0.04, DOOR_Y, 0.08), 0.0, 1, rust, True)
    _leaf(p, (half - 0.04, DOOR_Y, 0.08), math.radians(35), -1, rust, False)
    box(p, (0, DOOR_Y - 0.05, 0.04), (DOOR_W, 0.5, 0.08), rust)


def apron(p, concrete, rng: random.Random):
    """门前混凝土坪：三块开裂错台的板。"""
    pieces = [(-1.5, -3.6, 0.0), (-3.6, -5.4, 0.04), (-5.4, -6.55, -0.02)]
    for ya, yb, lift in pieces:
        xa, xb = wing_in(ya) - 0.05, wing_in(yb) - 0.05
        poly = [(-xa, ya), (-xb, yb + 0.03), (xb, yb + 0.03), (xa, ya)]
        p.builder.prism([(x, y - 0.02) for x, y in poly], -0.3, 0.12 + lift, concrete, cap_top=True, cap_bottom=True)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------

def archive_vault():
    """战前档案库：城外节点，3×3 占地（≤22.5×22.5），土堤顶约 7.4 米，天线残桩约 13 米。"""
    concrete, moss, rust = hd.materials("archive-vault", ("wall", "trim.architecture.concrete", (0.6, 0.6, 0.58), 3.0),
                                        ("roof", "trim.nature.moss", (0.5, 0.52, 0.43), 3.0),
                                        ("trim", "trim.metal.rust", (0.56, 0.46, 0.39), 1.5, 1.0))
    p = hd.new_piece("bld.archive-vault.t1.lod0", [concrete, moss, rust])
    rng = random.Random(64)
    berm(p, moss)
    portal(p, concrete, rust, rng)
    blast_door(p, concrete, rust)
    apron(p, concrete, rng)
    camp.berm_rubble(p, concrete, rng, berm_h)
    camp.vent_shafts(p, concrete, rust, berm_h)
    camp.berm_details(p, concrete, rust, berm_h)
    camp.perimeter_fence(p, concrete, rust, rng, berm_h)
    camp.scav_trail(p, concrete, rust, moss, rng, berm_h)
    camp.antenna_array(p, concrete, rust, rng, berm_h)
    camp.survey_markers(p, concrete, rust, moss, berm_h)
    camp.scavenger_camp(p, concrete, moss, rust, rng, wing_in, wing_top, Z_SIDE + 0.34)
    p.socket("socket.door", (0.6, -3.2, 0.0))
    soften_small(p, 0.12)
    return hd.finish_hd(p, ground_z=-1.0, rust_height=2.2)
