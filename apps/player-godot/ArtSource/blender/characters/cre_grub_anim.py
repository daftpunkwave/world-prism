"""根庭幼体的 idle / walk（爬行）/ work（保护性蜷缩）三个循环动作。

核心职责：体节骨沿一条随时间变化的中心线摆放（F(y) 给出静止 y 处的中心点、U(y) 给出背向），腿用两骨 IK
          贴地。walk：自尾向头的蠕动波（背部隆起 + 纵向伸缩）叠加 6 对腿的后→前波状迈步（支撑占比 0.75），
          支撑相足尖以恒定速度后移，与 walkSpeed 严格一致；idle：自尾向头的缓慢呼吸胀缩、头部缓转、根须触角
          探地、偶尔挪一下腿；work：受惊抬须 → 向左侧蜷成半环（背甲朝外上翻、软腹朝内、头埋向尾部、腿收拢）
          → 蜷着急促呼吸 → 缓慢舒展 → 触角重新探出。
交互契约：`build_actions(arm)` 写入三条 NLA 轨道并返回 {"durations", "walk_speed", "checks"}；
          走速 = 每周期支撑相足尖后移距离 / 时间，引擎按此移动根节点。
约束与禁忌：所有周期量为整数倍基频，末帧取 t=0；动作慢、重心低；足尖、根须与头不得低于地面（由构建脚本的
          形变检查报告）。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Vector

from cre_core import FPS, TAU, Poser, bake, ease, pulse, qx, qz, smoothstep, two_bone
from cre_grub_rig import BONE_Y, LEG_SEGS, TAIL_TIP, center, leg_name, leg_points, profile

Z = Vector((0, 0, 1))
ORDER = ("seg.4", "seg.3", "seg.2", "seg.1", "head", "seg.5", "seg.6", "seg.7")
WALK_FRAMES, NB, NL = 48, 1, 2        # 1.6 s：躯干蠕动 1 波，腿 2 个迈步周期
SPEED, DUTY = 0.30, 0.75
LONG_FRAMES = 180
CURL = 1.12 * math.pi / 1.32          # 满蜷曲率（中心线略超半环，头埋到尾侧）
PIVOT, ROLL, DROP = 0.03, 0.5, 0.03


def basis(h: Vector, t: Vector, up: Vector) -> Matrix:
    axis = (t - h).normalized()
    side = axis.cross(up).normalized()
    return Matrix((side, axis, side.cross(axis))).transposed()


def curl_amount(t: float) -> float:
    if t < 0.06:
        return 0.0
    if t < 0.27:
        return ease((t - 0.06) / 0.21)
    if t < 0.64:
        return 1.0
    if t < 0.94:
        return 1.0 - ease((t - 0.64) / 0.30)
    return 0.0


class GrubAnimator:
    def __init__(self, arm):
        self.arm = arm
        self.ps = Poser(arm)
        self.rest = {n: basis(center(y0), center(y1), Z) for n, (y0, y1) in BONE_Y.items()}
        self.legs = {}
        for n in LEG_SEGS:
            for side in ("L", "R"):
                _, hip, knee, foot = leg_points(n, side)
                u = (foot - hip).normalized()
                bend = ((knee - hip) - u * (knee - hip).dot(u)).normalized()
                sx = 1.0 if side == "L" else -1.0
                self.legs[(n, side)] = dict(foot=foot, bend=bend, sx=sx,
                                            tuck=hip + Vector((sx * 0.07, 0.07, -0.06)))
        self.segq = {}
        self.reach_err = 0.0

    # ------------------------------------------------------------------
    def place_body(self, F, U, scale=None, extra=None) -> None:
        ps = self.ps
        ps.fk("root")
        for n in ORDER:
            y0, y1 = BONE_Y[n]
            h = F(y0)
            B = basis(h, F(y1), U(0.5 * (y0 + y1)))
            q = (B @ self.rest[n].transposed()).to_quaternion()
            if extra and n in extra:
                q = q @ extra[n]
            self.segq[n] = q
            ps.world(n, q, head=h)
            s = scale(y0, y1) if scale else 1.0
            if abs(s - 1.0) > 1e-6:
                ps.P[n] = ps.P[n] @ Matrix.Scale(s, 4)

    def leg(self, n: int, side: str, target: Vector, stance: bool) -> None:
        ps = self.ps
        up, low = leg_name(n, side, "up"), leg_name(n, side, "low")
        H = ps.carried(up).translation.copy()
        a, b = ps.length[up], ps.length[low]
        d = (target - H).length
        if stance and d > (a + b) * 0.995:
            self.reach_err = max(self.reach_err, d - (a + b) * 0.995)
        E = two_bone(H, target, a, b, self.segq[f"seg.{n}"] @ self.legs[(n, side)]["bend"])
        ps.aim(up, E)
        ps.aim(low, target)

    def feelers(self, pitch: tuple, spread: tuple, tip: tuple) -> None:
        for k, (side, sg) in enumerate((("L", 1.0), ("R", -1.0))):
            self.ps.fk(f"feeler.{side}.1", qz(sg * spread[k]) @ qx(pitch[k]))
            self.ps.fk(f"feeler.{side}.2", qx(tip[k]))

    # ------------------------------------------------------------------
    def pose_walk(self, t: float) -> None:
        lam = 1.45

        def F(y):
            p = TAU * (NB * t + (y - TAIL_TIP) / lam)
            dz = 0.034 * (0.5 + 0.5 * math.sin(p)) ** 3
            du = -0.016 * math.cos(p)
            x = 0.012 * math.sin(TAU * (t + y / 2.8))
            return Vector((x, y + du, profile(y)[0] + dz))

        yaw = 0.07 * math.sin(TAU * 2 * t)
        nod = 0.04 * math.sin(TAU * 2 * t + 1.0)
        self.place_body(F, lambda y: Z, extra={"head": qz(yaw) @ qx(nod)})
        tl = pulse(t, 0.2, 0.06) + pulse(t, 0.7, 0.06)
        tr = pulse(t, 0.45, 0.06) + pulse(t, 0.95, 0.06)
        self.feelers((-0.12 + 0.2 * tl, -0.12 + 0.2 * tr), (0.1 - 0.08 * tl, 0.1 - 0.08 * tr),
                     (-0.05 + 0.18 * tl, -0.05 + 0.18 * tr))
        R = SPEED * (WALK_FRAMES / FPS) / NL * DUTY
        for (n, side), L in self.legs.items():
            off = (6 - n) / 6.0 + (0.5 if side == "R" else 0.0)
            psi = (NL * t - off) % 1.0
            f0 = L["foot"]
            yf, yb = f0.y - R / 2, f0.y + R / 2
            if psi < DUTY:
                s = psi / DUTY
                self.leg(n, side, Vector((f0.x, yf + (yb - yf) * s, 0.0)), True)
                continue
            s = (psi - DUTY) / (1 - DUTY)
            e = ease(s)
            lift = 0.045 * math.sin(math.pi * s) ** 0.8
            self.leg(n, side, Vector((f0.x * (1 - 0.1 * math.sin(math.pi * s)), yb + (yf - yb) * e, lift)), False)

    def pose_idle(self, t: float) -> None:
        def breath(y):
            return 0.5 - 0.5 * math.cos(TAU * (2 * t - (TAIL_TIP - y) * 0.35))

        def F(y):
            return Vector((0.006 * math.sin(TAU * t + y), y, profile(y)[0] + 0.006 * breath(y)))

        look = 0.17 * math.sin(TAU * t) + 0.08 * pulse(t, 0.62, 0.05)
        dip = 0.07 * pulse(t, 0.55, 0.05) - 0.02 * math.sin(TAU * 2 * t)
        self.place_body(F, lambda y: Z, scale=lambda y0, y1: 1.0 + 0.022 * breath(0.5 * (y0 + y1)),
                        extra={"head": qz(look) @ qx(dip)})
        pl = -0.1 + 0.25 * pulse(t, 0.3, 0.04) - 0.25 * pulse(t, 0.56, 0.03) + 0.03 * math.sin(TAU * 7 * t)
        pr = -0.1 + 0.25 * pulse(t, 0.78, 0.04) - 0.3 * pulse(t, 0.12, 0.05) + 0.03 * math.sin(TAU * 5 * t + 1)
        sl = 0.12 + 0.12 * math.sin(TAU * 2 * t)
        sr = 0.12 + 0.12 * math.sin(TAU * 2 * t + 2.0)
        self.feelers((pl, pr), (sl, sr), (0.2 * pulse(t, 0.3, 0.04) - 0.05, 0.2 * pulse(t, 0.78, 0.04) - 0.05))
        for (n, side), L in self.legs.items():
            target = L["foot"].copy()
            if (n, side) in ((2, "L"), (5, "R")):
                ph = 0.42 if side == "L" else 0.86
                lift = pulse(t, ph, 0.025)
                target += Vector((0.02 * L["sx"] * lift, -0.03 * lift, 0.035 * lift))
            self.leg(n, side, target, False)

    def pose_work(self, t: float) -> None:
        c = curl_amount(t)
        hold = smoothstep(0.22, 0.3, t) * (1 - smoothstep(0.62, 0.7, t))
        alert = smoothstep(0.0, 0.03, t) * (1 - smoothstep(0.07, 0.14, t))
        probe = smoothstep(0.86, 0.91, t) * (1 - smoothstep(0.95, 1.0, t))
        k = CURL * c
        x0 = -0.15 * c

        def F(y):
            s = PIVOT - y
            z = profile(y)[0] - DROP * c + 0.05 * c * smoothstep(0.4, 0.7, y)  # 尾段微翘，尾根不触地
            if k < 1e-5:
                return Vector((x0, y, z))
            th = k * s
            return Vector((x0 + (1 - math.cos(th)) / k, PIVOT - math.sin(th) / k, z))

        def U(y):
            th = k * (PIVOT - y)
            return Z * math.cos(ROLL * c) - Vector((math.cos(th), math.sin(th), 0)) * math.sin(ROLL * c)

        pant = 0.5 - 0.5 * math.cos(TAU * 8 * t)
        self.place_body(F, U, scale=lambda y0, y1: 1.0 + hold * 0.016 * pant,
                        extra={"head": qz(0.7 * c) @ qx(0.12 * c - 0.14 * alert + 0.04 * probe)})
        tw = hold * 0.06 * math.sin(TAU * 21 * t)
        # 右须在蜷缩时位于外下侧（身体外翻），改为上收，避免触地
        self.feelers((-0.1 - 0.4 * alert + 0.2 * c + 0.15 * probe + tw, -0.1 - 0.35 * alert - 0.2 * c + 0.12 * probe - tw),
                     (0.1 + 0.3 * alert - 0.55 * c, 0.1 + 0.3 * alert + 0.35 * c),
                     (-0.05 - 0.3 * alert + 0.5 * c + 0.1 * probe, -0.05 - 0.3 * alert + 0.15 * c + 0.1 * probe))
        cl = smoothstep(0.0, 0.5, c)
        for (n, side), L in self.legs.items():
            tuck = self.ps.point(f"seg.{n}", L["tuck"])
            target = L["foot"].lerp(tuck, cl)
            target.z = max(target.z, 0.065 * cl) + 0.03 * math.sin(math.pi * cl)
            self.leg(n, side, target, False)

    # ------------------------------------------------------------------
    def build(self) -> dict:
        ps = self.ps
        dur = {}
        dur["idle"] = bake(self.arm, ps, "idle", LONG_FRAMES, lambda _, t: self.pose_idle(t))
        self.reach_err = 0.0
        dur["walk"] = bake(self.arm, ps, "walk", WALK_FRAMES, lambda _, t: self.pose_walk(t))
        stance = self.reach_err
        dur["work"] = bake(self.arm, ps, "work", LONG_FRAMES, lambda _, t: self.pose_work(t))
        stride = SPEED * WALK_FRAMES / FPS
        return {"durations": dur, "walk_speed": stride * FPS / WALK_FRAMES,
                "checks": {"stanceReach": round(stance, 4), "legCycleSeconds": round(WALK_FRAMES / FPS / NL, 3),
                           "legStanceSweepMeters": round(SPEED * (WALK_FRAMES / FPS) / NL * DUTY, 3)}}


def build_actions(arm) -> dict:
    return GrubAnimator(arm).build()
