"""巡裔岩洞聚居（fauna-cave-dwelling）：一座冻裂层理的天然岩丘，正面三处住人的岩洞。

核心职责：用层理岩体生成器铺出岩丘（西高东低、背坡与两侧逐层台阶降到地面，迎风的西端最厚最高）；正面三处凹槽洞：
          主洞（口宽 4.5 米、高 3.25 米、进深约 4.7 米）、东侧小洞（3×2.45 米）、西侧岩台上的上洞（2.5×2.35 米），
          洞底后壁为 hearth 槽（夜间透出火光）；主洞与上洞顶上各有一道劈穿岩层的烟缝（缝口卡石、缝底火光衬板）；
          洞口上一层外挑成岩檐并被烟熏黑；岩顶草皮斑块、峰顶石堆与经幡角冠杆；坡脚倒石堆与坠落巨石。
          洞口与营地装点（干砌挡风墙、弯枝门帘、皮棚门廊、长牙拱、梯与岩台小径、火塘、柴垛、粪饼、晾皮架、挂钉皮囊与
          结绳路标）见 frontier_hd_fauna_a_cave_parts。
交互契约：cave_dwelling() 返回 kit_hd.finish_hd 的 (对象 bld.fauna-cave-dwelling, 附件)；槽 rock / hide / bone（漂木与骨）/
          hearth（role=hearth）；挂点 socket.door.0..2、socket.fire.0、socket.smoke.0..1、socket.seat.0..3、socket.work.0..1。
          正面 −Y；背面（+Y）与两端逐级降到地面，可独立放置，也可把 +Y 背面顶进上升的坡里。
约束与禁忌：占地 ≤ 36×20 米、埋深 ≤ 2 米；随机数固定种子；无锯材、无钉、无金属；单文件 < 500 行。
"""

from __future__ import annotations

import math
import random

import dressing_kit as dk
import frontier_hd_fauna_a_cave_parts as parts
import frontier_hd_fauna_a_rock as rk
import frontier_hd_fauna_a_strata as st
import kit_hd as hd

KEY = "fauna-cave-dwelling"
ROCK = (0.52, 0.5, 0.47)
HIDE = (0.55, 0.42, 0.3)
BONE = (0.68, 0.62, 0.52)
EMBER = (0.34, 0.24, 0.17)

LEVELS = [-0.6, 0.9, 1.75, 2.45, 3.25, 4.1, 5.6, 6.15, 7.7, 8.25, 9.5, 10.4, 11.3, 12.1]
X_RANGE = (-16.4, 16.4)
RIDGE = [(-17.6, 8.8), (-16.4, 9.3), (-14.5, 10.0), (-11.5, 10.7), (-8.0, 10.0), (-4.5, 9.0), (-1.0, 8.3), (2.0, 7.0),
         (5.0, 5.8), (8.0, 5.0), (11.0, 3.6), (14.0, 2.3), (17.4, 0.8)]
FRONT_LOW = [(-17.6, -1.4), (-15.8, -2.9), (-14.2, -4.7), (-10.0, -5.05), (-6.8, -4.9), (-6.0, -4.05), (-5.3, -3.7),
             (-0.7, -3.7), (0.0, -3.95), (1.0, -3.2), (4.5, -3.0), (9.0, -2.8), (11.0, -2.2), (14.0, -1.2), (17.4, -0.2)]
FRONT_HIGH = [(-17.6, -0.9), (-15.5, -2.0), (-14.2, -3.0), (-6.6, -3.1), (-5.8, -3.6), (0.3, -3.6), (1.2, -2.9), (5.0, -2.7),
              (9.0, -2.3), (14.0, -1.0), (17.4, 0.0)]

MAIN = st.Notch(-3.0, 2.25, -0.1, -0.6, 3.25)
EAST = st.Notch(6.9, 1.5, 0.4, -0.6, 2.45)
UPPER = st.Notch(-11.05, 1.25, 0.0, 3.25, 5.6)
CLEFTS = [st.Cleft(-2.6, 0.5, 3.25, 4.2), st.Cleft(-11.15, 0.42, 5.6, 3.4), st.Cleft(12.2, 0.32, -0.6),
          st.Cleft(-15.1, 0.28, 1.75, 5.0)]


def _table(table, x: float) -> float:
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def _brow(y: float, brow: float, x: float, x0: float, x1: float, w: float = 0.7) -> float:
    """在 x0..x1 段把前缘平滑推到 brow（外挑岩檐）。"""
    t = min(max((x - x0) / w, 0.0), 1.0) * min(max((x1 - x) / w, 0.0), 1.0)
    t = t * t * (3 - 2 * t)
    return y + (min(brow, y) - y) * t


