"""巡裔驮兽的 idle / walk / work（低头吃草）三个循环动作。

核心职责：四拍侧对步（左后→左前→右后→右前，相位 0/0.25/0.5/0.75，支撑占比 0.65）：支撑相蹄尖以恒定速度
          后移、末段绕蹄尖翻蹄；摆动相前腿腕关节大幅折叠、后腿跗关节屈曲；四肢用“蹄位姿 → 管骨倾角 → 两骨 IK”
          求解，够不着时先规划整体下沉；负重兽脊背中段下沉 3 cm、步幅缩短 10 %。idle 含呼吸、耳抖、甩尾、
          转头嗅地；work 为低头啃食、拉扯与反刍咀嚼。
交互契约：`build_actions(arm, spec)` 写入三条 NLA 轨道并返回 {"durations", "walk_speed", "checks"}；
          walk_speed = 步幅 × 30 / 帧数，与支撑相蹄尖后移速度严格一致（引擎据此移动根节点，不滑步）。
约束与禁忌：所有周期量为整数倍基频，末帧取 t=0；支撑相不得触发 IK 够不着的修正（checks.stanceReach 记录）；
          吃草时口鼻最低点不低于地面。
"""

from __future__ import annotations

import math

from mathutils import Vector

from cre_beast_rig import LEG_BONES, LEG_PARENT, leg_bone
from cre_core import FPS, TAU, Poser, bake, lerp, pulse, qx, qy, qz, smoothstep, two_bone

FOOTFALL = {("H", "L"): 0.0, ("F", "L"): 0.25, ("H", "R"): 0.5, ("F", "R"): 0.75}
LEGS = list(FOOTFALL)
DUTY = 0.65
SAG = 0.075


