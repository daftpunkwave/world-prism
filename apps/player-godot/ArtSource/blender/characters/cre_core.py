"""生物原型（驮兽、幼体、无人机）共用的网格片、权重、姿态求解与动作写出工具。

核心职责：在 chr_mesh.Builder 之上提供按点阵连面（逐面色调回调）、截面放样、毛绺帘（带缺口发梢与回折厚度）
          等基元；提供以“静止矩阵 + 世界/父系增量”描述姿态的 Poser（前向、瞄准、两骨 IK），把每帧姿态
          换算为骨骼局部 TRS 并写成循环动作，压入同名 NLA 轨道供 glTF 导出。
交互契约：顶点区域（region）一律为 {骨名: 权重} 字典或返回字典的 callable，`weights_of(builder)` 归一化成
          每顶点最多 4 个影响；`bake(arm, name, frames, pose_fn)` 中 pose_fn(poser, t) 以 t∈[0,1) 摆姿，
          末帧取 t=0 保证首尾严格一致；Blender 前向为 −Y（glTF +Z），左侧为 +X。
约束与禁忌：只依赖 Blender 内置模块与 chr_mesh/chr_rig 的稳定接口；不使用随机时间种子；位置/缩放通道只在
          骨骼确有变化时写出；不修改 chr_* 文件。
"""

from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

from chr_mesh import clamp, lerp, mix, shade, smoothstep  # noqa: F401  (re-exported for creature modules)；局部参数化采样，不引入全局状态
from chr_rig import chain_weights, normalize

FPS = 30
TAU = 2 * math.pi
UP = Vector((0, 0, 1))
SIDE = Vector((1, 0, 0))


# ---------------------------------------------------------------------------
# 标量与周期函数
# ---------------------------------------------------------------------------

def qx(a: float) -> Quaternion:
    return Quaternion((1, 0, 0), a)


def qy(a: float) -> Quaternion:
    return Quaternion((0, 1, 0), a)


def qz(a: float) -> Quaternion:
    return Quaternion((0, 0, 1), a)


def qaxis(axis, a: float) -> Quaternion:
    return Quaternion(Vector(axis).normalized(), a)


def pulse(t: float, center: float, width: float) -> float:
    """周期高斯脉冲：t 与 center 在单位圆上的距离，保证 t=0 与 t=1 取值一致。"""
    d = (t - center + 0.5) % 1.0 - 0.5
    return math.exp(-0.5 * (d / width) ** 2)


def window(t: float, start: float, end: float, ramp: float) -> float:
    """周期平台窗：[start, end] 内为 1，两端以 ramp 宽度平滑过渡（允许跨越 0/1）。"""
    span = (end - start) % 1.0
    x = (t - start) % 1.0
    if x > span + ramp and x < 1.0 - ramp:
        return 0.0
    if x <= span:
        return smoothstep(0.0, ramp, x) * smoothstep(span, span - ramp, x) if span > 2 * ramp else 1.0
    if x < span + ramp:
        return smoothstep(span + ramp, span, x)
    return smoothstep(1.0 - ramp, 1.0, x)


def ease(x: float) -> float:
    x = clamp(x)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------------------
# 网格基元
# ---------------------------------------------------------------------------

def faces(b, idx: list, slot: str, tint, wrap: bool = False, flip: bool = False, closed_rows: bool = False) -> None:
    """把预先创建的顶点索引点阵连成四边面；tint 为常量或 f(i, j, 中心点)。"""
    nr, nc = len(idx), len(idx[0])
    cols = nc if wrap else nc - 1
    rows = nr if closed_rows else nr - 1
    for i in range(rows):
        i1 = (i + 1) % nr
        for j in range(cols):
            j1 = (j + 1) % nc
            q = [idx[i][j], idx[i][j1], idx[i1][j1], idx[i1][j]]
            c = sum((b.co[k] for k in q), Vector()) / 4
            t = tint(i, j, c) if callable(tint) else tint
            b.f(q[::-1] if flip else q, slot, t)


def verts(b, rows: list, region) -> list:
    """按点阵创建顶点；region 为字典或 f(点, i, j)->字典。"""
    out = []
    for i, row in enumerate(rows):
        line = []
        for j, p in enumerate(row):
            r = region(Vector(p), i, j) if callable(region) else region
            line.append(b.v(p, r))
        out.append(line)
    return out