def height(x: float, y: float) -> float:
    """岩丘顶面：西高东低的脊线 × 背坡衰减 + 低频起伏。"""
    w = _table(RIDGE, x)
    b = 1.0 if y <= 1.5 else max(0.0, 1.0 - ((y - 1.5) / 8.1) ** 1.35)
    h = w * b
    # 脊上的托尔石垛与鞍部：让 60 米外的剪影有几处起伏，而不是一条平脊。
    for xc, yc, amp, sx, sy in ((-11.2, 1.0, 1.9, 2.6, 3.2), (-3.6, 2.2, 1.3, 2.2, 2.6), (4.2, 1.4, 1.1, 2.0, 2.4),
                                (-7.3, 1.5, -1.2, 1.4, 4.0), (0.6, 1.5, -1.0, 1.3, 4.0), (8.5, 1.0, -0.6, 1.5, 3.0)):
        h += amp * math.exp(-((x - xc) / sx) ** 2 - ((y - yc) / sy) ** 2) * min(1.0, h / 3.0)
    n = 0.55 * math.sin(0.62 * x + 0.4 * y + 1.3) * math.cos(0.47 * y - 0.21 * x) + 0.3 * math.sin(1.3 * x - 0.9 * y)
    return h + n * min(1.0, h / 2.0)


def front(k: int, x: float) -> float:
    """第 k 层前缘：下四层沿 FRONT_LOW（西段外凸成岩台），其上沿 FRONT_HIGH 逐层后收；各洞顶上一层外挑成岩檐。"""
    noise = 0.16 * math.sin(1.3 * x + 2.1 * k) + 0.08 * math.sin(3.7 * x + k)
    if k <= 3:
        y = _table(FRONT_LOW, x)
        if k == 3:
            y = _brow(y, -3.4, x, 4.9, 8.9)
        return y + noise
    y = _table(FRONT_HIGH, x) + 0.16 * max(0, k - 4)
    if k == 4:
        y = _brow(y, -4.35, x, -6.4, 0.6)
    if k == 6:
        y = _brow(y, -3.75, x, -12.9, -9.2)
    return y + noise


def skirt(x: float, y: float) -> float:
    """背坡与两端的冻土碎石坡：埋住下半截岩层台阶，让岩丘像从山坡里拱出来；前崖 5 米内为零（不进洞、不挡崖）。"""
    yf = _table(FRONT_LOW, x)
    t = min(max((y - yf - 5.0) / 3.0, 0.0), 1.0)
    t = t * t * (3 - 2 * t)
    ex = min(max((17.9 - abs(x)) / 2.4, 0.0), 1.0)
    ey = min(max((9.9 - y) / 2.2, 0.0), 1.0)
    s = (0.72 * height(x, y) - 0.25) * t * ex ** 0.8 * ey ** 0.8
    if s > 0:
        s += 0.2 * math.sin(1.7 * x + 0.3 * y) * math.sin(1.3 * y - 0.5 * x) * min(1.0, s)
    return max(s, 0.0) - 0.3


def turf_tops(p, slot: str, rng: random.Random, runs, count: int, min_layer: int):
    """岩顶草皮：在未被上层覆盖的岩面随机点上贴低矮草垫。"""
    tops = [r for r in runs if r.layer >= min_layer]
    placed, tries = 0, 0
    while placed < count and tries < count * 20 and tops:
        tries += 1
        r = rng.choice(tops)
        x = rng.uniform(r.xs[0] + 0.6, r.xs[-1] - 0.6)
        span = r.span(x)
        if span is None or span[1] - span[0] < 1.6:
            continue
        y = rng.uniform(span[0] + 0.7, span[1] - 0.7)
        if st.top_at(runs, x, y) > r.z1 + 0.01:
            continue
        rk.turf(p, slot, rng, (x, y, r.z1 - 0.05), rng.uniform(0.6, 1.3), rng.uniform(0.45, 0.9), rng.uniform(0.12, 0.22),
                rng.uniform(0, math.pi))
        placed += 1


