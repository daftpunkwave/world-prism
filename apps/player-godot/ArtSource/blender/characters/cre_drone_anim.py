"""泊星者维护无人机的 idle / walk（巡航）/ work（下探扫描）三个循环动作。

核心职责：根骨始终在地面，机身骨 hull 悬停在 1.8 m：idle 上下浮动 ±6 cm 并缓慢偏航、传感眼左右扫视；
          walk 机头前倾约 8°、三个涵道再前倾 10° 做推力矢量、转子更快，引擎按 1.6 m/s 移动根节点；
          work 机身降到 1.5 m，折叠臂展开把工具头伸到离地约 0.4 m，扫描光线扇面两次脉冲展开并左右扫过，
          随后收臂、回升。转子按“每帧固定角度 × 帧数 = 整圈”旋转，循环首尾严格一致。
交互契约：`build_actions(arm)` 写入三条 NLA 轨道并返回 {"durations", "walk_speed", "checks"}；
          机械臂展开姿态由一次两骨 IK 求出各骨相对父骨的增量，过程中以四元数插值展开/收回。
约束与禁忌：所有周期量为整数倍基频，末帧取 t=0；扫描光线在非扫描时缩到 0.001 藏在工具头内；
          转子每帧转角 < 45° 以免插值反转。
"""

from __future__ import annotations

import math

from mathutils import Quaternion, Vector

from cre_core import FPS, TAU, Poser, bake, ease, pulse, qx, qy, qz, smoothstep, two_bone

HOVER = 1.8
IDLE_FRAMES, WALK_FRAMES, WORK_FRAMES = 120, 60, 180
SPIN = {"idle": 24.0, "walk": 30.0, "work": 24.0}   # 度/帧：五叶转子，每圈帧数整除动作帧数
SPEED = 1.6
DIRS = {"F.L": 1.0, "F.R": -1.0, "B": 1.0}
WORK_Z = 1.5
TIP_TARGET = Vector((0.035, -0.33, 0.40))
TINY = 0.001


def _clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


