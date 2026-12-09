"""共享人形骨架模板、几何蒙皮权重与挂点。

核心职责：按 Body 关节点生成统一命名的骨架（根/髋/脊柱/胸/颈/头、锁骨/上臂/前臂/手、大腿/小腿/脚/脚趾、
          4 根衣摆骨，可追加物种骨），按部件区域元组计算顶点权重，并创建绑定到骨骼的 socket 空物体。
交互契约：区域元组 ("body"[,下摆随腿系数[,裆下过渡收紧 0..1]]) ("arm",S) ("leg",S) ("head",) ("neck",) ("bone",名)
          ("mix",{骨:权}) ("chain",点,骨,混合)；
          `compute_weights(body, builder, extras)` 返回逐顶点 {骨名: 权重}，每顶点最多 4 个影响并归一化。
约束与禁忌：所有角色骨名一致以共享动画；权重由部件归属的骨链投影决定，不使用热扩散自动权重，
          以免多壳体装配件在双腿之间串权或求解失败；骨架变换保持单位缩放。
"""

from __future__ import annotations

import bpy
from mathutils import Matrix, Vector

from chr_mesh import clamp, smoothstep

HEM_BONES = ("hem.F.L", "hem.F.R", "hem.B.L", "hem.B.R")


def bone_layout(body, hem_z: float | None = None, extras: list | None = None) -> list:
    j = body.joints
    k = body.spec.height / 1.75
    out = [
        ("root", Vector((0, 0, 0)), Vector((0, 0, 0.12 * k)), None),
        ("hips", j["pelvis"], j["spine"], "root"),
        ("spine", j["spine"], j["chest"], "hips"),
        ("chest", j["chest"], j["neck"], "spine"),
        ("neck", j["neck"], j["head"], "chest"),
        ("head", j["head"], j["crown"], "neck"),
    ]
    for s in ("L", "R"):
        out += [
            (f"shoulder.{s}", j[f"clav.{s}"], j[f"shoulder.{s}"], "chest"),
            (f"upper_arm.{s}", j[f"shoulder.{s}"], j[f"elbow.{s}"], f"shoulder.{s}"),
            (f"forearm.{s}", j[f"elbow.{s}"], j[f"wrist.{s}"], f"upper_arm.{s}"),
            (f"hand.{s}", j[f"wrist.{s}"], j[f"hand_end.{s}"], f"forearm.{s}"),
            (f"thigh.{s}", j[f"hip.{s}"], j[f"knee.{s}"], "hips"),
            (f"shin.{s}", j[f"knee.{s}"], j[f"ankle.{s}"], f"thigh.{s}"),
            (f"foot.{s}", j[f"ankle.{s}"], j[f"ball.{s}"], f"shin.{s}"),
            (f"toe.{s}", j[f"ball.{s}"], j[f"toe.{s}"], f"foot.{s}"),
        ]
    hz = hem_z if hem_z is not None else j["knee.L"].z
    zc = body.z_crotch
    for name in HEM_BONES:
        sx = 1 if name.endswith(".L") else -1
        sy = -1 if ".F." in name else 1
        head = Vector((sx * 0.1 * k, sy * 0.1 * k, zc + 0.03))
        tail = Vector((sx * 0.12 * k, sy * 0.13 * k, min(hz + 0.02, zc - 0.08)))
        out.append((name, head, tail, "hips"))
    out += extras or []
    return out


