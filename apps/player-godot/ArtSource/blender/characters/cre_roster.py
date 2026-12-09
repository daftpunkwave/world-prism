"""外域生物原型名册：把各生物模块的建模、骨架、动画与挂点组装成 build_creatures 的构建条目。

核心职责：定义 Creature 条目结构与 ROSTER 列表（crowd-fauna-beast-a/b、crowd-flora-grub-a、crowd-alien-drone-a），
          给出显示名、物种、kind/locomotion、面数与骨数预算、支撑脚骨（滑步检查）与 model.json 附加字段。
交互契约：Creature.assemble(builder, rng) 在 A 空间建模并返回 info；layout() 返回已映射骨架；animate(arm)
          返回 {"durations", "walk_speed", "checks"}；sockets(info) 返回 {挂点名: (骨, A 空间位置)}。
约束与禁忌：条目 id 即引擎群众原型 id（crowd/<id>/<id>.glb）；预算按任务书（beast-a 11000/40 骨、beast-b 9000、
          grub 6000、drone 4500）；不在此处写任何几何。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mathutils import Vector

import cre_beast_anim
import cre_beast_body
import cre_beast_coat
import cre_beast_gear
import cre_drone_anim
import cre_drone_body
import cre_grub_anim
import cre_grub_body
import cre_grub_rig
from cre_beast_rig import J, PAL_A, PAL_B, BeastSpec, layout, leg_bone


@dataclass
class Creature:
    cid: str
    display: str
    faction: str
    species: str
    kind: str
    locomotion: str
    role: str
    budget: int
    max_bones: int
    assemble: object
    layout: object
    animate: object
    mapping: object = None
    sockets: object = None
    feet: list = field(default_factory=list)
    seed: int = 7
    notes: dict = field(default_factory=dict)


def _beast(spec: BeastSpec, budget: int) -> Creature:
    def assemble(b, rng):
        info = cre_beast_body.build_body(b, spec, rng)
        cre_beast_coat.build_coat(b, spec, rng)
        info.update(cre_beast_gear.build_gear(b, spec, rng))
        return info

    def sockets(info):
        out = {"socket.head": ("head", J["head"] + Vector((0, -0.12, 0.16))),
               "socket.lead": ("head" if not spec.loaded else "neck.1", info["lead"])}
        if spec.loaded:
            out["socket.back"] = ("pack", info["back"])
        return out

    feet = [leg_bone(fh, s, "hoof") for fh in ("F", "H") for s in ("L", "R")]
    notes = {"shoulderHeightMeters": round(spec.map(Vector((0, -0.62, 1.70))).z, 3), "loaded": spec.loaded,
             "breed": "xunyi-pack-beast", "strideMeters": round(spec.stride_m, 3),
             "gait": "4-beat lateral walk LH-LF-RH-RF, duty 0.65"}
    return Creature(spec.cid, spec.display, "巡裔", "fauna", "creature", "walk", "pack beast", budget, 40,
                    assemble, lambda: layout(spec), lambda arm: cre_beast_anim.build_actions(arm, spec), spec.map,
                    sockets, feet, spec.seed, notes)


def _grub() -> Creature:
    feet = [cre_grub_rig.leg_name(n, s, "low") for n in cre_grub_rig.LEG_SEGS for s in ("L", "R")]
    notes = {"bodyLengthMeters": round(cre_grub_rig.TAIL_TIP - cre_grub_rig.HEAD_TIP, 3),
             "gait": "crawl: peristaltic body wave tail->head + 6 leg pairs in a tail->head metachronal ripple, "
                     "duty 0.75, leg cycle 0.8 s",
             "glow": "gear slot = breathing pores only, teal-green tint (0.25, 0.85, 0.5)",
             "workClip": "protective half-ring curl (plates out, soft belly in) and slow uncurl"}
    return Creature("crowd-flora-grub-a", "根庭幼体", "根庭", "flora", "creature", "crawl", "juvenile", 6000, 40,
                    cre_grub_body.build_body, cre_grub_rig.layout, cre_grub_anim.build_actions, None,
                    lambda info: cre_grub_rig.socket_points(), feet, 31, notes)


def _drone() -> Creature:
    notes = {"hoverCenterMeters": cre_drone_anim.HOVER,
             "pivotNote": "root bone stays on the ground; the hull bone hovers at 1.8 m (bob +-6 cm in idle)",
             "glow": "gear slot cyan (0.21, 0.81, 1.0): duct intake rings, eye iris ring, joint caps, dorsal tick "
                     "lights, tool emitter, scan rays; all other gear faces are dark metal",
             "panelSeamPitchMeters": 0.15,
             "workClip": "descend to 1.5 m, unfold arm, tool tip ~0.4 m above ground, two scan pulses, fold, climb"}
    return Creature("crowd-alien-drone-a", "泊星者维护无人机", "泊星者", "alien", "drone", "hover", "maintenance drone",
                    4500, 40, cre_drone_body.build_body, cre_drone_body.layout, cre_drone_anim.build_actions, None,
                    lambda info: cre_drone_body.socket_points(), [], 41, notes)


BEAST_A = BeastSpec("crowd-fauna-beast-a", "巡裔驮兽（负重）", palette=PAL_A, seed=11)
BEAST_B = BeastSpec("crowd-fauna-beast-b", "巡裔驮兽（幼兽）", k=0.82, legf=1.07, wf=0.94, loaded=False, coat_len=0.72,
                    horn=0.35, ear=1.12, head=1.06, period=0.95, palette=PAL_B, seed=23)

ROSTER = [_beast(BEAST_A, 11000), _beast(BEAST_B, 9000), _grub(), _drone()]