class DroneAnimator:
    def __init__(self, arm):
        self.arm = arm
        self.ps = Poser(arm)
        self.ext = self.solve_arm()

    # ------------------------------------------------------------------
    def hull(self, z: float, pitch: float, roll: float = 0.0, yaw: float = 0.0, x: float = 0.0) -> None:
        ps = self.ps
        ps.fk("root")
        ps.fk("hull", qz(yaw) @ qx(pitch) @ qy(roll), loc=(x, 0.0, z - HOVER))

    def fans(self, clip: str, t: float, frames: int, tilt: float, wobble: float = 0.0) -> None:
        ang = math.radians(SPIN[clip]) * round(t * frames)
        for key, d in DIRS.items():
            self.ps.fk(f"duct.{key}", qx(tilt + wobble * math.sin(TAU * 2 * t + len(key))))
            self.ps.fk(f"fan.{key}", qz(d * ang))

    def scan(self, s: float, sweep: float) -> None:
        k = TINY + (1.0 - TINY) * s
        self.ps.fk("scan", qy(sweep), scale=(k, k, k))

    def claws(self, open_: float) -> None:
        self.ps.fk("claw.L", qz(0.35 * open_))
        self.ps.fk("claw.R", qz(-0.35 * open_))

    # ------------------------------------------------------------------
    def solve_arm(self) -> dict:
        """在下探姿态下用两骨 IK 求展开臂，并换算成各骨相对父骨的增量四元数。"""
        ps = self.ps
        ps.reset()
        self.hull(WORK_Z, 0.06)
        tool = ps.length["arm.3"]
        wrist = TIP_TARGET + Vector((0, 0, tool))
        S = ps.carried("arm.1").translation.copy()
        elbow = two_bone(S, wrist, ps.length["arm.1"], ps.length["arm.2"], Vector((0, 1, 0.4)))
        ps.aim("arm.1", elbow)
        ps.aim("arm.2", wrist)
        ps.aim("arm.3", TIP_TARGET)
        out = {}
        for n in ("arm.1", "arm.2", "arm.3"):
            r = ps.rest_q[n]
            lq = (ps.carried(n).inverted() @ ps.P[n]).to_quaternion()
            out[n] = r @ lq @ r.inverted()
        self.reach = (wrist - S).length - (ps.length["arm.1"] + ps.length["arm.2"])
        ps.reset()
        return out

    def arm_pose(self, u1: float, u2: float, u3: float, trail: float = 0.0) -> None:
        ident = Quaternion()
        self.ps.fk("arm.1", ident.slerp(self.ext["arm.1"], u1) @ qx(trail))
        self.ps.fk("arm.2", ident.slerp(self.ext["arm.2"], u2))
        self.ps.fk("arm.3", ident.slerp(self.ext["arm.3"], u3))

    # ------------------------------------------------------------------
    def pose_idle(self, t: float) -> None:
        bob = 0.06 * math.sin(TAU * t)
        self.hull(HOVER + bob, 0.012 * math.sin(TAU * 2 * t + 0.6), 0.018 * math.sin(TAU * 2 * t),
                  0.06 * math.sin(TAU * t + 1.2))
        self.fans("idle", t, IDLE_FRAMES, -0.02 * math.cos(TAU * t), 0.015)
        look = 0.32 * (pulse(t, 0.3, 0.06) - pulse(t, 0.62, 0.06))
        self.ps.fk("eye", qz(look) @ qx(0.06 + 0.1 * pulse(t, 0.82, 0.05)))
        self.arm_pose(0.0, 0.0, 0.0, 0.015 * math.sin(TAU * t))
        self.claws(0.4 * pulse(t, 0.45, 0.02))
        self.scan(0.0, 0.0)

    def pose_walk(self, t: float) -> None:
        bob = 0.03 * math.sin(TAU * 2 * t)
        pitch = math.radians(8.0) + 0.012 * math.sin(TAU * 2 * t + 0.8)
        self.hull(HOVER + bob, pitch, 0.02 * math.sin(TAU * t), 0.015 * math.sin(TAU * t + 0.5),
                  0.015 * math.sin(TAU * t))
        self.fans("walk", t, WALK_FRAMES, math.radians(10.0), 0.02)
        self.ps.fk("eye", qx(-pitch * 0.8) @ qz(0.12 * math.sin(TAU * t)))
        self.arm_pose(0.0, 0.0, 0.0, -0.05 - 0.02 * math.sin(TAU * 2 * t))
        self.claws(0.0)
        self.scan(0.0, 0.0)

    def pose_work(self, t: float) -> None:
        down = ease(_clamp01((t - 0.02) / 0.14)) * (1 - ease(_clamp01((t - 0.86) / 0.12)))
        unfold = ease(_clamp01((t - 0.1) / 0.2)) * (1 - ease(_clamp01((t - 0.72) / 0.16)))
        u1 = ease(_clamp01(unfold / 0.75))
        u2 = ease(_clamp01((unfold - 0.15) / 0.85))
        u3 = ease(_clamp01((unfold - 0.35) / 0.65))
        bob = 0.015 * math.sin(TAU * 3 * t) * (1 - 0.6 * down)
        z = HOVER + (WORK_Z - HOVER) * down + bob
        self.hull(z, 0.06 * down + 0.01 * math.sin(TAU * 2 * t), 0.012 * math.sin(TAU * 2 * t))
        self.fans("work", t, WORK_FRAMES, -0.05 * down, 0.012)
        self.ps.fk("eye", qx(0.45 * unfold) @ qz(0.18 * math.sin(TAU * 3 * t) * unfold))
        self.arm_pose(u1, u2, u3)
        s = smoothstep(0.33, 0.37, t) * (1 - smoothstep(0.47, 0.5, t)) + \
            smoothstep(0.55, 0.59, t) * (1 - smoothstep(0.69, 0.72, t))
        self.scan(s, 0.55 * math.sin(TAU * 6 * t))
        self.claws(0.5 * smoothstep(0.25, 0.32, t) * (1 - smoothstep(0.7, 0.76, t)))

    # ------------------------------------------------------------------
    def build(self) -> dict:
        ps = self.ps
        dur = {"idle": bake(self.arm, ps, "idle", IDLE_FRAMES, lambda _, t: self.pose_idle(t)),
               "walk": bake(self.arm, ps, "walk", WALK_FRAMES, lambda _, t: self.pose_walk(t)),
               "work": bake(self.arm, ps, "work", WORK_FRAMES, lambda _, t: self.pose_work(t))}
        ps.reset()
        self.pose_work(0.5)
        tip = ps.tail("arm.3")
        return {"durations": dur, "walk_speed": SPEED,
                "checks": {"armReachSlack": round(-self.reach, 3), "workToolTipZ": round(tip.z, 3),
                           "hoverCenterZ": HOVER, "walkPitchDeg": 8.0,
                           "rotorRevsPerClip": {c: round(SPIN[c] * n / 360.0, 3) for c, n in
                                                (("idle", IDLE_FRAMES), ("walk", WALK_FRAMES),
                                                 ("work", WORK_FRAMES))}}}


def build_actions(arm) -> dict:
    return DroneAnimator(arm).build()


__all__ = ["build_actions", "FPS"]