def cap(b, ring: list, center, slot: str, tint, region, start: bool) -> None:
    """用扇形三角封闭一圈顶点；start=True 时封在放样起端（法线朝后）。"""
    pts = [b.co[k] for k in ring]
    c = Vector(center) if center is not None else sum(pts, Vector()) / len(pts)
    r = region(c, -1, -1) if callable(region) else region
    ci = b.v(c, r)
    t = tint(-1, -1, c) if callable(tint) else tint
    n = len(ring)
    for j in range(n):
        j1 = (j + 1) % n
        tri = [ci, ring[j1], ring[j]] if start else [ci, ring[j], ring[j1]]
        b.f(tri, slot, t)


def frames_along(path: list, side_hint=SIDE) -> list:
    """沿路径取 (切线 t, 侧向 s, 上向 u)，满足 s × u = t，环向角递增即法线朝外。"""
    n = len(path)
    out = []
    for i in range(n):
        t = (path[min(n - 1, i + 1)] - path[max(0, i - 1)]).normalized()
        s = Vector(side_hint) - t * Vector(side_hint).dot(t)
        s = s.normalized() if s.length > 1e-6 else t.orthogonal().normalized()
        out.append((t, s, t.cross(s)))
    return out


def section(center, s, u, w: float, ht: float, hb: float, segs: int, power: float = 1.0, extra=None,
            phase: float = 0.0) -> list:
    """截面环：左右半宽 w、上半高 ht、下半高 hb；power<1 更方，extra(a) 为沿径向的附加量。"""
    pts = []
    for k in range(segs):
        a = phase + TAU * k / segs
        ca, sa = math.cos(a), math.sin(a)
        cx = math.copysign(abs(ca) ** power, ca)
        sy = math.copysign(abs(sa) ** power, sa)
        p = center + s * (cx * w) + u * (sy * (ht if sa >= 0 else hb))
        if extra is not None:
            p = p + (s * ca + u * sa).normalized() * extra(a)
        pts.append(p)
    return pts


def taper_tube(b, path: list, radius, segs: int, slot: str, tint, region, cap0=True, cap1=True,
               ellipse=(1.0, 1.0), side_hint=SIDE, wobble=None) -> list:
    """沿折线的变径圆管；radius(u) 与 tint(i, j, c) 可为回调，wobble(u, a) 为附加径向起伏。"""
    pts = [Vector(p) for p in path]
    fr = frames_along(pts, side_hint)
    n = len(pts)
    rows = []
    for i, (p, (t, s, u)) in enumerate(zip(pts, fr)):
        uu = i / (n - 1)
        r = radius(uu) if callable(radius) else radius
        ex = (lambda a, uu=uu: wobble(uu, a)) if wobble else None
        rows.append(section(p, s, u, r * ellipse[0], r * ellipse[1], r * ellipse[1], segs, extra=ex))
    idx = verts(b, rows, region)
    faces(b, idx, slot, tint, wrap=True)
    if cap0:
        t0 = tint(0, 0, pts[0]) if callable(tint) else tint
        cap(b, idx[0], pts[0], slot, t0, region, True)
    if cap1:
        end = pts[-1] + fr[-1][0] * (0.3 * (radius(1.0) if callable(radius) else radius))
        t1 = tint(n - 2, 0, end) if callable(tint) else tint
        cap(b, idx[-1], end, slot, t1, region, False)
    return idx


def orient_flip(b, idx: list, outward: Vector) -> bool:
    """判断点阵首个四边面的绕序法线是否背离给定外向；返回是否需要翻转。"""
    a, c, d = b.co[idx[0][0]], b.co[idx[0][1]], b.co[idx[1][0]]
    n = (c - a).cross(d - a)
    return n.dot(outward) < 0


