"""巡裔畜栏 fauna-pen 的器物：兽皮绑扎的杆门与门柱（门柱顶挂兽颅）、掏空的原木水槽、压石兽皮盖着的草料/地衣垛、舔盐石。

核心职责：给 frontier_hd_fauna_b_pen.pen 提供门、槽、垛与盐石；只用野石、兽皮、骨、浮木与生皮绳，杆件交叉处用皮绳绑扎，
          门轴是绕门柱与门边杆的生皮绳圈，没有锯材、钉子与金属。
交互契约：函数写入同一 frontier_kit.Piece，槽名由调用方传入；gate 返回门外地面点（socket.door 由调用方决定）；
          trough / hay_pile 返回旁边的站位地面点（socket.work.*）。
约束与禁忌：随机数由调用方传入固定种子的 random.Random；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

from mathutils import Matrix, Vector

import frontier_hd_fauna_b_kit as fk
import frontier_kit as ft
from frontier_kit import UP


def skull(p, top, out, bone, hide, rng: random.Random):
    """门柱顶的驮兽头骨：颅骨 + 前伸下垂的吻部 + 向两侧上弯的角；面朝 out。"""
    top, f = Vector(top), Vector(out).normalized()
    s = f.cross(UP).normalized()
    yaw = math.atan2(f.y, f.x)
    c = top + Vector((0, 0, 0.1))
    fk.cobble(p, c, (0.3, 0.26, 0.24), bone, rng, yaw)
    fk.cobble(p, c + f * 0.2 - UP * 0.1, (0.34, 0.15, 0.13), bone, rng, yaw, 0.55)
    for k in (1, -1):
        b = c + s * k * 0.1 + UP * 0.05
        fk.curved(p, [b, b + s * k * 0.28 + UP * 0.02, b + s * k * 0.5 + UP * 0.2 - f * 0.04, b + s * k * 0.5 + UP * 0.42 + f * 0.1],
                  bone, 0.065, 0.014, 3, 6)
    ft.lashing(p, top - Vector((0, 0, 0.05)), UP, 0.13, hide, 2, 0.035, 0.012, 8)


def _post(p, foot, h: float, bone, stone, rng: random.Random, r: float = 0.12):
    """粗浮木门柱：略弯，脚下一圈楔石。返回柱顶点。"""
    foot = Vector(foot)
    top = foot + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), h))
    fk.curved(p, [foot - Vector((0, 0, 0.42)), foot.lerp(top, 0.45) + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0)), top],
              bone, r, r * 0.72, 3, 7)
    for k in range(4):
        a = 2 * math.pi * k / 4 + rng.uniform(-0.3, 0.3)
        size = rng.uniform(0.26, 0.36)
        fk.cobble(p, foot + Vector((math.cos(a) * (r + 0.12), math.sin(a) * (r + 0.12), size * 0.22)), (size, size * 0.8, size * 0.6),
                  stone, rng, a, rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
    return top


def gate(p, left, right, out, stone, hide, bone, rng: random.Random):
    """门洞两侧粗门柱（左柱顶兽颅），杆门关在柱的内侧：两根门边杆 + 四道横杆 + 一道斜撑，交叉处皮绳绑扎；
    左侧两道生皮绳圈作门轴，右侧一道绳圈套住门柱作门闩。返回门外地面点。"""
    left, right, out = Vector(left), Vector(right), Vector(out).normalized()
    d = (right - left).normalized()
    width = (right - left).length
    tl = _post(p, left, 2.2, bone, stone, rng)
    tr = _post(p, right, 2.05, bone, stone, rng)
    skull(p, tl, out, bone, hide, rng)
    fk.bag(p, tr + Vector((0, 0, -0.3)) + out * 0.13, hide, hide, rng, 0.85, 0.16)
    ft.lashing(p, tr - Vector((0, 0, 0.22)), UP, 0.125, hide, 2, 0.035, 0.012, 8)
    inn = -out * 0.2
    s0 = left + d * 0.24 + inn
    s1 = right - d * 0.24 + inn
    for q in (s0, s1):
        fk.pole(p, q + Vector((0, 0, 0.08)), q + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 1.58)), bone, 0.055, 0.045)
    for k, z in enumerate((0.36, 0.74, 1.1, 1.43)):
        zl, zr = z + rng.uniform(-0.09, 0.07), z + rng.uniform(-0.08, 0.09)
        a = s0 - d * rng.uniform(0.08, 0.3) - out * 0.06 * (k % 2) + Vector((0, 0, zl))
        b = s1 + d * rng.uniform(0.08, 0.34) - out * 0.06 * (k % 2) + Vector((0, 0, zr))
        r0 = rng.uniform(0.042, 0.06)
        fk.pole(p, a, b, bone, r0, r0 * 0.7, bow=rng.uniform(0.03, 0.08) * (1 if k % 2 else -1), side=UP)
        for q, zz in ((s0, zl), (s1, zr)):
            ft.lashing(p, q - out * 0.03 * (k % 2) + Vector((0, 0, zz)), d, 0.075, hide, 2, 0.028, 0.01, 6)
    for za, zb, dz in ((0.36, 1.43, 0.0), (1.4, 0.4, 0.05)):
        fk.pole(p, s0 - out * (0.11 + dz) + Vector((0, 0, za)), s1 - out * (0.11 + dz) + Vector((0, 0, zb)), bone, 0.04, 0.032,
                bow=rng.uniform(-0.06, 0.06), side=out)
    # 门轴绳圈（绕左柱与门边杆）与门闩绳圈（绕右柱与门边杆）。
    for post, stile, z in ((left, s0, 0.5), (left, s0, 1.3), (right, s1, 1.2)):
        mid = (post + stile) / 2 + Vector((0, 0, z))
        axis = (stile - post).normalized()
        side = axis.cross(UP).normalized()
        half = (stile - post).length / 2 + 0.11
        ring = [mid + axis * math.cos(t) * half + side * math.sin(t) * 0.14 + UP * 0.03 * math.sin(2 * t)
                for t in (2 * math.pi * i / 10 for i in range(10))]
        ft.sweep(p, ring, 0.022, hide, 4, closed=True)
    center = (left + right) / 2
    return center + out * 1.25 + Vector((0, 0, -center.z))


def trough(p, center, yaw: float, stone, bone, hide, rng: random.Random, length: float = 2.5) -> Vector:
    """掏空的原木水槽：C 形截面的浮木扫掠 + 两端实心堵头，搁在两块垫石上；槽边一只皮桶。返回槽端站位。"""
    c = Vector(center)
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    s = Vector((-d.y, d.x, 0.0))
    radius, zc = 0.33, 0.45
    outer = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in (52, 90, 130, 180, 230, 270, 308)]
    inner = [(0.7 * math.cos(math.radians(a)), 0.74 * math.sin(math.radians(a))) for a in (300, 250, 180, 110, 60)]
    a = c - d * length / 2 + Vector((0, 0, zc))
    b = c + d * length / 2 + Vector((0, 0, zc + 0.02))
    ft.sweep(p, [a.lerp(b, i / 3) for i in range(4)], [(radius * k, radius * k) for k in (0.94, 1.0, 1.0, 0.9)], bone,
             profile=outer + inner, normal_hint=UP)
    for q, k, sgn in ((a, 0.94, 1), (b, 0.9, -1)):
        ft.sweep(p, [q - d * sgn * 0.03, q + d * sgn * 0.14], radius * k * 0.99, bone, 8, normal_hint=UP)
    for t in (0.2, 0.8):
        q = a.lerp(b, t)
        fk.pillow(p, Vector((q.x, q.y, 0.08)), (0.42, 0.72, 0.24), stone, rng, yaw + rng.uniform(-0.15, 0.15), rng.uniform(-0.05, 0.05))
    bucket = c + d * (length / 2 + 0.35) + s * 0.55
    ft.lathe(p, [(0.0, 0.0), (0.16, 0.0), (0.2, 0.18), (0.21, 0.34), (0.17, 0.35), (0.16, 0.2), (0.0, 0.06)], hide, 10, bucket,
             warp=lambda ang, i, rr, z: (rr * (1 - 0.12 * math.sin(ang) ** 2), z))
    ft.sweep(p, [bucket + s * 0.2 + UP * 0.33, bucket + UP * 0.6, bucket - s * 0.2 + UP * 0.33], 0.015, hide, 4)
    for k in range(3):
        fk.cobble(p, c - d * (length / 2 + 0.2) + s * (k - 1) * 0.35 + Vector((0, 0, 0.06)), (0.28, 0.24, 0.14), stone, rng, rng.uniform(0, 3))
    return c - d * (length / 2 + 0.7) - s * 0.3 + Vector((0, 0, -c.z))


def _loaf_z(x: float, y: float, rx: float, ry: float, H: float) -> float:
    t = min(1.0, math.hypot(x / rx, y / ry))
    return H * (1 - t ** 2.4) ** 0.7


def hay_pile(p, center, yaw: float, rx: float, ry: float, H: float, stone, hide, bone, rng: random.Random) -> Vector:
    """草料/地衣垛：长圆起伏的草垛（骨槽色近枯草），一大一小两张兽皮只盖住脊背、四周草料外露，
    两道皮绳横过脊背、两端吊压石，脊上再压两块石头。返回垛前站位。"""
    c = Vector((center[0], center[1], 0.0))
    d = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    s = Vector((-d.y, d.x, 0.0))
    prof = [(0.0, -0.1), (1.04, -0.1)] + [(t, _loaf_z(t, 0.0, 1.0, 1.0, H)) for t in (0.98, 0.85, 0.62, 0.32)] + [(0.0, H)]
    phase = rng.uniform(0, 6)
    ft.lathe(p, prof, bone, 14, (0, 0, 0), matrix=ft.place(c, yaw) @ Matrix.Diagonal((rx, ry, 1.0, 1.0)),
             warp=lambda a, i, r, z: (r * (1 + 0.06 * math.sin(3 * a + phase + i) + 0.04 * math.sin(7 * a + i)), z + 0.04 * math.sin(5 * a + i)))
    for x0, x1, w, lift in ((-0.78, 0.5, 0.82, 0.07), (0.25, 0.92, 0.7, 0.11)):
        grid = []
        for i in range(5):
            row = []
            for j in range(6):
                x = (x0 + (x1 - x0) * j / 5) * rx
                y = (-1 + 2 * i / 4) * ry * w
                edge = i in (0, 4) or j in (0, 5)
                z = _loaf_z(x * 0.97, y * 0.97, rx, ry, H) + lift - (rng.uniform(0.0, 0.07) if edge else 0.0)
                row.append(c + d * x + s * y + Vector((0, 0, max(0.05, z))))
            grid.append(row)
        ft.panel(p, grid, 0.03, hide)
    for xf in (-0.45, 0.55):
        x = xf * rx
        pts = [c + d * x + s * (ry * t) + Vector((0, 0, _loaf_z(x * 0.97, ry * t * 0.97, rx, ry, H) + 0.15)) for t in (-0.8, -0.4, 0.0, 0.4, 0.8)]
        fk.rope_path(p, pts, hide, 0.02, 4)
        for q, sgn in ((pts[0], -1), (pts[-1], 1)):
            fk.weight_stone(p, q + s * sgn * 0.1, hide, stone, rng, max(0.05, q.z - 0.5), 0.3)
    for xf in (-0.1, 0.72):
        x = xf * rx
        fk.cobble(p, c + d * x + Vector((0, 0, _loaf_z(x, 0.0, rx, ry, H) + 0.2)), (0.36, 0.3, 0.2), stone, rng, yaw + rng.uniform(-0.4, 0.4))
    return c - s * (ry + 0.75)


def salt_lick(p, center, stone, bone, rng: random.Random):
    """舔盐石：一块被舔出凹窝的灰白盐块，搁在半埋的平石上。"""
    c = Vector((center[0], center[1], 0.0))
    fk.slab(p, c + Vector((0, 0, 0.06)), (0.9, 0.75, 0.24), stone, rng, rng.uniform(0, 3))
    fk.cobble(p, c + Vector((0.05, 0.0, 0.33)), (0.5, 0.4, 0.34), bone, rng, 0.4, 0.0, 0.1, count=14, box=0.8)
    fk.cobble(p, c + Vector((-0.25, 0.18, 0.24)), (0.26, 0.22, 0.2), bone, rng, 1.2)
