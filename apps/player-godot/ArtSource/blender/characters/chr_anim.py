"""程序化角色动画：idle / walk / talk 三个循环动作。

核心职责：以“相对父骨、静止姿态轴向”的旋转增量描述每帧姿态，经静止矩阵共轭换算为骨骼局部四元数；
          双腿用解析两骨 IK 求解（脚目标在世界空间给定），原地行走时支撑脚以恒定速度后移，保证不滑步。
交互契约：`build_actions(arm_obj, body, style)` 创建三个动作并各自压入同名 NLA 轨道，返回
          {名称: 时长秒}；style 字典可含 head_tilt/head_pitch/chest_pitch/prop_arm/gesture_arm/extras 等个性参数。
约束与禁忌：30 fps；所有周期量只用整数倍基频正弦，首末帧严格相等；不写位置以外的缩放通道。
"""

from __future__ import annotations

import math

import bpy
from mathutils import Quaternion, Vector

from chr_mesh import smoothstep as smooth

FPS = 30
TAU = 2 * math.pi


def qx(a: float) -> Quaternion:
    return Quaternion((1, 0, 0), a)


def qy(a: float) -> Quaternion:
    return Quaternion((0, 1, 0), a)


def qz(a: float) -> Quaternion:
    return Quaternion((0, 0, 1), a)


def qaxis(axis, a: float) -> Quaternion:
    return Quaternion(Vector(axis).normalized(), a)


class Rig:
    def __init__(self, arm_obj, body):
        self.obj = arm_obj
        self.body = body
        self.rest = {b.name: b.matrix_local.copy() for b in arm_obj.data.bones}
        self.rest_q = {n: m.to_quaternion() for n, m in self.rest.items()}
        self.head = {n: m.translation.copy() for n, m in self.rest.items()}
        self.names = [b.name for b in arm_obj.data.bones]

    def local_q(self, name: str, delta: Quaternion) -> Quaternion:
        r = self.rest_q[name]
        return r.inverted() @ delta @ r

    def leg_ik(self, side: str, d_hips: Quaternion, hips_offset: Vector, ankle: Vector, foot_pitch: float,
               toe_pitch: float = 0.0) -> dict:
        h = self.head
        pelvis = h["hips"]
        hip, knee, ank = h[f"thigh.{side}"], h[f"shin.{side}"], h[f"foot.{side}"]
        hip_posed = pelvis + hips_offset + d_hips @ (hip - pelvis)
        v = d_hips.inverted() @ (ankle - hip_posed)
        a, b = (knee - hip).length, (ank - knee).length
        d = min(max(v.length, abs(a - b) + 1e-3), (a + b) * 0.9995)
        u1, u2 = (knee - hip), (ank - knee)
        beta0 = math.pi - u1.angle(u2) if u1.angle(u2) > 1e-6 else math.pi
        beta = math.acos(max(-1.0, min(1.0, (a * a + b * b - d * d) / (2 * a * b))))
        knee_q = qx(beta0 - beta)
        w = u1 + knee_q @ u2
        thigh_q = w.rotation_difference(v)
        foot_q = (d_hips @ thigh_q @ knee_q).inverted() @ qx(foot_pitch)
        return {f"thigh.{side}": thigh_q, f"shin.{side}": knee_q, f"foot.{side}": foot_q, f"toe.{side}": qx(toe_pitch)}


def _ident():
    return Quaternion()


def _base_pose(rig: Rig, style: dict) -> dict:
    pose = {n: _ident() for n in rig.names}
    pose["neck"] = qy(style.get("head_tilt", 0.0) * 0.4) @ qx(style.get("head_pitch", 0.0) * 0.5)
    pose["head"] = qy(style.get("head_tilt", 0.0) * 0.6) @ qx(style.get("head_pitch", 0.0) * 0.5)
    pose["chest"] = qx(style.get("chest_pitch", 0.0))
    pose["spine"] = qx(style.get("spine_pitch", 0.0))
    return pose


def _apply(pose: dict, name: str, q: Quaternion) -> None:
    pose[name] = q @ pose[name]


def _arm_rest_dir(rig: Rig, bone: str) -> Vector:
    return (rig.rest[bone].to_3x3() @ Vector((0, 1, 0))).normalized()


def bump(t: float, center: float, width: float) -> float:
    """周期为 1 的高斯脉冲：首末帧取值相同，用于耳抖、扫视等一次性小动作。"""
    d = ((t - center + 0.5) % 1.0) - 0.5
    return math.exp(-(d / width) ** 2)


