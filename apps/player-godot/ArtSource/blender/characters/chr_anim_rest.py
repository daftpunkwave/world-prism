"""坐姿与劳作两个原地循环动作（sit / work）。

核心职责：在 chr_anim 的“相对父骨、静止轴向”旋转增量约定上提供前向运动学求值、两骨手臂 IK 与单膝跪地的
          腿部解算，生成 sit（坐面高 SEAT_Z、4 s 呼吸循环）与 work（单膝跪地、双手在地面附近劳作、3.6 s 循环；
          style work_mode="stand" 时改为站立俯身在台面前调校，供长袍角色避免下摆穿地）。
交互契约：`build_rest_actions(rig, style, clips, props, write)` 返回 {"durations": {...}, "meta": {...}}；
          props = {"L"/"R": {"kind": "staff"|"hang"|"carry", "anchor": 静止姿态下道具底部点 (Vector)}}：
          持物手在两个动作里保持静止世界朝向、只做平移，使长杖/提桶/花盆竖直落地而不穿地；
          角色原点位于座位前方地面，坐姿时髋关节在原点后方 SEAT_BACK 处、臀下坐面高 SEAT_Z。
约束与禁忌：30 fps；周期量只用整数倍基频，首末帧严格相等；不写缩放通道；双脚在两个动作中静止不滑动。
"""

from __future__ import annotations

import math

from mathutils import Matrix, Quaternion, Vector

from chr_anim import FPS, TAU, _apply, _base_pose, _extras, qx, qy, qz

SEAT_Z = 0.45
SEAT_BACK = 0.30
SIT_PERIOD = 4.0
WORK_PERIOD = 3.6


class FK:
    """前向运动学：骨的累计旋转 D[b] = D[父] @ 增量，头部位置沿父骨累计旋转静止偏移。"""

    def __init__(self, rig):
        self.rig = rig
        bones = rig.obj.data.bones
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        depth = {}

        def d(n):
            if n not in depth:
                p = self.parent[n]
                depth[n] = 0 if p is None else d(p) + 1
            return depth[n]
        self.order = sorted(self.parent, key=d)

    def solve(self, pose: dict, off: Vector) -> tuple:
        h = self.rig.head
        D, P = {}, {}
        for n in self.order:
            p = self.parent[n]
            q = pose.get(n, Quaternion())
            if p is None:
                D[n], P[n] = q.copy(), h[n].copy()
            else:
                D[n] = D[p] @ q
                P[n] = P[p] + D[p] @ (h[n] - h[p])
            if n == "hips":
                P[n] = P[n] + off
        return D, P


def frame_rot(d0: Vector, n0: Vector, d1: Vector, n1: Vector) -> Quaternion:
    """把静止帧（方向 d0、掌法线 n0）转到目标帧（d1、n1）的世界旋转。"""
    def basis(d, n):
        d = d.normalized()
        n = (n - d * n.dot(d)).normalized()
        return Matrix((d, n, d.cross(n))).transposed()
    return (basis(d1, n1) @ basis(d0, n0).transposed()).to_quaternion()


def arm_ik(fk: FK, pose: dict, off: Vector, side: str, target: Vector, pole: Vector, hand_world=None) -> Vector:
    """两骨手臂 IK：腕到 target（够不着时沿方向伸直），肘朝 pole；hand_world 为手的世界累计旋转。"""
    h = fk.rig.head
    D, P = fk.solve(pose, off)
    ua, fa, hd = f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"
    S = P[ua]
    u1, u2 = h[fa] - h[ua], h[hd] - h[fa]
    a, b = u1.length, u2.length
    v = target - S
    dist = min(max(v.length, abs(a - b) + 1e-3), (a + b) * 0.999)
    n = v.normalized()
    ca = (a * a + dist * dist - b * b) / (2 * a * dist)
    perp = pole - n * pole.dot(n)
    perp = perp.normalized() if perp.length > 1e-6 else n.orthogonal().normalized()
    E = S + n * (a * ca) + perp * (a * math.sqrt(max(0.0, 1 - ca * ca)))
    W = S + n * dist
    r1 = u1.rotation_difference(E - S)
    r2 = (r1 @ u2).rotation_difference(W - E) @ r1
    pose[ua] = D[f"shoulder.{side}"].inverted() @ r1
    pose[fa] = r1.inverted() @ r2
    pose[hd] = r2.inverted() @ (hand_world if hand_world is not None else r2)
    return W