def cave_dwelling():
    rock, hide, bone, glow = hd.materials(
        KEY, ("rock", "env.grayharbor.rock", ROCK, 3.5), ("hide", "trim.fabric.leather", HIDE, 1.2),
        ("bone", "trim.nature.bark", BONE, 1.0), ("hearth", "env.grayharbor.rock", EMBER, 2.0, None, {"role": "hearth"}))
    p = hd.new_piece(f"bld.{KEY}", [rock, hide, bone, glow])
    rng = random.Random(9101)
    runs = st.strata(p, rock, glow, rng, LEVELS, X_RANGE, front, height, 9.7, [MAIN, EAST, UPPER], CLEFTS, erosion=1.7)
    # 上洞是一整层厚岩里的方口：两上角各塞一块斜卡的落石，抹成拱口。
    mouth = st.front_at(runs, UPPER.xc, 4.5, -3.1)
    for side in (-1, 1):
        rk.rock_block(p, (UPPER.xc + side * (UPPER.hw - 0.3), mouth + 0.45, 5.3), (0.9, 0.9, 0.75), rock, rng,
                      pitch=-side * 0.7, rounding=(0.2, 0.45))
    # 岩顶的风化孤石（托尔式叠石），给 60 米外的剪影加几处起伏。
    for x, y, s in ((-12.0, 3.0, 1.0), (-12.9, -0.2, 0.75), (-3.3, 3.0, 0.9), (4.5, 2.0, 0.8), (-5.2, 5.0, 0.7)):
        z = st.top_at(runs, x, y, 0.0)
        if z < 2.0:
            continue
        rk.rock_block(p, (x, y, z + 0.55 * s), (2.6 * s, 2.0 * s, 1.35 * s), rock, rng, yaw=rng.uniform(0, 3.1),
                      pitch=rng.uniform(-0.08, 0.08), roll=rng.uniform(-0.08, 0.08), rounding=(0.35, 0.62), top_round=1.2,
                      taper=0.12)
    # 烟缝：缝口卡石封住前沿，缝底火光衬板（自岩顶俯看透出火光）。
    for c, zc, y0 in ((CLEFTS[0], 3.75, -3.6), (CLEFTS[1], 6.1, -3.0)):
        yf = st.front_at(runs, c.x - 0.6, zc, y0)
        rk.rock_block(p, (c.x, yf + 0.55, zc + 0.15), (c.gap + 0.5, 1.0, 0.85), rock, rng, yaw=0.1, detail=True,
                      rounding=(0.25, 0.5))
        rk.rock_block(p, (c.x, yf + 2.2, zc - 0.25), (c.gap + 0.1, 1.8, 0.5), glow, rng, detail=False)
        cy = yf + 2.4
        ztop = max(st.top_at(runs, c.x - c.gap / 2 - 0.4, cy), st.top_at(runs, c.x + c.gap / 2 + 0.4, cy))
        p.socket(f"socket.smoke.{CLEFTS.index(c)}", (c.x, cy, ztop))
        p.soot_points.append((c.x, cy, ztop - 0.3))
    for x, y, z in ((-3.0, -3.9, 3.6), (-3.0, -4.5, 4.8), (6.9, -3.1, 2.8), (-11.0, -3.4, 6.0)):
        p.soot_points.append((x, y, z))
    turf_tops(p, hide, rng, runs, 9, 5)
    summit = (-10.4, 1.6)
    parts.summit_marker(p, rock, hide, bone, rng, (summit[0], summit[1], st.top_at(runs, *summit, 9.0) - 0.12))
    dk.heightfield(p, -17.9, 17.9, -1.0, 9.9, 60, 18, skirt, lambda c: rock, base=-0.6)
    # 坠落巨石与倒石堆。
    for x, y, s in ((-15.4, -4.8, 1.5), (-13.4, -6.4, 1.1), (12.6, -3.4, 1.3), (15.3, -2.0, 1.0), (-16.9, 2.5, 1.2),
                    (-16.8, -1.6, 0.9), (-16.6, 5.6, 1.0), (9.4, 4.6, 1.1), (16.2, 1.6, 0.9), (-6.0, 7.6, 1.2)):
        rk.rock_block(p, (x, y, max(0.0, skirt(x, y)) + s * 0.28), (s * 1.4, s * 1.05, s * 0.85), rock, rng,
                      yaw=rng.uniform(0, 3.1),
                      pitch=rng.uniform(-0.35, 0.35), roll=rng.uniform(-0.3, 0.3), detail=True, rounding=(0.12, 0.5),
                      taper=0.15)
    st.scree(p, rock, rng, runs, lambda x, y: parts.keep_clear(x, y) and skirt(x, y) < -0.25, density=1.7, big=0.12)
    parts.main_mouth(p, rock, hide, bone, glow, rng, runs)
    parts.east_mouth(p, rock, hide, bone, glow, rng, runs)
    parts.upper_mouth(p, rock, hide, bone, glow, rng, runs)
    parts.yard(p, rock, hide, bone, glow, rng)
    return hd.finish_hd(p, ground_z=0.0, rust_height=1.2)