def build_armature(name: str, layout: list) -> bpy.types.Object:
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for bname, head, tail, parent in layout:
        eb = arm.edit_bones.new(bname)
        eb.head, eb.tail = Vector(head), Vector(tail)
        direction = (eb.tail - eb.head).normalized()
        eb.align_roll(Vector((0, -1, 0)) if abs(direction.z) > 0.7 else Vector((0, 0, 1)))
        if parent:
            eb.parent = ebs[parent]
        eb.use_deform = bname != "root"
        ebs[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return obj


# ---------------------------------------------------------------------------
# 权重
# ---------------------------------------------------------------------------

def chain_weights(p: Vector, pts: list, bones: list, blends: list) -> dict:
    best_i, best_t, best_d = 0, 0.0, 1e9
    lengths = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = b - a
        L2 = max(1e-9, ab.length_squared)
        t = clamp((p - a).dot(ab) / L2)
        d = (p - (a + ab * t)).length
        lengths.append(L2 ** 0.5)
        if d < best_d - 1e-6:
            best_i, best_t, best_d = i, t, d
    cum = [0.0]
    for L in lengths:
        cum.append(cum[-1] + L)
    s = cum[best_i] + best_t * lengths[best_i]
    out = {}
    n = len(bones)
    for k in range(n):
        lo = 1.0 if k == 0 else smoothstep(cum[k] - blends[k - 1], cum[k] + blends[k - 1], s)
        hi = 1.0 if k == n - 1 else 1.0 - smoothstep(cum[k + 1] - blends[k], cum[k + 1] + blends[k], s)
        w = lo * hi
        if w > 1e-4:
            out[bones[k]] = out.get(bones[k], 0.0) + w
    return out


def _add(acc: dict, src: dict, f: float) -> None:
    for k, v in src.items():
        acc[k] = acc.get(k, 0.0) + v * f


class Weigher:
    def __init__(self, body):
        self.body = body
        j = body.joints
        self.k = body.spec.height / 1.75
        self.torso_pts = [j["pelvis"] - Vector((0, 0, 0.2)), j["pelvis"], j["spine"], j["chest"], j["neck"],
                          j["head"], j["crown"]]
        self.torso_bones = ["hips", "hips", "spine", "chest", "neck", "head"]
        self.chains = {}
        for s in ("L", "R"):
            self.chains[("arm", s)] = ([j[f"clav.{s}"], j[f"shoulder.{s}"], j[f"elbow.{s}"], j[f"wrist.{s}"],
                                        j[f"hand_end.{s}"] + (j[f"hand_end.{s}"] - j[f"wrist.{s}"]) * 0.5],
                                       [f"shoulder.{s}", f"upper_arm.{s}", f"forearm.{s}", f"hand.{s}"],
                                       [0.05, 0.045, 0.03])
            self.chains[("leg", s)] = ([j[f"hip.{s}"] + Vector((0, 0, 0.16)), j[f"hip.{s}"], j[f"knee.{s}"],
                                        j[f"ankle.{s}"], j[f"ball.{s}"], j[f"toe.{s}"] + Vector((0, -0.05, 0))],
                                       ["hips", f"thigh.{s}", f"shin.{s}", f"foot.{s}", f"toe.{s}"],
                                       [0.065, 0.05, 0.035, 0.022])

    def __call__(self, region, p: Vector) -> dict:
        kind = region[0]
        if kind == "bone":
            return {region[1]: 1.0}
        if kind == "mix":
            return dict(region[1])
        if kind in ("arm", "leg"):
            pts, bones, blends = self.chains[(kind, region[1])]
            return chain_weights(p, pts, bones, blends)
        if kind == "chain":
            return chain_weights(p, region[1], region[2], region[3])
        if kind == "head":
            j = self.body.joints
            return chain_weights(p, [j["neck"], j["head"], j["crown"]], ["neck", "head"], [0.025])
        if kind == "neck":
            j = self.body.joints
            return chain_weights(p, [j["chest"], j["neck"], j["head"], j["crown"]], ["chest", "neck", "head"],
                                 [0.03, 0.03])
        if kind == "body":
            return self._body(p, region[1] if len(region) > 1 else 1.0, region[2] if len(region) > 2 else 0.0)
        raise ValueError(region)

    def _body(self, p: Vector, skirt_follow: float, tight: float = 0.0) -> dict:
        """tight∈[0,1] 缩短裆下“髋→大腿”的过渡带（长袍坐下时后片随大腿压到腿下，而不是垂进坐面）。"""
        b, j, k = self.body, self.body.joints, self.k
        zc = b.z_crotch
        if p.z < zc + 0.05:
            s = smoothstep(zc + 0.05, zc - (0.24 - 0.17 * tight) * k, p.z)
            left = smoothstep(-0.07 * k, 0.07 * k, p.x)
            front = smoothstep(0.03, -0.03, p.y - 0.01)
            tf = 0.74 * skirt_follow
            out = {"hips": 1.0 - (tf + 0.13) * s}
            out["thigh.L"] = tf * s * left
            out["thigh.R"] = tf * s * (1 - left)
            out["hem.F.L"] = 0.13 * s * left * front
            out["hem.B.L"] = 0.13 * s * left * (1 - front)
            out["hem.F.R"] = 0.13 * s * (1 - left) * front
            out["hem.B.R"] = 0.13 * s * (1 - left) * (1 - front)
            return out
        base = chain_weights(p, self.torso_pts, self.torso_bones, [0.05, 0.06, 0.07, 0.03, 0.03])
        side = "L" if p.x > 0 else "R"
        sh = j[f"shoulder.{side}"]
        ax = abs(p.x)
        top = smoothstep(b.z_armpit - 0.07 * k, b.z_armpit + 0.01, p.z)
        a = 0.5 * smoothstep(0.06 * k, 0.15 * k, ax) * top
        c = 0.55 * smoothstep(abs(sh.x) - 0.06 * k, abs(sh.x) + 0.01, ax) * smoothstep(b.z_armpit - 0.1 * k, b.z_armpit,
                                                                                          p.z)
        rest = max(0.1, 1.0 - a - c)
        out = {}
        _add(out, base, rest)
        out[f"shoulder.{side}"] = out.get(f"shoulder.{side}", 0.0) + a
        out[f"upper_arm.{side}"] = out.get(f"upper_arm.{side}", 0.0) + c
        return out


def normalize(w: dict, limit: int = 4) -> dict:
    items = sorted(((v, k) for k, v in w.items() if v > 1e-4), reverse=True)[:limit]
    total = sum(v for v, _ in items) or 1.0
    return {k: v / total for v, k in items}


def compute_weights(body, builder) -> list:
    weigher = Weigher(body)
    return [normalize(weigher(r, p)) for r, p in zip(builder.region, builder.co)]


# ---------------------------------------------------------------------------
# 绑定与挂点
# ---------------------------------------------------------------------------

def bind(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> None:
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True


def add_socket(arm_obj: bpy.types.Object, name: str, bone: str, location: Vector) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "ARROWS"
    empty.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(empty)
    empty.parent = arm_obj
    empty.parent_type = "BONE"
    empty.parent_bone = bone
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones[bone]
    bone_tail_world = arm_obj.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    empty.matrix_parent_inverse = bone_tail_world.inverted()
    empty.matrix_basis = Matrix.Translation(location)
    return empty