def _lengths(rig, s: str) -> tuple:
    h = rig.head
    return (h[f"shin.{s}"] - h[f"thigh.{s}"]).length, (h[f"foot.{s}"] - h[f"shin.{s}"]).length


def _hip_at(rig, d_hips: Quaternion, s: str) -> Vector:
    h = rig.head
    return h["hips"] + d_hips @ (h[f"thigh.{s}"] - h["hips"])


def _hand_frame(rig, s: str, d1: Vector, n1: Vector) -> Quaternion:
    j = rig.body.joints
    return frame_rot(j[f"hand_dir.{s}"], j[f"palm.{s}"], d1, n1)


def _held(rig, prop: dict, s: str, anchor_target: Vector) -> Vector:
    """持物手：道具底部移到 anchor_target 时腕应到的位置（手保持静止世界朝向）。"""
    return anchor_target - (prop["anchor"] - rig.head[f"hand.{s}"])


# ---------------------------------------------------------------------------
# 静态解算
# ---------------------------------------------------------------------------

def sit_setup(rig, style: dict) -> dict:
    h = rig.head
    k = rig.body.spec.height / 1.75
    d_hips = qx(-0.1)
    hz = SEAT_Z + 0.1 * k + style.get("seat_pad", 0.0)
    ref = _hip_at(rig, d_hips, "L")
    off = Vector((0.0, SEAT_BACK - ref.y, hz - ref.z))
    ankles, knees = {}, {}
    for s, sg in (("L", 1), ("R", -1)):
        a, b = _lengths(rig, s)
        hip = _hip_at(rig, d_hips, s) + off
        ank0 = h[f"foot.{s}"]
        lean = 0.05 * k
        zk = ank0.z + math.sqrt(max(0.0, b * b - lean * lean))
        dz = hip.z - zk
        horiz = math.sqrt(max(0.0, a * a - dz * dz)) * 0.985
        y = hip.y - horiz - lean
        ankles[s] = Vector((ank0.x * 1.18, y, ank0.z))
        knees[s] = Vector((ank0.x * 1.1, hip.y - horiz, zk))
    return dict(d_hips=d_hips, off=off, ankles=ankles, knees=knees, hz=hz)


def stand_work_setup(rig, style: dict) -> dict:
    """站立劳作（style work_mode="stand"，如长袍观察使在台面前操作仪器）：双脚原位、髋微前倾略下沉。"""
    h = rig.head
    k = rig.body.spec.height / 1.75
    off = Vector((0.0, 0.0, -0.012 * k))
    return dict(mode="stand", d_hips=qx(0.06), off=off, ankles={s: h[f"foot.{s}"].copy() for s in ("L", "R")},
                pitches={"L": (0.0, 0.0), "R": (0.0, 0.0)}, kneel=None, front=None, knee=None,
                hz=h["hips"].z + off.z)