def lock_curtain(b, ncol: int, place, rows: int, slot: str, tint, region, rng, ripple: float = 0.022,
                 flare: float = 0.0, notch: float = 0.12, fold: float = 0.035, jitter: float = 0.06,
                 wrap: bool = False, up=UP, ridge: float = 0.2) -> list:
    """毛绺帘：place(j, v)->(点, 外向) 给出第 j 列在垂落比例 v 处的贴体位置（v=1 为名义发梢）。

    偶数列为绺间缺口（发梢上缩 notch），奇数列为绺心（外鼓 ripple、长度随机 ±jitter）；最后追加一行向内上
    回折形成发梢厚度。tint(绺号, v) 给出颜色，region(点, v) 给出权重。返回点阵索引。"""
    nl = ncol // 2 + 2
    lock_len = [rng.uniform(-jitter, jitter) for _ in range(nl)]
    lock_rip = [rng.uniform(0.55, 1.45) for _ in range(nl)]
    notch_k = [rng.uniform(0.5, 1.5) for _ in range(nl)]
    rows_pts, vs, outs = [], [], []
    for i in range(rows + 1):
        v = i / rows
        line, oline = [], []
        for j in range(ncol):
            centre = j % 2 == 1
            lk = j // 2
            ve = v * (1.0 + lock_len[lk]) if centre else v * (1.0 - notch * notch_k[lk] * v ** 3)
            p, out = place(j, ve)
            out = Vector(out).normalized()
            rip = ripple * lock_rip[lk] if centre else -0.3 * ripple
            off = flare * v ** 1.5 + rip * v ** 0.6
            line.append(Vector(p) + out * off)
            oline.append(out)
        rows_pts.append(line)
        outs.append(oline)
        vs.append(v)
    rows_pts.append([p - outs[-1][j] * fold + Vector(up) * (fold * 1.3) for j, p in enumerate(rows_pts[-1])])
    vs.append(1.0)
    idx = [[b.v(p, region(p, vs[i]) if callable(region) else region) for p in line]
           for i, line in enumerate(rows_pts)]
    flip = orient_flip(b, idx, outs[1][0])

    def face_tint(i, j, c):
        col = tint(j // 2, min(1.0, (i + 0.5) / rows)) if callable(tint) else tint
        return shade(col, 1.0 if j % 2 == 0 else 1.0 - ridge)

    faces(b, idx, slot, face_tint, wrap=wrap, flip=flip)
    return idx


# ---------------------------------------------------------------------------
# 权重
# ---------------------------------------------------------------------------

def bone(name: str) -> dict:
    return {name: 1.0}


def chain(pts: list, bones: list, blends: list):
    """沿骨链投影的权重回调（复用 chr_rig.chain_weights）。"""
    pts = [Vector(p) for p in pts]
    return lambda p, *_: chain_weights(Vector(p), pts, bones, blends)


def blend(a: dict, b: dict, t: float) -> dict:
    out = {k: v * (1 - t) for k, v in a.items()}
    for k, v in b.items():
        out[k] = out.get(k, 0.0) + v * t
    return out


def weights_of(builder) -> list:
    return [normalize(r) for r in builder.region]


# ---------------------------------------------------------------------------
# 姿态求解
# ---------------------------------------------------------------------------

class Poser:
    """每帧从空字典开始累积骨骼的“姿态后骨架空间矩阵”，最后统一换算为局部 TRS。"""

    def __init__(self, arm_obj):
        bones = arm_obj.data.bones
        self.obj = arm_obj
        self.names = [b.name for b in bones]
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.rest_inv = {n: m.inverted() for n, m in self.rest.items()}
        self.rest_q = {n: m.to_quaternion() for n, m in self.rest.items()}
        self.length = {b.name: b.length for b in bones}
        self.head0 = {b.name: b.head_local.copy() for b in bones}
        self.tail0 = {b.name: b.tail_local.copy() for b in bones}
        self.rel = {n: (self.rest_inv[self.parent[n]] @ self.rest[n]) if self.parent[n] else self.rest[n].copy()
                    for n in self.names}
        self.P: dict = {}

    def reset(self) -> None:
        self.P = {}

    def _pp(self, n: str) -> Matrix:
        p = self.parent[n]
        if p is None:
            return Matrix.Identity(4)
        if p not in self.P:
            self.fk(p)
        return self.P[p]

    def carried(self, n: str) -> Matrix:
        return self._pp(n) @ self.rel[n]

    def fk(self, n: str, delta: Quaternion | None = None, loc=None, scale=None) -> Matrix:
        """相对父骨姿态施加增量：delta 为骨架轴向旋转（绕骨头部），loc 为骨架轴向位移。"""
        r = self.rest_q[n]
        L = (r.inverted() @ delta @ r).to_matrix().to_4x4() if delta is not None else Matrix.Identity(4)
        if scale is not None:
            L = L @ Matrix.Diagonal((*scale, 1.0))
        if loc is not None:
            L = Matrix.Translation(r.inverted() @ Vector(loc)) @ L
        self.P[n] = self.carried(n) @ L
        return self.P[n]

    def world(self, n: str, delta: Quaternion, head=None, stretch: float | None = None) -> Matrix:
        """绝对朝向：世界旋转 = delta @ 静止旋转；head 缺省时跟随父骨携带的头部位置。"""
        h = Vector(head) if head is not None else self.carried(n).translation.copy()
        M = (delta @ self.rest_q[n]).to_matrix().to_4x4()
        if stretch is not None:
            M = M @ Matrix.Diagonal((1.0, stretch, 1.0, 1.0))
        M.translation = h
        self.P[n] = M
        return M

    def aim(self, n: str, target, head=None, stretch: bool = False) -> Matrix:
        """以最小旋转让骨骼从父系携带朝向转向目标点（保持父系扭转）。"""
        C = self.carried(n)
        h = Vector(head) if head is not None else C.translation.copy()
        cq = C.to_quaternion()
        d = Vector(target) - h
        q = (cq @ Vector((0, 1, 0))).rotation_difference(d.normalized()) @ cq
        M = q.to_matrix().to_4x4()
        if stretch:
            M = M @ Matrix.Diagonal((1.0, d.length / self.length[n], 1.0, 1.0))
        M.translation = h
        self.P[n] = M
        return M

    def delta(self, n: str) -> Quaternion:
        if n not in self.P:
            self.fk(n)
        return self.P[n].to_quaternion() @ self.rest_q[n].inverted()

    def point(self, n: str, rest_point) -> Vector:
        """随骨骼刚性运动的静止点在当前姿态下的位置。"""
        if n not in self.P:
            self.fk(n)
        return self.P[n] @ (self.rest_inv[n] @ Vector(rest_point))

    def head(self, n: str) -> Vector:
        return self.point(n, self.head0[n])

    def tail(self, n: str) -> Vector:
        return self.point(n, self.tail0[n])

    def locals(self) -> dict:
        for n in self.names:
            if n not in self.P:
                self.fk(n)
        out = {}
        for n in self.names:
            L = self.rel[n].inverted() @ self._pp(n).inverted() @ self.P[n]
            out[n] = L.decompose()
        return out


def two_bone(H: Vector, K: Vector, a: float, b: float, bend: Vector) -> Vector:
    """两骨 IK：返回中间关节位置；bend 为中间关节偏离 H→K 连线的期望方向。"""
    d_vec = K - H
    d = min(max(d_vec.length, abs(a - b) + 1e-4), (a + b) * 0.9999)
    u = d_vec.normalized()
    n = bend - u * bend.dot(u)
    n = n.normalized() if n.length > 1e-6 else u.orthogonal().normalized()
    along = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(0.0, a * a - along * along))
    return H + u * along + n * h