def _extras(pose: dict, rig: Rig, t: float, style: dict, energy: float) -> None:
    flick = style.get("ear_flick", 0.0) * (1.0 - 0.6 * energy)
    leaf_amp = style.get("leaf_amp", 1.0)
    for n in rig.names:
        if n.startswith("ear_"):
            lag = {"ear_base": 0.0, "ear_mid": 0.07, "ear_tip": 0.14}[n[:-2]]
            sg = 1 if n.endswith(".L") else -1
            amp = (0.05 + 0.06 * energy) * (1.0 if "base" in n else 1.3)
            # 耳抖：左右耳各在固定相位快速后压再弹回，越靠耳尖越滞后
            fl = flick * bump(t, (0.31 if sg > 0 else 0.74) + lag * 0.15, 0.025) * (1.0 if "base" in n else 0.7)
            _apply(pose, n, qx(amp * math.sin(TAU * (2 * t - lag)) + fl) @ qz(sg * (0.03 * math.sin(TAU * (t + lag))
                                                                                  - 0.6 * fl)))
        elif n.startswith("leaf_"):
            i = int(n[-1])
            _apply(pose, n, qx(leaf_amp * 0.06 * math.sin(TAU * (t + i * 0.25)))
                   @ qy(leaf_amp * 0.05 * math.sin(TAU * (2 * t + i * 0.2))))


def pose_idle(rig: Rig, t: float, style: dict) -> tuple:
    pose = _base_pose(rig, style)
    ia = style.get("idle_amp", 1.0)
    sway = ia * math.sin(TAU * t)
    off = Vector((0.011 * sway, 0.0, -0.003 * (0.5 - 0.5 * math.cos(TAU * 2 * t))))
    d_hips = qy(-0.018 * sway) @ qz(0.02 * ia * math.sin(TAU * t + 0.6))
    pose["hips"] = d_hips
    breath = 0.5 - 0.5 * math.cos(TAU * 2 * t)
    _apply(pose, "spine", qy(0.014 * sway))
    _apply(pose, "chest", qx(-0.02 * breath) @ qy(0.006 * sway))
    _apply(pose, "neck", qz(0.03 * ia * math.sin(TAU * t + 1.2)))
    _apply(pose, "head", qz(0.05 * ia * math.sin(TAU * t + 1.0)) @ qx(0.025 * ia * math.sin(TAU * 2 * t + 0.4)))
    scan = style.get("scan", 0.0)
    if scan:
        # 定格式扫视：头部分段转向、停住、再转回，首末帧为正前方
        yaw = scan * (smooth(0.18, 0.26, t) - 2 * smooth(0.52, 0.6, t) + smooth(0.84, 0.92, t))
        _apply(pose, "head", qz(yaw))
    for s, sg in (("L", 1), ("R", -1)):
        _apply(pose, f"shoulder.{s}", qy(sg * 0.012 * breath))
        if s not in (style.get("prop_arm") or ""):
            _apply(pose, f"upper_arm.{s}", qx(0.025 * ia * math.sin(TAU * t + (0 if s == "L" else 0.8))))
            _apply(pose, f"forearm.{s}", qx(-0.03 * breath))
        pose.update(rig.leg_ik(s, d_hips, off, rig.head[f"foot.{s}"], 0.0))
    for n in ("hem.F.L", "hem.F.R", "hem.B.L", "hem.B.R"):
        _apply(pose, n, qx(0.01 * sway))
    _extras(pose, rig, t, style, 0.2)
    return pose, off


def walk_params(rig: Rig, style: dict | None = None) -> dict:
    """步态参数；style 可给 walk_period / walk_stance / stride（步幅倍率）做物种与年龄差异。"""
    k = rig.body.spec.height / 1.75
    st = style or {}
    stride = st.get("stride", 1.0)
    return dict(period=st.get("walk_period", 1.1), stance=st.get("walk_stance", 0.6),
                reach_front=0.25 * k * stride, reach_back=0.37 * k * stride)


def _foot_track(rig: Rig, side: str, ph: float, wp: dict) -> tuple:
    """返回 (踝目标, 脚俯仰, 脚趾俯仰)；ph∈[0,1) 中 [0,stance) 为支撑相。"""
    h = rig.head
    ank0, ball0 = h[f"foot.{side}"], h[f"toe.{side}"]
    st, fr, bk = wp["stance"], wp["reach_front"], wp["reach_back"]
    lift = 0.11 * rig.body.spec.height / 1.75
    rel = ank0 - ball0
    if ph < st:
        s = ph / st
        y = -fr + (fr + bk) * s
        heel = max(0.0, (s - 0.55) / 0.45) ** 1.4 * 0.62
        ball = Vector((ball0.x, ball0.y + y, ball0.z))
        return ball + qx(heel) @ rel, heel, -heel * 0.9
    s = (ph - st) / (1 - st)
    e = 0.5 - 0.5 * math.cos(math.pi * s)
    y = bk + (-fr - bk) * e
    z = lift * math.sin(math.pi * min(1.0, s * 1.15)) ** 1.2
    pitch = 0.62 * (1 - s) ** 2 - 0.22 * math.sin(math.pi * s) * s
    ball = Vector((ball0.x, ball0.y + y, ball0.z + z))
    return ball + qx(pitch) @ rel, pitch, -0.3 * (1 - s) ** 2