def work_setup(rig, style: dict) -> dict:
    if style.get("work_mode") == "stand":
        return stand_work_setup(rig, style)
    h = rig.head
    k = rig.body.spec.height / 1.75
    kneel = style.get("kneel_side", "R")
    front = "L" if kneel == "R" else "R"
    d_hips = qx(style.get("work_hip_pitch", 0.32))
    a, b = _lengths(rig, kneel)
    zk = 0.075 * k * rig.body.spec.joint_thick + 0.008
    fwd = 0.11 * k
    hz = zk + math.sqrt(max(0.0, a * a - fwd * fwd))
    ref = _hip_at(rig, d_hips, kneel)
    hip_y = h["hips"].y + 0.03 * k
    off = Vector((0.0, hip_y - ref.y, hz - ref.z))
    hip_k = ref + off
    K = Vector((hip_k.x * 0.95, hip_k.y - fwd, zk))
    rel = h[f"toe.{kneel}"] - h[f"foot.{kneel}"]
    pitch = 1.38 - math.atan2(-rel.z, -rel.y)
    rel_r = qx(pitch) @ rel
    az = h[f"toe.{kneel}"].z - rel_r.z
    ay = K.y + math.sqrt(max(0.0, b * b - (az - zk) ** 2))
    ankles = {kneel: Vector((K.x, ay, az))}
    pitches = {kneel: (pitch, -pitch * 0.92), front: (0.0, 0.0)}
    af, bf = _lengths(rig, front)
    hip_f = _hip_at(rig, d_hips, front) + off
    ank0 = h[f"foot.{front}"]
    kz = ank0.z + bf * 0.995
    dz = hip_f.z - kz
    horiz = math.sqrt(max(0.0, af * af - dz * dz)) * 0.97
    ankles[front] = Vector((ank0.x * 1.3, hip_f.y - horiz + 0.03 * k, ank0.z))
    return dict(d_hips=d_hips, off=off, ankles=ankles, pitches=pitches, kneel=kneel, front=front, knee=K, hz=hz)


# ---------------------------------------------------------------------------
# 逐帧姿态
# ---------------------------------------------------------------------------

def _hems(pose: dict, front: float, back: float, side_bias: dict | None = None) -> None:
    for n, sg in (("hem.F.L", "L"), ("hem.F.R", "R"), ("hem.B.L", "L"), ("hem.B.R", "R")):
        if n in pose:
            amt = front if ".F." in n else back
            if side_bias and ".F." in n:
                amt *= side_bias.get(sg, 1.0)
            _apply(pose, n, qx(amt))


def pose_sit(rig, fk: FK, t: float, style: dict, geo: dict, props: dict) -> tuple:
    pose = _base_pose(rig, style)
    k = rig.body.spec.height / 1.75
    breath = 0.5 - 0.5 * math.cos(TAU * t)
    lean = style.get("sit_lean", 0.0)
    d_hips = geo["d_hips"]
    pose["hips"] = d_hips
    off = geo["off"] + Vector((0.0, 0.0, 0.002 * breath))
    _apply(pose, "spine", qx(0.08 + lean * 0.5))
    _apply(pose, "chest", qx(0.05 + lean * 0.5 - 0.03 * breath) @ qy(0.01 * math.sin(TAU * t)))
    _apply(pose, "neck", qx(0.04 + 0.03 * math.sin(TAU * t + 0.5)))
    _apply(pose, "head", qz(0.12 * math.sin(TAU * t + 0.3)) @ qx(0.03 * math.sin(TAU * 2 * t)))
    for s in ("L", "R"):
        _apply(pose, f"shoulder.{s}", qx(-0.015 * breath))
        pose.update(rig.leg_ik(s, d_hips, off, geo["ankles"][s], 0.0))
    D, P = fk.solve(pose, off)
    carry = [s for s in ("L", "R") if props.get(s, {}).get("kind") == "carry"]
    for s, sg in (("L", 1), ("R", -1)):
        hip, knee = P[f"thigh.{s}"], P[f"shin.{s}"]
        prop = props.get(s)
        if prop and prop["kind"] == "staff":
            tgt = Vector((sg * 0.34 * k, knee.y + 0.12 * k, 0.004))
            arm_ik(fk, pose, off, s, _held(rig, prop, s, tgt), Vector((sg, 0.3, -1.0)), Quaternion())
        elif prop and prop["kind"] == "hang":
            tgt = Vector((sg * 0.36 * k, knee.y + 0.02, 0.012))
            arm_ik(fk, pose, off, s, _held(rig, prop, s, tgt), Vector((sg, 0.2, -1.0)), Quaternion())
        elif carry:
            src = props[carry[0]]
            lap = Vector((0.0, hip.lerp(knee, 0.6).y, geo["hz"] + 0.1 * k + 0.012))
            delta = lap - src["anchor"]
            arm_ik(fk, pose, off, s, rig.head[f"hand.{s}"] + delta, Vector((sg, 0.4, -0.6)), Quaternion())
        else:
            p = hip.lerp(knee, 0.66) + Vector((sg * 0.02 * k, 0.0, 0.1 * k + 0.012))
            d = (knee - hip).normalized() + Vector((0.0, 0.0, -0.45))
            arm_ik(fk, pose, off, s, p, Vector((sg, 0.7, -0.3)),
                   _hand_frame(rig, s, d, Vector((0.0, 0.0, -1.0))))
    _hems(pose, -1.1, 0.15)
    _extras(pose, rig, t, style, 0.1)
    return pose, off


