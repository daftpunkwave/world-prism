"""角色身体比例、躯干截面、头部曲面与手部几何。

核心职责：由身高、头身比与体型参数求出全部关节点（骨架与服装共用），提供躯干截面函数、参数化头部
          曲面（鼻梁、眉弓、眼窝、颧骨、下颌）、眼球/耳朵/眉毛、头面贴片（头发、胡须、帽冠）与手部。
交互契约：`Body(spec)` 产出 `joints` 字典（世界坐标，Z 上、-Y 前、左侧 +X）；`head_point(θ, φ)` 返回头部
          局部坐标点，θ=-π/2 为正前方、逆时针递增；所有几何经 chr_mesh.Builder 累积，区域元组交由绑定模块求权重。
约束与禁忌：半写实比例（人类约 7.5 头身），禁止大头 Q 版；面部只做简洁体块，不做可读文字或霓虹色。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from mathutils import Matrix, Vector

from chr_mesh import (Builder, KeyTable, clamp, ellipsoid, gauss, grid, lerp, smoothstep, tube)


@dataclass
class BodySpec:
    height: float = 1.75
    heads: float = 7.5
    sex: str = "m"
    girth: float = 1.0
    depth: float = 1.0
    belly: float = 0.0
    shoulder: float = 1.0
    hip: float = 1.0
    limb: float = 1.0
    neck_len: float = 1.0
    heel_raise: float = 0.0
    hock_back: float = 0.0
    knee_fwd: float = 0.0
    joint_thick: float = 1.0
    finger_len: float = 1.0
    finger_joints: int = 3
    skull_back: float = 0.0
    nose: float = 1.0
    bulk: float = 0.03
    arm_pose: dict = field(default_factory=dict)


def sgnpow(x: float, p: float) -> float:
    return math.copysign(abs(x) ** p, x)


class Body:
    """关节点与躯干截面；所有服装与骨架都从这里取尺寸，保证同一角色几何与骨骼一致。"""

    def __init__(self, spec: BodySpec):
        self.spec = s = spec
        H = s.height
        self.h = h = H / s.heads
        self.hs = h / 0.2333
        self.ws = (H / 1.75) * s.girth
        self.z_crown = H
        self.z_chin = H - h
        self.z_neck = self.z_chin - 0.38 * h * s.neck_len
        torso = 2.58 * h * (1.0 if s.heads <= 7.6 else 0.985) * (1.0 - 0.06 * (s.neck_len - 1.0))
        self.z_crotch = self.z_neck - torso
        self.z_hipj = self.z_crotch + 0.3 * h
        self.z_waist = self.z_crotch + 0.38 * torso
        self.z_chest = self.z_crotch + 0.73 * torso
        self.z_armpit = self.z_crotch + 0.85 * torso
        self.z_sh = self.z_neck - 0.03 * (H / 1.75)
        self.head_center = Vector((0.0, -0.004, self.z_chin + 0.125 * self.hs))
        self._torso = self._torso_keys()
        self.joints = self._joints()

    # -- 躯干 -------------------------------------------------------------
    def _torso_keys(self) -> KeyTable:
        s, ws = self.spec, self.ws
        fem = s.sex == "f"
        shw = s.shoulder * (0.9 if fem else 1.0)
        hipw = s.hip * (1.07 if fem else 1.0)
        waistw = 0.9 if fem else 1.0
        d = s.depth * (self.spec.height / 1.75) * (0.5 + 0.5 * s.girth)
        zc, zn = self.z_crotch, self.z_neck
        # 肩宽只部分随体围放大，否则壮硕体型会变成垫肩方块
        wsh = (self.spec.height / 1.75) * lerp(1.0, s.girth, 0.4) * shw
        keys = [
            (zc, 0.150 * ws * hipw, 0.085 * d, 0.108 * d * hipw, 0.012),
            (self.z_hipj, 0.172 * ws * hipw, 0.096 * d, 0.124 * d * hipw, 0.012),
            (zc + 0.16 * self.hs, 0.168 * ws * lerp(1, hipw, 0.6), 0.098 * d, 0.112 * d, 0.01),
            (self.z_waist, 0.150 * ws * waistw, 0.100 * d, 0.090 * d, 0.012),
            (self.z_chest, 0.172 * ws * lerp(1, shw, 0.5), 0.115 * d, 0.100 * d, 0.0),
            (self.z_armpit, 0.183 * ws * lerp(1, shw, 0.7), 0.108 * d, 0.104 * d, 0.004),
            (zn - 0.035, 0.19 * wsh, 0.092 * d, 0.095 * d, 0.012),
            (zn - 0.015, 0.175 * wsh, 0.082 * d, 0.086 * d, 0.014),
            (zn + 0.0, 0.148 * wsh, 0.073 * d, 0.078 * d, 0.016),
            (zn + 0.015, 0.118 * lerp(wsh, self.hs, 0.5), 0.066 * d, 0.072 * d, 0.017),
            (zn + 0.028, 0.09 * self.hs, 0.06 * self.hs, 0.066 * self.hs, 0.018),
            (zn + 0.038, 0.07 * self.hs, 0.055 * self.hs, 0.06 * self.hs, 0.02),
        ]
        return KeyTable(keys)

    def torso(self, z: float) -> tuple:
        w, f, b, cy = self._torso(z)
        s = self.spec
        if s.belly:
            f += s.belly * gauss(z - self.z_waist + 0.02, 0.1)
        if s.sex == "f":
            f += 0.022 * self.ws * gauss(z - self.z_chest - 0.01, 0.045)
        return w, f, b, cy

    def garment(self, z: float, off: float, drape: float = 0.5) -> tuple:
        """服装截面：在身体截面基础上外扩并按 drape 拉直胸-臀之间的腰线；领口处外扩收窄贴颈。"""
        w, f, b, cy = self.torso(z)
        off *= 1.0 - 0.55 * smoothstep(self.z_neck - 0.03, self.z_neck + 0.038, z)
        if self.z_hipj < z < self.z_chest:
            t = (z - self.z_hipj) / (self.z_chest - self.z_hipj)
            w0, f0, b0, _ = self.torso(self.z_hipj)
            w1, f1, b1, _ = self.torso(self.z_chest)
            w = lerp(w, max(w, lerp(w0, w1, t)), drape)
            f = lerp(f, max(f, lerp(f0, f1, t)), drape)
            b = lerp(b, max(b, lerp(b0, b1, t) * 0.97), drape)
        return w + off, f + off, b + off, cy

    @staticmethod
    def section_point(sec: tuple, theta: float, p: float = 0.82, under: float = 0.0) -> tuple:
        w, f, b, cy = sec
        c, s = math.cos(theta), math.sin(theta)
        x = w * sgnpow(c, p)
        y = cy + (f if s < 0 else b) * sgnpow(s, p)
        if under:
            x *= 1 - under
            y = cy + (y - cy) * (1 - under)
        return x, y

    # -- 关节 -------------------------------------------------------------
    def _joints(self) -> dict:
        s, H, h = self.spec, self.spec.height, self.h
        k = H / 1.75
        j = {}
        j["pelvis"] = Vector((0, 0.01, self.z_hipj))
        j["spine"] = Vector((0, 0.015, self.z_hipj + 0.12 * k))
        j["chest"] = Vector((0, 0.01, self.z_waist + 0.07 * k))
        j["neck"] = Vector((0, 0.022, self.z_neck))
        j["head"] = Vector((0, 0.01, self.z_chin + 0.02 * self.hs))
        j["crown"] = Vector((0, 0.0, self.z_crown))
        hip_x = 0.088 * self.ws * s.hip * (1.04 if s.sex == "f" else 1.0)
        ankle_z = 0.078 * k + s.heel_raise
        for side, sg in (("L", 1), ("R", -1)):
            j[f"hip.{side}"] = Vector((sg * hip_x, 0.012, self.z_hipj))
            knee_z = ankle_z + 0.505 * (self.z_hipj - ankle_z)
            # 趾行（巡裔）：hock_back 把踝（跗关节）后移、knee_fwd 把膝前移，形成可读的 Z 形腿
            j[f"knee.{side}"] = Vector((sg * hip_x * 0.9, -0.012 - s.knee_fwd, knee_z))
            j[f"ankle.{side}"] = Vector((sg * hip_x * 0.92, 0.012 + s.hock_back, ankle_z))
            ball_y = 0.012 - 0.128 * k
            j[f"ball.{side}"] = Vector((sg * hip_x * 0.95, ball_y, 0.024))
            j[f"toe.{side}"] = Vector((sg * hip_x * 0.96, ball_y - 0.07 * k, 0.022))
            sh = Vector((sg * 0.1 * H * s.shoulder * (0.9 if s.sex == "f" else 1.0) * (0.85 + 0.15 * s.girth),
                         0.018, self.z_sh))
            j[f"clav.{side}"] = Vector((sg * 0.02 * k, -0.02, self.z_neck - 0.015))
            j[f"shoulder.{side}"] = sh
            self._arm(j, side, sg, sh, k)
        return j

    def _arm(self, j: dict, side: str, sg: int, sh: Vector, k: float) -> None:
        s, H = self.spec, self.spec.height
        pose = dict(abduct=11.0, forward=0.0, elbow=14.0, yaw=0.0, wrist=6.0, palm=None)
        pose.update(s.arm_pose.get(side, {}))
        la, lf, lh = 0.186 * H, 0.146 * H, 0.105 * H
        u = Vector((0, 0, -1))
        u.rotate(Matrix.Rotation(math.radians(-sg * pose["abduct"]), 3, "Y"))
        u.rotate(Matrix.Rotation(math.radians(-pose["forward"]), 3, "X"))
        elbow = sh + u * la
        if pose.get("auto_clear", True) and pose["abduct"] < 20:
            w_out = self.garment(elbow.z, s.bulk, 0.6)[0] + 0.052 * s.limb * k
            if abs(elbow.x) < w_out:
                elbow.x = sg * w_out
                u = (elbow - sh).normalized()
                elbow = sh + u * la
        axis = u.cross(Vector((0, -1, 0)))
        axis = axis.normalized() if axis.length > 1e-6 else Vector((-1, 0, 0))
        f = u.copy()
        f.rotate(Matrix.Rotation(math.radians(pose["elbow"]), 3, axis))
        f.rotate(Matrix.Rotation(math.radians(-sg * pose["yaw"]), 3, "Z"))
        if pose.get("lift"):
            f = (f + Vector((0, 0, pose["lift"]))).normalized()
        wrist = elbow + f * lf
        hd = f.copy()
        hd.rotate(Matrix.Rotation(math.radians(pose["wrist"]), 3, axis))
        palm_hint = Vector(pose["palm"]) if pose["palm"] else Vector((-sg, 0, 0))
        palm = (palm_hint - hd * palm_hint.dot(hd)).normalized()
        j[f"elbow.{side}"] = elbow
        j[f"wrist.{side}"] = wrist
        j[f"hand_end.{side}"] = wrist + hd * lh
        j[f"palm.{side}"] = palm
        j[f"hand_dir.{side}"] = hd


# ---------------------------------------------------------------------------
# 头部
# ---------------------------------------------------------------------------

_LOWER = KeyTable([
    (-0.125, 1.32, 2.0, 0.5, -0.032),
    (-0.121, 1.32, 1.98, 0.58, -0.018),
    (-0.114, 1.24, 1.8, 0.64, -0.008),
    (-0.104, 1.16, 1.55, 0.7, -0.003),
    (-0.09, 1.09, 1.38, 0.8, 0.0),
    (-0.07, 1.04, 1.21, 0.9, 0.0),
    (-0.05, 1.01, 1.07, 0.97, 0.0),
    (-0.03, 1.0, 1.0, 1.0, 0.0),
    (0.11, 1.0, 1.0, 1.0, 0.0),
])

class Head:
    """参数化头部曲面；所有尺寸按 hs 缩放，局部原点为颅腔中心。"""

    def __init__(self, body: Body, skull_back: float = 0.0, nose: float = 1.0, jaw: float = 1.0,
                 fem: bool = False):
        self.c = body.head_center
        self.hs = body.hs
        self.skull_back = skull_back
        self.nose = nose
        self.jaw = jaw * (0.93 if fem else 1.0)
        self.fem = fem
        self._table = None

    def local(self, theta: float, phi: float) -> Vector:
        cp, sp = math.cos(phi), math.sin(phi)
        ct, st = math.cos(theta), math.sin(theta)
        if st < 0:
            ct, st = sgnpow(ct, 0.86), sgnpow(st, 0.86)
        rx = 0.0738 * (0.97 if self.fem else 1.0)
        ry = 0.088 if st < 0 else 0.097 * (1 + self.skull_back)
        rz = (0.105 * (1 + 0.35 * self.skull_back)) if sp > 0 else 0.125
        z = sp * rz
        # 下半脸不能按椭球收窄：用倍率表把下颌、嘴部与下巴撑回正常面部轮廓，并把底极点移到下巴下方
        mw, mf, mb, cy = _LOWER(z)
        if self.fem:
            mw = 1 + (mw - 1) * 0.8
            mf = 1 + (mf - 1) * 0.95
        jaw_w = 1 + (mw - 1) * self.jaw
        x = cp * ct * rx * jaw_w * (1 - 0.04 * smoothstep(0.02, 0.1, z))
        if st > 0:
            y = cy + cp * st * ry * mb
            if self.skull_back:
                y += self.skull_back * 0.09 * smoothstep(-0.02, 0.05, z) * smoothstep(0.0, 0.06, y)
        else:
            y = cy + cp * st * ry * mf
            front = smoothstep(-0.25, -0.75, cp * st)
            y -= self._features(x, z) * front
        return Vector((x, y, z)) * self.hs

    def _features(self, x: float, z: float) -> float:
        ax = abs(x)
        n = self.nose
        # 鼻梁自眉间向鼻尖逐渐抬高，鼻尖圆润，鼻翼两侧略鼓，鼻底向上唇平滑收回
        nz = clamp((0.006 - z) / 0.056)
        ridge = (0.004 + 0.0165 * nz ** 1.35) * smoothstep(0.024, 0.004, z)
        under = smoothstep(-0.05, -0.066, z)
        amp = ridge * (1 - under) + 0.006 * under * gauss(z + 0.066, 0.004)
        sig = 0.0058 + 0.0055 * nz
        d = amp * n * gauss(x, sig)
        d += 0.0045 * n * gauss(ax - 0.013, 0.0055) * gauss(z + 0.056, 0.0065)
        d += 0.0055 * gauss(z - 0.014, 0.0075) * gauss(ax - 0.026, 0.024)
        d -= 0.0068 * gauss(ax - 0.031, 0.015) * gauss(z + 0.005, 0.0095)
        d += 0.0035 * gauss(ax - 0.048, 0.015) * gauss(z + 0.032, 0.014)
        d += 0.0026 * gauss(x, 0.016) * gauss(z + 0.082, 0.006)
        d += 0.0022 * gauss(x, 0.015) * gauss(z + 0.093, 0.005)
        d += 0.0035 * gauss(x, 0.017) * gauss(z + 0.11, 0.01) * self.jaw
        return d

    def point(self, theta: float, phi: float, off: float = 0.0) -> Vector:
        p = self.local(theta, phi)
        if off:
            e = 1e-3
            dt = self.local(theta + e, phi) - self.local(theta - e, phi)
            dp = self.local(theta, phi + e) - self.local(theta, phi - e)
            n = dt.cross(dp)
            if n.length < 1e-9:
                n = p.normalized()
            p = p + n.normalized() * off
        return self.c + p

    def lookup(self, x: float, z: float, side: str = "front", y_hint: float = 0.0) -> Vector:
        """在头部曲面上找局部坐标 (x,z) 对应的正面或侧面点（用于放眼睛、耳朵、眉毛）。"""
        if self._table is None:
            pts = []
            for i in range(90):
                phi = -1.45 + 2.9 * i / 89
                for j in range(120):
                    th = -math.pi + 2 * math.pi * j / 120
                    pts.append(self.local(th, phi))
            self._table = pts
        best, bd = None, 1e9
        for p in self._table:
            if side == "front":
                if p.y > 0:
                    continue
                d = (p.x - x * self.hs) ** 2 + (p.z - z * self.hs) ** 2
            else:
                if p.x * x <= 0:
                    continue
                d = (p.y - y_hint * self.hs) ** 2 + (p.z - z * self.hs) ** 2
            if d < bd:
                best, bd = p, d
        return self.c + best

    def mesh(self, b: Builder, tint, region=("head",), slot: str = "skin", cols: int = 34, rows: int = 26) -> None:
        grid_rows = []
        for i in range(1, rows):
            t = i / rows
            phi = -math.pi / 2 + math.pi * (t - 0.12 * math.sin(2 * math.pi * t) / (2 * math.pi) * 2.2)
            line = []
            for j in range(cols):
                a = 2 * math.pi * j / cols
                th = -math.pi / 2 + a - 0.55 * math.sin(a)
                line.append(self.point(th, phi))
            grid_rows.append(line)
        grid(b, grid_rows, slot, tint, region, wrap=True,
             cap0=self.point(0, -math.pi / 2), cap1=self.point(0, math.pi / 2))

    def patch(self, b: Builder, slot: str, tint, region, phi_lo, phi_hi, thick, th0: float = -math.pi / 2,
              th1: float | None = None, cols: int = 30, rows: int = 10, cap_top: bool = True, solid: float = 0.0,
              warp=None) -> None:
        """头面贴片：phi_lo/phi_hi/thick 为 θ 的函数；thick(θ, s) 中 s∈[0,1] 为自下而上的行参数。"""
        wrap = th1 is None
        span = 2 * math.pi if wrap else th1 - th0
        ncols = cols if wrap else cols + 1
        out = []
        for i in range(rows + 1):
            s = i / rows
            line = []
            for j in range(ncols):
                a = span * j / cols
                th = th0 + (a - 0.45 * math.sin(a) if wrap else a)
                lo, hi = phi_lo(th), phi_hi(th)
                phi = lerp(lo, hi, s ** 0.9)
                p = self.point(th, phi, thick(th, s))
                line.append(warp(p) if warp else p)
            out.append(line)
        top = self.point(0, math.pi / 2, thick(0.0, 1.0)) if (wrap and cap_top) else False
        if top is not False and warp:
            top = warp(top)
        grid(b, out, slot, tint, region, wrap=wrap, cap1=top, solid=solid)

    def eyes(self, b: Builder, sclera, iris, pupil, slot: str = "skin", z: float = -0.006, x: float = 0.031,
             radius: float = 0.0118, all_iris: bool = False, iris_frac: float = 0.8, lid=None,
             depth: float = 0.3) -> list:
        out = []
        r = radius * self.hs
        for sg in (1, -1):
            surf = self.lookup(sg * x, z)
            c = surf + Vector((0, r * depth, 0))
            gaze = Vector((sg * 0.1, -1, 0.0)).normalized()
            basis = gaze.to_track_quat("Z", "Y").to_matrix()

            def tint(u, v, ctr, c=c, gaze=gaze):
                dv = (ctr - c).normalized()
                d = dv.dot(gaze)
                if lid is not None and dv.z > 0.55 and d > 0.0:
                    return lid
                if d > 0.955:
                    return pupil
                if d > iris_frac or all_iris:
                    return iris
                return sclera
            ellipsoid(b, c, (r * 1.18, r * 0.8, r), slot, tint, ("bone", "head"), rings=7, segments=12, basis=basis)
            out.append(c)
        return out

    def ears(self, b: Builder, tint, size: float = 1.0, z: float = -0.032) -> None:
        for sg in (1, -1):
            p = self.lookup(sg * 0.07, z, side="side", y_hint=0.008)
            n = Vector((sg, 0.25, 0.0)).normalized()
            up = Vector((0, 0.22, 1)).normalized()
            m = Matrix((n, up.cross(n), up)).transposed()
            rx, ry, rz = 0.0075 * self.hs * size, 0.017 * self.hs * size, 0.029 * self.hs * size
            ellipsoid(b, p + n * 0.0045 * self.hs, (rx, ry, rz), "skin", tint, ("bone", "head"), rings=6, segments=10,
                      basis=m, squash=lambda d: 1.0 - 0.55 * max(0.0, d.x) * (1 - abs(d.z)) ** 2)

    def brows(self, b: Builder, tint, slot: str = "hair", gap_side: int = 0, thick: float = 1.0) -> None:
        for sg in (1, -1):
            pts = []
            for k in range(5):
                x = 0.012 + 0.04 * k / 4
                z = 0.011 + 0.006 * math.sin(math.pi * (k / 4) ** 0.8)
                p = self.lookup(sg * x, z)
                pts.append(p + (p - self.c).normalized() * 0.0016 * self.hs + Vector((0, -0.0015, 0)))
            if gap_side == sg:
                pts_a, pts_b = pts[:2], pts[3:]
                for seg in (pts_a, pts_b):
                    tube(b, seg, 0.0028 * self.hs * thick, slot, tint, ("bone", "head"), segments=5,
                         ellipse=(1.0, 0.45), up_hint=(0, 0, 1))
            else:
                tube(b, pts, lambda t: 0.0032 * self.hs * thick * (1.1 - 0.5 * t), slot, tint, ("bone", "head"),
                     segments=5, ellipse=(1.0, 0.45), up_hint=(0, 0, 1))


# ---------------------------------------------------------------------------
# 颈与手
# ---------------------------------------------------------------------------

def neck(b: Builder, body: Body, tint, radius: float = 0.058, top_extra: float = 0.0) -> None:
    hc = body.head_center
    base = Vector((0, 0.024, body.z_neck - 0.05))
    top = Vector((0, 0.016, hc.z - 0.05 * body.hs))
    r = radius * body.hs * (0.93 if body.spec.sex == "f" else 1.0)
    tube(b, [base, base.lerp(top, 0.5), top], lambda t: r * (1.06 - 0.08 * t), "skin", tint, ("neck",),
         segments=12, cap0=True, cap1=True, ellipse=(1.04, 0.94), up_hint=(1, 0, 0))


def hand(b: Builder, body: Body, side: str, slot: str, tint, curl: float = 0.25, scale: float = 1.0,
         glove: float = 0.0, finger_tint=None, short_finger: int = -1, back_tint=None, thumb_curl: float | None = None,
         finger_res: tuple = (6, 7)):
    """手：掌体 + 四指 + 拇指；curl 0 为放松微屈，1 为握持；全部刚性绑定到 hand 骨。
    finger_res 为手指圆管的 (环向段数, 轴向采样数)，群众低面数版本据此减面。"""
    f_seg, f_samples = finger_res
    j = body.joints
    sg = 1 if side == "L" else -1
    w0 = j[f"wrist.{side}"]
    d = j[f"hand_dir.{side}"]
    n = j[f"palm.{side}"]
    t_dir = (n.cross(d) * sg).normalized()
    k = body.spec.height / 1.75 * scale * (0.93 if body.spec.sex == "f" else 1.0)
    fl = body.spec.finger_len
    region = ("bone", f"hand.{side}")
    th = 0.0135 * k + glove
    width = 0.041 * k + glove

    def local(u, s, w):
        return w0 + d * u + t_dir * s + n * w

    rows = []
    for u, wf, tf in ((-0.01, 0.62, 0.95), (0.012, 0.8, 1.0), (0.045, 1.0, 1.05), (0.075, 1.02, 1.0), (0.088, 0.95, 0.85)):
        rows.append([local(u * k, width * wf * math.cos(a), th * tf * math.sin(a) * 1.0)
                     for a in (2 * math.pi * i / 10 for i in range(10))])

    def palm_tint(u, v, c):
        if back_tint is not None and (c - w0).dot(n) < -th * 0.3:
            return back_tint(c) if callable(back_tint) else back_tint
        return tint
    grid(b, rows, slot, palm_tint, region, wrap=True, cap0=True, cap1=True)
    fingers = ((0.027, 0.074), (0.009, 0.081), (-0.009, 0.077), (-0.026, 0.061))
    for idx, (s_off, length) in enumerate(fingers):
        length *= k * fl
        if idx == short_finger:
            length *= 0.55
        joints_n = body.spec.finger_joints
        seg = [0.45, 0.3, 0.25] if joints_n == 3 else [0.34, 0.26, 0.22, 0.18]
        p = local(0.082 * k, s_off * k, 0.0)
        direc = d.copy()
        pts = [p.copy()]
        for si, frac in enumerate(seg):
            ang = math.radians(lerp(10, 62, curl) * (1.15 if si == 0 else 1.0) + 4 * si)
            axis = direc.cross(n).normalized()
            direc = direc.copy()
            direc.rotate(Matrix.Rotation(ang * (0.5 if si == 0 else 1.0), 3, axis))
            p = p + direc * length * frac
            pts.append(p.copy())
        r = (0.0088 if idx in (1, 2) else 0.0082) * k + glove
        if idx == 3:
            r *= 0.88

        def ftint(u, v, c, idx=idx):
            if finger_tint is not None:
                ft = finger_tint(idx, u)
                if ft is not None:
                    return ft
            return tint
        tube(b, pts, lambda t, r=r: r * (1.0 - 0.18 * t), slot, ftint, region, segments=f_seg, samples=f_samples,
             cap0=False, cap1=True, up_hint=tuple(n))
    tc = curl if thumb_curl is None else thumb_curl
    base = local(0.012 * k, 0.028 * k, 0.006 * k)
    tdir = (d * 0.75 + t_dir * 0.45 + n * lerp(0.25, 0.7, tc)).normalized()
    p1 = base + tdir * 0.035 * k * fl
    tdir2 = (tdir + n * lerp(0.15, 0.6, tc)).normalized()
    p2 = p1 + tdir2 * 0.03 * k * fl
    tube(b, [base, p1, p2], lambda t: (0.0115 * k + glove) * (1.0 - 0.25 * t), slot,
         (lambda u, v, c: finger_tint(4, u) or tint) if finger_tint else tint, region, segments=f_seg,
         samples=f_samples - 1, cap0=False, cap1=True, up_hint=tuple(n))
    return local(0.05 * k, 0.0, th * 1.6)