def pose_walk(rig: Rig, t: float, style: dict, wp: dict, hip_drop: float) -> tuple:
    pose = _base_pose(rig, style)
    cL = math.cos(TAU * t)
    stance = math.sin(TAU * (t - 0.05))
    sway = style.get("sway", 1.0)
    ha = style.get("head_amp", 1.0)
    # bounce：只向下的额外起伏（双支撑时最低），保证两腿始终够得着地面
    dip = style.get("bounce", 0.0) * (0.5 + 0.5 * math.cos(TAU * 2 * t))
    off = Vector((0.016 * sway * stance, 0.0, -hip_drop - dip))
    d_hips = qz(-0.07 * cL) @ qy(-0.035 * sway * stance) @ qx(-0.03)
    pose["hips"] = d_hips
    _apply(pose, "spine", qz(0.06 * cL) @ qx(0.02) @ qy(0.028 * stance))
    _apply(pose, "chest", qz(0.05 * cL) @ qx(0.015 + 0.012 * math.cos(TAU * 2 * t)) @ qy(0.03 * (sway - 1) * stance))
    _apply(pose, "neck", qz(-0.025 * ha * cL))
    _apply(pose, "head", qz(-0.015 * ha * cL) @ qx(-0.015 * ha * math.cos(TAU * 2 * t)))
    for s, sg, ph in (("L", 1, t % 1.0), ("R", -1, (t + 0.5) % 1.0)):
        ank, pitch, toe = _foot_track(rig, s, ph, wp)
        pose.update(rig.leg_ik(s, d_hips, off, ank, pitch, toe))
        swing = cL if s == "L" else -cL
        if s in (style.get("prop_arm") or ""):
            _apply(pose, f"upper_arm.{s}", qx(0.03 * swing))
        else:
            amp = style.get("arm_swing", 0.24)
            _apply(pose, f"upper_arm.{s}", qx(amp * swing) @ qy(sg * 0.03))
            _apply(pose, f"forearm.{s}", qx(-0.12 - 0.12 * max(0.0, -swing)))
        _apply(pose, f"shoulder.{s}", qx(0.03 * swing))
    for n, sg in (("hem.F.L", 1), ("hem.B.L", 1), ("hem.F.R", -1), ("hem.B.R", -1)):
        _apply(pose, n, qx(-0.1 * sg * math.cos(TAU * (t - 0.08))))
    _extras(pose, rig, t, style, 1.0)
    return pose, off


def pose_talk(rig: Rig, t: float, style: dict) -> tuple:
    pose = _base_pose(rig, style)
    off = Vector((0.007 * math.sin(TAU * t), 0.0, 0.0))
    d_hips = qy(-0.012 * math.sin(TAU * t))
    pose["hips"] = d_hips
    g = style.get("gesture_arm", "R")
    gs = 1 if g == "L" else -1
    beat = math.sin(TAU * 2 * t)
    _apply(pose, "chest", qz(gs * 0.05 * math.sin(TAU * t)) @ qx(-0.01 - 0.008 * beat))
    _apply(pose, "neck", qx(0.04 + 0.035 * math.sin(TAU * 3 * t)) @ qz(-gs * 0.05 * math.sin(TAU * t + 0.5)))
    _apply(pose, "head", qx(0.03 * math.sin(TAU * 3 * t + 0.5)) @ qy(0.03 * math.sin(TAU * t + 1.0)))
    lift = style.get("gesture_lift", 1.0)
    fdir = _arm_rest_dir(rig, f"forearm.{g}")
    _apply(pose, f"upper_arm.{g}", qx(-0.32 * lift - 0.07 * beat) @ qy(-gs * 0.12))
    _apply(pose, f"forearm.{g}", qx(-1.05 * lift - 0.16 * math.sin(TAU * 2 * t + 0.6)) @
           qaxis(fdir, gs * (0.7 + 0.35 * math.sin(TAU * 2 * t + 1.2))))
    _apply(pose, f"hand.{g}", qx(0.18 * math.sin(TAU * 4 * t)) @ qz(gs * 0.15 * math.sin(TAU * 2 * t)))
    other = "L" if g == "R" else "R"
    if other not in (style.get("prop_arm") or ""):
        _apply(pose, f"upper_arm.{other}", qx(-0.04 - 0.02 * math.sin(TAU * t)))
        _apply(pose, f"forearm.{other}", qx(-0.18 - 0.05 * math.sin(TAU * 2 * t)))
    for s in ("L", "R"):
        pose.update(rig.leg_ik(s, d_hips, off, rig.head[f"foot.{s}"], 0.0))
    _extras(pose, rig, t, style, 0.5)
    return pose, off