def pose_work_stand(rig, fk: FK, t: float, style: dict, geo: dict, props: dict) -> tuple:
    """站立劳作：上身前倾俯看台面（高 work_bench_z×身高系数），双手交替做精确的小幅调校动作。"""
    pose = _base_pose(rig, style)
    k = rig.body.spec.height / 1.75
    w2 = TAU * 2 * t
    d_hips = geo["d_hips"] @ qy(0.01 * math.sin(TAU * t))
    pose["hips"] = d_hips
    off = geo["off"] + Vector((0.004 * k * math.sin(TAU * t), 0.0, 0.0))
    _apply(pose, "spine", qx(0.12) @ qz(0.03 * math.sin(TAU * t)))
    _apply(pose, "chest", qx(0.1 + 0.015 * math.sin(w2)))
    _apply(pose, "neck", qx(0.1))
    _apply(pose, "head", qx(0.24) @ qz(0.06 * math.sin(TAU * t + 0.4)))
    for s in ("L", "R"):
        pose.update(rig.leg_ik(s, d_hips, off, geo["ankles"][s], 0.0))
    D, P = fk.solve(pose, off)
    center = Vector((0.0, P["chest"].y - 0.36 * k, style.get("work_bench_z", 0.98) * k))
    for i, (s, sg) in enumerate((("L", 1), ("R", -1))):
        prop = props.get(s)
        if prop and prop["kind"] in ("staff", "hang"):
            tgt = Vector((sg * 0.34 * k, rig.head[f"foot.{s}"].y - 0.1 * k, 0.004 if prop["kind"] == "staff" else 0.03))
            arm_ik(fk, pose, off, s, _held(rig, prop, s, tgt), Vector((sg, 0.3, -1.0)), Quaternion())
            continue
        ph = w2 + math.pi * i
        p = center + Vector((sg * 0.11 * k + 0.025 * k * math.sin(ph), 0.02 * k * math.cos(ph),
                             0.02 * k * max(0.0, math.sin(ph)) ** 2))
        arm_ik(fk, pose, off, s, p, Vector((sg * 0.8, 0.6, -0.2)),
               _hand_frame(rig, s, Vector((0.0, -0.6, -0.8)), Vector((-sg * 0.3, 0.2, -0.9))))
    _extras(pose, rig, t, style, 0.15)
    return pose, off