class BeastAnimator:
    def __init__(self, arm, spec):
        self.arm, self.spec = arm, spec
        self.ps = ps = Poser(arm)
        self.toe0, self.bend0, self.phi0 = {}, {}, {}
        for fh, side in LEGS:
            up, lo, ca, ho = self.names(fh, side)
            H, E, K = ps.head0[up], ps.head0[lo], ps.head0[ca]
            u = (K - H).normalized()
            self.bend0[(fh, side)] = ((E - H) - u * (E - H).dot(u)).normalized()
            self.toe0[(fh, side)] = ps.tail0[ho].copy()
            self.phi0[(fh, side)] = self.phi(H, ps.tail0[ho])
        self.drop = None
        self.need = 0.0
        self.stance_err = 0.0
        self.sag = SAG if spec.loaded else 0.0
        self.graze = [0.7, 0.09, -0.15]

    def tune_graze(self) -> float:
        """二分颈根下压角，使不拉扯时的口鼻骨尾约在地面上 9 cm（网格口鼻再前伸约 6 cm 触地）；
        头部放大的个体（幼兽）口鼻网格超出骨尾更多，目标随之抬高，避免咀嚼时口鼻穿地。"""
        target = (0.09 + 0.7 * max(0.0, self.spec.head - 1.0)) * self.spec.k
        lo, hi = 0.2, 1.3
        z = 0.0
        for _ in range(24):
            self.graze[0] = (lo + hi) / 2
            self.ps.reset()
            self.pose_work(0.35)
            z = self.ps.tail("head").z
            lo, hi = (self.graze[0], hi) if z > target else (lo, self.graze[0])
        return z

    @staticmethod
    def names(fh, side):
        return [leg_bone(fh, side, p) for p in LEG_BONES]

    @staticmethod
    def phi(H, toe) -> float:
        return math.atan2(toe.y - H.y, H.z - toe.z)

    # ------------------------------------------------------------------
    def leg(self, fh, side, toe: Vector, pitch: float, tilt: float, stance: bool) -> None:
        ps = self.ps
        up, lo, ca, ho = self.names(fh, side)
        dq = qx(pitch)
        F = toe - dq @ (ps.tail0[ho] - ps.head0[ho])
        K = F - qx(tilt) @ (ps.tail0[ca] - ps.head0[ca])
        H = ps.carried(up).translation.copy()
        a, b = ps.length[up], ps.length[lo]
        reach = (a + b) * 0.992
        d = (K - H).length
        if d > reach:
            if stance:
                self.need = max(self.need, (d - reach) * d / max(0.05, H.z - K.z))
                self.stance_err = max(self.stance_err, d - reach)
            shift = (H + (K - H) * (reach / d)) - K
            K, F = K + shift, F + shift
        bend = ps.delta(LEG_PARENT[fh]) @ self.bend0[(fh, side)]
        E = two_bone(H, K, a, b, bend)
        ps.aim(up, E)
        ps.aim(lo, K)
        ps.aim(ca, F)
        ps.world(ho, dq, head=F)

    def planted(self, fh, side) -> None:
        up = self.names(fh, side)[0]
        H = self.ps.carried(up).translation
        toe = self.toe0[(fh, side)]
        fac = 1.0 if fh == "F" else 0.75
        self.leg(fh, side, toe.copy(), 0.0, (self.phi(H, toe) - self.phi0[(fh, side)]) * fac, True)

    def gait(self, fh, side, t: float) -> None:
        sp, ps = self.spec, self.ps
        k = sp.k
        R = sp.stride_m * DUTY
        ph = (t - FOOTFALL[(fh, side)]) % 1.0
        toe0 = self.toe0[(fh, side)]
        bias = -0.05 * k if fh == "F" else 0.02 * k
        y_front, y_back = toe0.y - R / 2 + bias, toe0.y + R / 2 + bias
        H = ps.carried(self.names(fh, side)[0]).translation
        fac = 1.0 if fh == "F" else 0.75
        phi0 = self.phi0[(fh, side)]

        def tilt_at(y, br):
            return (self.phi(H, Vector((toe0.x, y, 0.0))) - phi0) * fac + 0.35 * br

        if ph < DUTY:
            s = ph / DUTY
            br = smoothstep(0.7, 1.0, s)
            y = y_front + (y_back - y_front) * s
            self.leg(fh, side, Vector((toe0.x, y, 0.0)), 0.55 * br ** 1.5, tilt_at(y, br), True)
            return
        s = (ph - DUTY) / (1 - DUTY)
        e = 0.5 - 0.5 * math.cos(math.pi * s)
        y = y_back + (y_front - y_back) * e
        front = fh == "F"
        lift = (0.19 if front else 0.15) * k * math.sin(math.pi * min(1.0, s * 1.08)) ** 0.8
        fold = math.sin(math.pi * s ** 0.75) ** 1.6
        pitch = 0.55 * (1 - e) + (0.6 if front else 0.4) * fold
        tilt = lerp(tilt_at(y_back, 1.0), tilt_at(y_front, 0.0), e) + (0.62 if front else 0.2) * fold
        self.leg(fh, side, Vector((toe0.x, y, lift)), pitch, tilt, False)

    # ------------------------------------------------------------------
    def spine(self, loc, d_pelvis, chest_extra=None) -> None:
        ps, a = self.ps, self.sag
        ps.fk("root")
        ps.fk("pelvis", d_pelvis, loc=loc)
        ps.fk("spine.1", qx(a))
        ps.fk("spine.2", qx(-2 * a))
        ps.fk("chest", qx(a) @ (chest_extra or qx(0.0)))

    def extras(self, t: float, energy: float, f_lat: int, f_v: int, graze: bool = False) -> None:
        ps = self.ps
        if graze and not self.spec.loaded:
            # 低头吃草时牵绳不再随头下垂入地，而是向后斜拖到前胸方向，末端保持在地面以上
            k = self.spec.k
            h = ps.head("lead")
            L = ps.length["lead"]
            d = Vector((0.05 * math.sin(TAU * f_lat * t), 0.85, -0.53))
            dz = max(-1.0, min(-0.05, (0.06 * k - h.z) / L))  # 末端（骨尾）不低于地面 6 cm
            flat = Vector((d.x, d.y, 0)).normalized() * math.sqrt(max(0.0, 1.0 - dz * dz))
            ps.aim("lead", h + Vector((flat.x, flat.y, dz)))
            return
        if self.spec.loaded:
            ps.fk("pack", qy(0.015 * energy * math.sin(TAU * f_lat * (t - 0.2))))
            for side in ("L", "R"):
                ps.fk(f"load.{side}", qy(-0.05 * energy * math.sin(TAU * f_lat * (t - 0.28))) @
                      qx(0.03 * energy * math.sin(TAU * f_v * (t - 0.22))))
            ps.fk("cord", qy(-0.12 * energy * math.sin(TAU * f_lat * (t - 0.32))) @
                  qx(0.1 * energy * math.sin(TAU * f_v * (t - 0.3))))
            ps.fk("bell", qx(0.14 * energy * math.sin(TAU * f_v * (t - 0.18))) @
                  qy(0.1 * energy * math.sin(TAU * f_lat * (t - 0.3))))
        else:
            ps.fk("lead", qx(0.12 * energy * math.sin(TAU * f_v * (t - 0.2))) @
                  qy(0.1 * energy * math.sin(TAU * f_lat * (t - 0.3))))

    def skirts(self, lat: float, fore: float, breath: float) -> None:
        for side, sg in (("L", 1), ("R", -1)):
            for part, lag in (("F", 0.0), ("B", 0.3)):
                self.ps.fk(f"skirt.{part}.{side}", qy(-sg * 0.03 * breath + lat) @ qx(fore * (1.0 + lag)))

    # ------------------------------------------------------------------
    def pose_walk(self, t: float) -> None:
        ps, k = self.ps, self.spec.k
        n = len(self.drop) if self.drop else 1
        drop = self.drop[int(round(t * n)) % n] if self.drop else 0.0
        c2 = math.cos(TAU * 2 * (t - 0.08))
        sway = math.sin(TAU * (t - 0.12))
        loc = Vector((0.018 * k * sway, 0.006 * k * math.cos(TAU * 2 * t), 0.011 * k * c2 - drop - 0.012 * k))
        self.spine(loc, qy(0.03 * math.sin(TAU * (t - 0.05))) @ qz(0.025 * math.sin(TAU * t)) @
                   qx(-0.01 * math.cos(TAU * 2 * (t - 0.1))),
                   qy(-0.025 * math.sin(TAU * (t - 0.3))) @ qz(-0.03 * math.sin(TAU * (t - 0.2))))
        nod = math.cos(TAU * 2 * (t - 0.33))
        ps.fk("neck.1", qx(0.03 + 0.04 * nod) @ qz(0.03 * math.sin(TAU * (t - 0.25))))
        ps.fk("neck.2", qx(0.025 * math.cos(TAU * 2 * (t - 0.4))) @ qz(0.02 * math.sin(TAU * (t - 0.3))))
        ps.fk("head", qx(-0.05 * math.cos(TAU * 2 * (t - 0.45))))
        ps.fk("jaw", qx(0.01))
        for side, sg in (("L", 1), ("R", -1)):
            ps.fk(f"ear.{side}", qy(sg * (0.1 + 0.06 * math.cos(TAU * 2 * (t - 0.5)))) @ qz(sg * 0.12))
        ps.fk("tail.1", qy(0.14 * math.sin(TAU * (t - 0.3))) @ qx(-0.05))
        ps.fk("tail.2", qy(0.16 * math.sin(TAU * (t - 0.42))))
        self.skirts(-0.05 * math.sin(TAU * (t - 0.3)), 0.04 * math.sin(TAU * 2 * (t - 0.2)), 0.0)
        for fh, side in LEGS:
            self.gait(fh, side, t)
        self.extras(t, 1.0, 1, 2)

    def pose_idle(self, t: float) -> None:
        ps, k = self.ps, self.spec.k
        breath = 0.5 - 0.5 * math.cos(TAU * 3 * t)
        sway = math.sin(TAU * t)
        self.spine(Vector((0.012 * k * sway, 0.0, -0.004 * k * breath)), qy(-0.012 * sway),
                   qx(-0.012 * breath) @ qz(0.012 * sway))
        turn = 0.42 * pulse(t, 0.27, 0.075)
        sniff = pulse(t, 0.72, 0.05)
        ps.fk("neck.1", qz(turn * 0.35) @ qx(0.02 * breath + 0.06 * sniff))
        ps.fk("neck.2", qz(turn * 0.35) @ qx(0.08 * sniff))
        ps.fk("head", qz(turn * 0.3) @ qy(-turn * 0.2) @ qx(0.1 * sniff - 0.02 * breath))
        ps.fk("jaw", qx(0.01 + 0.04 * pulse(t, 0.76, 0.02)))
        fl = pulse(t, 0.17, 0.012)
        fr = pulse(t, 0.57, 0.012) + pulse(t, 0.63, 0.012)
        ps.fk("ear.L", qz(0.12 + 0.25 * turn) @ qy(0.1 - 0.55 * fl))
        ps.fk("ear.R", qz(-0.12 - 0.1 * turn) @ qy(-0.1 + 0.55 * fr))
        swish = pulse(t, 0.45, 0.022) - pulse(t, 0.5, 0.022)
        ps.fk("tail.1", qy(0.5 * swish + 0.04 * sway) @ qx(-0.03))
        ps.fk("tail.2", qy(0.5 * (pulse(t, 0.47, 0.022) - pulse(t, 0.52, 0.022))))
        self.skirts(-0.01 * sway, 0.0, breath)
        for fh, side in LEGS:
            self.planted(fh, side)
        self.extras(t, 0.25, 3, 3)

    def pose_work(self, t: float) -> None:
        ps, k = self.ps, self.spec.k
        chew = math.sin(TAU * 9 * t)
        tug = pulse(t, 0.18, 0.022) + pulse(t, 0.52, 0.022) + pulse(t, 0.84, 0.022)
        crop = math.sin(TAU * t)
        self.spine(Vector((0.006 * k * crop, 0.0, -0.035 * k)), qx(0.06) @ qz(0.01 * crop), qx(0.02))
        ps.fk("neck.1", qx(self.graze[0] + 0.015 * math.sin(TAU * 2 * t) - 0.05 * tug) @ qz(0.06 * crop))
        ps.fk("neck.2", qx(self.graze[1] - 0.04 * tug) @ qz(0.05 * crop))
        ps.fk("head", qx(self.graze[2] - 0.06 * tug + 0.015 * chew))
        ps.fk("jaw", qx(0.05 + 0.035 * chew) @ qz(0.035 * math.cos(TAU * 9 * t)))
        for side, sg in (("L", 1), ("R", -1)):
            ps.fk(f"ear.{side}", qy(sg * 0.22) @ qz(sg * (0.05 + 0.05 * math.sin(TAU * 2 * t + sg))))
        ps.fk("tail.1", qy(0.08 * math.sin(TAU * 2 * t)) @ qx(-0.02))
        ps.fk("tail.2", qy(0.1 * math.sin(TAU * 2 * (t - 0.08))))
        self.skirts(-0.01 * crop, 0.0, 0.5 - 0.5 * math.cos(TAU * 3 * t))
        for fh, side in LEGS:
            self.planted(fh, side)
        self.extras(t, 0.3, 2, 4, graze=True)

    # ------------------------------------------------------------------
    def build(self) -> dict:
        sp, ps = self.spec, self.ps
        n_walk = int(round(sp.period * FPS))
        raw = []
        for f in range(n_walk):
            ps.reset()
            self.need = 0.0
            self.pose_walk(f / n_walk)
            raw.append(self.need)
        sm = []
        for f in range(n_walk):
            acc = wsum = 0.0
            for q in range(-4, 5):
                w = math.exp(-0.5 * (q / 2.0) ** 2)
                acc += raw[(f + q) % n_walk] * w
                wsum += w
            sm.append(max(acc / wsum, raw[f]) * 1.15 + (0.004 if raw[f] > 0 else 0.0))
        self.drop = sm
        self.tune_graze()
        self.stance_err = 0.0
        dur = {}
        dur["idle"] = bake(self.arm, ps, "idle", 180, lambda _, t: self.pose_idle(t))
        dur["walk"] = bake(self.arm, ps, "walk", n_walk, lambda _, t: self.pose_walk(t))
        dur["work"] = bake(self.arm, ps, "work", 180, lambda _, t: self.pose_work(t))
        speed = sp.stride_m * FPS / n_walk
        ps.reset()
        self.pose_work(0.3)
        muzzle = ps.tail("head").z
        return {"durations": dur, "walk_speed": speed,
                "checks": {"stanceReach": round(self.stance_err, 4), "maxDrop": round(max(sm), 4),
                           "grazeMuzzleZ": round(muzzle, 3), "grazeNeckPitch": round(self.graze[0], 3)}}


def build_actions(arm, spec) -> dict:
    return BeastAnimator(arm, spec).build()