def _hip_drop(rig: Rig, wp: dict, frames: int) -> list:
    """逐帧求能让两条支撑腿都够得着的最小髋部下沉量，再做循环平滑。"""
    h = rig.head
    raw = []
    for f in range(frames):
        t = f / frames
        need = 0.0
        for s, ph in (("L", t), ("R", (t + 0.5) % 1.0)):
            ank, _, _ = _foot_track(rig, s, ph, wp)
            hip = h[f"thigh.{s}"]
            L = ((h[f"shin.{s}"] - hip).length + (h[f"foot.{s}"] - h[f"shin.{s}"]).length) * 0.985
            dx, dy = ank.x - hip.x, ank.y - hip.y
            reach_z = math.sqrt(max(0.0, L * L - dx * dx - dy * dy))
            need = max(need, (hip.z - ank.z) - reach_z)
        raw.append(max(0.0, need) + 0.012)
    out = []
    for f in range(frames):
        acc = wsum = 0.0
        for k in range(-3, 4):
            w = math.exp(-0.5 * (k / 1.6) ** 2)
            acc += raw[(f + k) % frames] * w
            wsum += w
        out.append(max(acc / wsum, raw[f]))
    return out


def _write_action(rig: Rig, name: str, poses: list) -> bpy.types.Action:
    obj = rig.obj
    ad = obj.animation_data or obj.animation_data_create()
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    ad.action = action
    n = len(poses)
    for bone in rig.names:
        qs, prev = [], None
        for pose, _ in poses:
            q = rig.local_q(bone, pose.get(bone, Quaternion()))
            if prev is not None and q.dot(prev) < 0:
                q = -q
            qs.append(q)
            prev = q
        path = f'pose.bones["{bone}"].rotation_quaternion'
        for i in range(4):
            fc = action.fcurve_ensure_for_datablock(obj, path, index=i, group_name=bone)
            fc.keyframe_points.add(n)
            co = []
            for f, q in enumerate(qs):
                co.extend((f, q[i]))
            fc.keyframe_points.foreach_set("co", co)
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            fc.update()
    r = rig.rest_q["hips"].inverted()
    for i in range(3):
        fc = action.fcurve_ensure_for_datablock(obj, 'pose.bones["hips"].location', index=i, group_name="hips")
        fc.keyframe_points.add(n)
        co = []
        for f, (_, off) in enumerate(poses):
            co.extend((f, (r @ off)[i]))
        fc.keyframe_points.foreach_set("co", co)
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()
    track = ad.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, action)
    strip.name = name
    ad.action = None
    return action


def build_actions(arm_obj, body, style: dict, clips: tuple = ("idle", "walk", "talk"), props: dict | None = None) -> dict:
    """生成动作；clips 含 work / sit 时由 chr_anim_rest 追加（props 为手持物的静止锚点，见该模块）。"""
    rig = Rig(arm_obj, body)
    out = {}
    n = int(round(style.get("idle_period", 3.0) * FPS))
    _write_action(rig, "idle", [pose_idle(rig, f / n, style) for f in range(n + 1)])
    out["idle"] = n / FPS
    wp = walk_params(rig, style)
    n = int(round(wp["period"] * FPS))
    drop = _hip_drop(rig, wp, n)
    _write_action(rig, "walk", [pose_walk(rig, f / n, style, wp, drop[f % n]) for f in range(n + 1)])
    out["walk"] = n / FPS
    # 速度按实际整数帧周期计算，周期不是 1/30 s 整数倍时也不滑步
    speed = (wp["reach_front"] + wp["reach_back"]) / (wp["stance"] * n / FPS)
    n = int(round(style.get("talk_period", 2.4) * FPS))
    _write_action(rig, "talk", [pose_talk(rig, f / n, style) for f in range(n + 1)])
    out["talk"] = n / FPS
    meta = {}
    if "work" in clips or "sit" in clips:
        from chr_anim_rest import build_rest_actions
        rest = build_rest_actions(rig, style, clips, props or {}, _write_action)
        out.update(rest["durations"])
        meta = rest["meta"]
    return {"durations": out, "walk_speed": speed, "meta": meta}