def pose_work(rig, fk: FK, t: float, style: dict, geo: dict, props: dict) -> tuple:
    if geo.get("mode") == "stand":
        return pose_work_stand(rig, fk, t, style, geo, props)
    pose = _base_pose(rig, style)
    k = rig.body.spec.height / 1.75
    kneel, front = geo["kneel"], geo["front"]
    w2 = TAU * 2 * t
    d_hips = geo["d_hips"] @ qx(0.015 * math.sin(w2))
    pose["hips"] = d_hips
    off = geo["off"] + Vector((0.0, -0.008 * k * math.sin(w2), -0.006 * k * (0.5 - 0.5 * math.cos(w2))))
    bend = style.get("work_bend", 1.0)
    _apply(pose, "spine", qx(0.3 * bend) @ qz(0.04 * math.sin(TAU * t)))
    _apply(pose, "chest", qx(0.22 * bend + 0.02 * math.sin(w2)))
    _apply(pose, "neck", qx(0.12))
    _apply(pose, "head", qx(0.22) @ qz(0.1 * math.sin(TAU * t + 0.4)))
    for s in ("L", "R"):
        fp, tp = geo["pitches"][s]
        pose.update(rig.leg_ik(s, d_hips, off, geo["ankles"][s], fp, tp))
    D, P = fk.solve(pose, off)
    hip_y = (P["thigh.L"].y + P["thigh.R"].y) / 2
    hand_z = style.get("work_hand_z", 0.26) * k
    center = Vector((-0.07 * k if kneel == "R" else 0.07 * k, hip_y - 0.56 * k, hand_z))
    carry = [s for s in ("L", "R") if props.get(s, {}).get("kind") == "carry"]
    for i, (s, sg) in enumerate((("L", 1), ("R", -1))):
        prop = props.get(s)
        ph = w2 + math.pi * i
        if prop and prop["kind"] == "staff":
            tgt = Vector((sg * 0.4 * k, hip_y - 0.22 * k, 0.004))
            arm_ik(fk, pose, off, s, _held(rig, prop, s, tgt), Vector((sg, 0.2, -1.0)), Quaternion())
        elif prop and prop["kind"] == "hang":
            tgt = Vector((sg * 0.42 * k, hip_y - 0.18 * k, 0.012))
            arm_ik(fk, pose, off, s, _held(rig, prop, s, tgt), Vector((sg, 0.3, -1.0)), Quaternion())
        elif carry:
            src = props[carry[0]]
            ground = Vector((center.x, center.y + 0.04 * k, 0.006 + 0.012 * max(0.0, math.sin(w2)) ** 2))
            delta = ground - src["anchor"]
            arm_ik(fk, pose, off, s, rig.head[f"hand.{s}"] + delta, Vector((sg, 0.5, 0.2)), Quaternion())
        else:
            p = center + Vector((sg * 0.1 * k + 0.035 * k * math.sin(ph), 0.03 * k * math.cos(ph),
                                 0.045 * k * max(0.0, math.sin(ph)) ** 2))
            d = Vector((0.0, -0.45, -0.9))
            arm_ik(fk, pose, off, s, p, Vector((sg * 0.8, 0.6, 0.25)),
                   _hand_frame(rig, s, d, Vector((-sg * 0.15, 0.9, -0.45))))
    _hems(pose, -0.55, 0.2, {front: 1.5, kneel: 0.5})
    _extras(pose, rig, t, style, 0.15)
    return pose, off


def build_rest_actions(rig, style: dict, clips: tuple, props: dict, write) -> dict:
    fk = FK(rig)
    out, meta = {}, {}
    if "work" in clips:
        geo = work_setup(rig, style)
        n = int(round(style.get("work_period", WORK_PERIOD) * FPS))
        write(rig, "work", [pose_work(rig, fk, f / n, style, geo, props) for f in range(n + 1)])
        out["work"] = n / FPS
        meta["work"] = ({"mode": "stand", "hipHeight": round(geo["hz"], 3)} if geo.get("mode") == "stand"
                        else {"kneelSide": geo["kneel"], "hipHeight": round(geo["hz"], 3)})
    if "sit" in clips:
        geo = sit_setup(rig, style)
        n = int(round(SIT_PERIOD * FPS))
        write(rig, "sit", [pose_sit(rig, fk, f / n, style, geo, props) for f in range(n + 1)])
        out["sit"] = n / FPS
        meta["sit"] = {"seatHeightMeters": SEAT_Z, "seatBehindOriginMeters": SEAT_BACK}
    return {"durations": out, "meta": meta}
