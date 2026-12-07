"""具名角色 UI 头像（Player.Godot/Assets/ui/portraits/<id>.png）的可复现渲染。

核心职责：把导出的角色 GLB 重新导入空场景，停在 idle 首帧，用顶点色 Tint（RGB × 遮蔽 A）重建材质（装备槽按
          引擎规则给冷青 / 菌光轻微自发光），以固定的正面偏右 9.5° 正交头肩构图、左前上主光 + 右后轮廓光 +
          暖灰环境光、Standard 色调、透明背景渲染 256×256 PNG（参数按旧头像拟合：alpha IoU≈0.95）。
交互契约：模块函数 `render_portraits(ids, out_dir)` 供 build_characters.py `--portraits` 调用；也可独立运行：
          `blender -b --factory-startup -P chr_portrait.py [-- id1 id2 ... --out DIR]`（不给 id 渲染全部 15 名具名角色，
          不给 --out 写入 Player.Godot/Assets/ui/portraits）。构图以“头部骨链顶点”的最高点为基准（帽子、叶冠、
          长耳计入，高举的手杖不计入），叶冠/长耳高出头顶时整体下移。
约束与禁忌：只读 GLB，不改资产；文件名固定 <id>.png、尺寸固定 256×256；渲染前清空场景（会丢弃当前场景内容）。
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
ASSETS = ROOT / "Player.Godot" / "Assets"
PORTRAITS = ASSETS / "ui" / "portraits"
NAMED = ("wenzhao", "yinuo", "wenyuan", "taoan", "muzhi", "luchen", "ahe", "qilu", "cenyan", "linwu", "tangzhen",
         "qiaoshu", "zhuifeng", "qingzhi", "luo")
SIZE = 256
# 构图（按 15 张旧头像拟合）：正交宽度 = 包围盒顶高 / 3.5，目标点低于包围盒顶 0.336 个画幅，
# 相机侧移 / 抬高 / 距离，画面水平平移 shift（人物略偏右）
FRAME = dict(per_height=1 / 3.5, drop=0.34, side=0.25, lift=0.05, dist=1.5, shift=-0.035)
LIGHTS = (  # (名称, 自角色指向光源的方向, 强度, 颜色, 角直径°)
    ("key", (-0.62, -0.68, 0.55), 4.9, (1.0, 0.9, 0.78), 12.0),
    ("rim", (0.75, 0.55, 0.35), 2.4, (0.95, 0.96, 1.0), 6.0),
    ("fill", (0.5, -0.8, -0.1), 0.8, (0.95, 0.94, 0.95), 30.0),
)
WORLD = ((0.6, 0.56, 0.52), 0.8)
SLOT_ROUGH = {"skin": 0.6, "cloth": 0.92, "gear": 0.55, "hair": 0.75}


def _glb(cid: str) -> Path:
    return ASSETS / "characters" / cid / f"chr.{cid}.lod0.glb"


def _glow_kind(cid: str) -> str | None:
    if cid == "luo" or cid.startswith("crowd-alien"):
        return "cyan"
    if cid == "qingzhi" or cid.startswith("crowd-flora"):
        return "bio"
    return None


def _material(name: str, attr: str, slot: str, glow: str | None) -> bpy.types.Material:
    """顶点色材质：Base = Tint.rgb × (0.35 + 0.65·A)；装备槽按引擎同样的通道判定给自发光（白天强度）。"""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = attr
    ao = nt.nodes.new("ShaderNodeMath")
    ao.operation = "MULTIPLY_ADD"
    ao.inputs[1].default_value = 0.65
    ao.inputs[2].default_value = 0.35
    nt.links.new(col.outputs["Alpha"], ao.inputs[0])
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    nt.links.new(col.outputs["Color"], mul.inputs[0])
    nt.links.new(ao.outputs[0], mul.inputs["Scale"])
    nt.links.new(mul.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = SLOT_ROUGH.get(slot, 0.8)
    bsdf.inputs["Metallic"].default_value = 0.15 if slot == "gear" else 0.0
    if slot == "gear" and glow:
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(col.outputs["Color"], sep.inputs[0])
        mask = _glow_mask(nt, sep, glow)
        emit = nt.nodes.new("ShaderNodeVectorMath")
        emit.operation = "SCALE"
        emit.inputs[0].default_value = (0.45, 0.9, 1.0) if glow == "cyan" else (0.3, 1.0, 0.65)
        nt.links.new(mask, emit.inputs["Scale"])
        nt.links.new(emit.outputs[0], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.9 if glow == "cyan" else 0.7
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    return mat


def _smooth(nt, value, e0: float, e1: float):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    n.inputs["From Min"].default_value = e0
    n.inputs["From Max"].default_value = e1
    nt.links.new(value, n.inputs["Value"])
    return n.outputs[0]


def _mul(nt, a, b):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = "MULTIPLY"
    nt.links.new(a, n.inputs[0])
    nt.links.new(b, n.inputs[1])
    return n.outputs[0]


def _glow_mask(nt, sep, glow: str):
    r, g, b = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    if glow == "cyan":
        # 与 gh_character.gdshader 相同：B 高、G 较高、R 低
        return _mul(nt, _mul(nt, _smooth(nt, b, 0.85, 0.97), _smooth(nt, g, 0.6, 0.75)), _smooth(nt, r, 0.45, 0.3))
    bm = nt.nodes.new("ShaderNodeMath")
    bm.operation = "MULTIPLY"
    nt.links.new(b, bm.inputs[0])
    bm.inputs[1].default_value = 0.8
    mx = nt.nodes.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    nt.links.new(r, mx.inputs[0])
    nt.links.new(bm.outputs[0], mx.inputs[1])
    diff = nt.nodes.new("ShaderNodeMath")
    diff.operation = "SUBTRACT"
    nt.links.new(g, diff.inputs[0])
    nt.links.new(mx.outputs[0], diff.inputs[1])
    return _mul(nt, _smooth(nt, g, 0.55, 0.8), _smooth(nt, diff.outputs[0], 0.12, 0.3))


def _setup_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.fps = 30
    world = bpy.data.worlds.new("portrait")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*WORLD[0], 1.0)
    bg.inputs[1].default_value = WORLD[1]
    scene.world = world
    for name, direction, energy, color, angle in LIGHTS:
        data = bpy.data.lights.new(f"portrait.{name}", "SUN")
        data.energy = energy
        data.color = color
        data.angle = math.radians(angle)
        obj = bpy.data.objects.new(f"portrait.{name}", data)
        scene.collection.objects.link(obj)
        # 方向给的是“自角色指向光源”，太阳灯沿自身 -Z 照射
        obj.rotation_euler = Vector(direction).normalized().to_track_quat("Z", "Y").to_euler()
    return scene


def _import(cid: str):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(_glb(cid)))
    new = [o for o in bpy.data.objects if o not in before]
    mesh = next(o for o in new if o.type == "MESH" and o.data.color_attributes)
    glow = _glow_kind(cid)
    attr = mesh.data.color_attributes[0].name
    for i, m in enumerate(mesh.data.materials):
        slot = m.name.rsplit(".", 1)[-1]
        mesh.data.materials[i] = _material(f"portrait.{cid}.{slot}", attr, slot, glow)
    for o in new:
        if o.type == "MESH" and o is not mesh:
            o.hide_render = True  # 导入器生成的骨骼显示形状
        if o.type == "ARMATURE" and o.animation_data:
            ad = o.animation_data
            for tr in ad.nla_tracks:
                tr.mute = True
            ad.action = bpy.data.actions.get("idle") or ad.action
    return mesh


def _head_vertices(mesh) -> set:
    """权重以头部骨链（head / ear_* / leaf_*）为主的顶点：帽子、叶冠、长耳算头，高举的手杖不算。"""
    groups = {g.index for g in mesh.vertex_groups
              if g.name == "head" or g.name.startswith(("ear_", "leaf_"))}
    out = set()
    for v in mesh.data.vertices:
        if sum(g.weight for g in v.groups if g.group in groups) >= 0.5:
            out.add(v.index)
    return out


def _drop_raised_props(mesh, top: float, below: float = 0.5) -> int:
    """头像里去掉画幅内（头顶以下 below 米以上）的手持件（杖身、横档、灯笼等刚性绑在 hand.* 上的顶点），
    避免挤占 36–46 px 的小图标；
    只改导入的副本，不影响资产。返回删除的顶点数。"""
    import bmesh
    hands = {g.index for g in mesh.vertex_groups if g.name.startswith("hand.")}
    drop = set()
    for v in mesh.data.vertices:
        if (mesh.matrix_world @ v.co).z > top - below and \
                sum(g.weight for g in v.groups if g.group in hands) >= 0.9:
            drop.add(v.index)
    if drop:
        bm = bmesh.new()
        bm.from_mesh(mesh.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in drop], context="VERTS")
        bm.to_mesh(mesh.data)
        bm.free()
    return len(drop)


def _frame(mesh) -> bpy.types.Object:
    bpy.context.scene.frame_set(0)
    keep = _head_vertices(mesh)
    head_top = max((mesh.matrix_world @ mesh.data.vertices[i].co).z for i in keep) if keep else None
    if head_top is not None and _drop_raised_props(mesh, head_top):
        keep = _head_vertices(mesh)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(dg)
    me = ev.to_mesh()
    top = max((mesh.matrix_world @ v.co).z for v in me.vertices if not keep or v.index in keep)
    ev.to_mesh_clear()
    f = FRAME
    ortho = top * f["per_height"]
    target = Vector((0.0, 0.0, top - f["drop"] * ortho))
    cam_data = bpy.data.cameras.new("portrait")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho
    cam_data.shift_x = f["shift"]
    cam = bpy.data.objects.new("portrait", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = target + Vector((f["side"], -f["dist"], f["lift"]))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam


def render_portrait(cid: str, out: Path) -> Path:
    scene = _setup_scene()
    mesh = _import(cid)
    scene.camera = _frame(mesh)
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    return out


def render_portraits(ids, out_dir: Path | None = None) -> list:
    out_dir = out_dir or PORTRAITS
    return [render_portrait(cid, out_dir / f"{cid}.png") for cid in ids]


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_dir = None
    if "--out" in argv:
        i = argv.index("--out")
        out_dir = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    ids = [a for a in argv if not a.startswith("--")] or list(NAMED)
    unknown = [i for i in ids if not _glb(i).exists()]
    if unknown:
        raise SystemExit(f"no GLB for: {unknown}")
    for p in render_portraits(ids, out_dir):
        print("PORTRAIT", p)


if __name__ == "__main__":
    main()