# ---------------------------------------------------------------------------
# 动作写出
# ---------------------------------------------------------------------------

def _curves(action, obj, bone_name: str, prop: str, values: list) -> None:
    path = f'pose.bones["{bone_name}"].{prop}'
    n = len(values)
    for i in range(len(values[0])):
        fc = action.fcurve_ensure_for_datablock(obj, path, index=i, group_name=bone_name)
        fc.keyframe_points.add(n)
        co = []
        for f, v in enumerate(values):
            co.extend((f, v[i]))
        fc.keyframe_points.foreach_set("co", co)
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()


def write_action(arm_obj, name: str, frames: list) -> bpy.types.Action:
    ad = arm_obj.animation_data or arm_obj.animation_data_create()
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    ad.action = action
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for bname in [b.name for b in arm_obj.data.bones]:
        qs, prev = [], None
        for fr in frames:
            q = fr[bname][1].copy()
            if prev is not None and q.dot(prev) < 0:
                q.negate()
            qs.append(q)
            prev = q
        _curves(action, arm_obj, bname, "rotation_quaternion", [tuple(q) for q in qs])
        locs = [tuple(fr[bname][0]) for fr in frames]
        if max(abs(c) for v in locs for c in v) > 1e-4:
            _curves(action, arm_obj, bname, "location", locs)
        scales = [tuple(fr[bname][2]) for fr in frames]
        if max(abs(c - 1.0) for v in scales for c in v) > 1e-4:
            _curves(action, arm_obj, bname, "scale", scales)
    track = ad.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, action)
    strip.name = name
    ad.action = None
    return action


def bake(arm_obj, poser: Poser, name: str, frames: int, pose_fn) -> float:
    """逐帧调用 pose_fn(poser, t) 并写出动作；返回时长（秒）。"""
    out = []
    for f in range(frames + 1):
        poser.reset()
        pose_fn(poser, (f % frames) / frames)
        out.append(poser.locals())
    write_action(arm_obj, name, out)
    return frames / FPS


def solo(arm_obj, name: str | None) -> None:
    """只启用指定 NLA 轨道；None 时全部静音并把姿态归零。"""
    for tr in arm_obj.animation_data.nla_tracks:
        tr.mute = tr.name != name
    if name is None:
        for pb in arm_obj.pose.bones:
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)
            pb.scale = (1, 1, 1)
