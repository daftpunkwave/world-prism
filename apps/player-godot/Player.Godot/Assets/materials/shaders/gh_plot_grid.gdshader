// 核心职责：灰港城弧形地块叠加层——沿环街弯曲的街区边界与界桩角标、极坐标参考格（弧向 × 径向，8 米）、现有建筑与本地规划的占地、
//          摆放预览的占地足迹（含 0.6 米退让圈）与吸附到的街边高亮。
// 交互契约：挂在与地块同形的弧形网格上：UV.x 沿弧（0 负角侧 → 1 正角侧）、UV.y 沿径向（0 内弧 → 1 外弧）；extent 为中线弧长与进深（米）；
//          rects/rect_dims 为占地有向矩形（中心 XZ、cos/sin 偏航；半宽、半深、是否本地规划），hover_* 为预览足迹（dims.z 可建、dims.w 启用）；
//          snapped_edge 为吸附到的边（0 内弧、1 外弧、2 负角侧、3 正角侧，−1 无）；strength 控制整体显隐，fill 为地图模式整块底色。
// 约束与禁忌：只做表现，不写深度、不投影；不表达任何授权结果，冲突色只反映本地占地与边界检查；夜里由 gh_night 压暗线条。
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

global uniform float gh_night;

const int MAX_RECTS = 24;

uniform vec2 cells = vec2(8.0, 5.0);
uniform vec2 extent = vec2(64.0, 40.0);
uniform vec4 owner_color : source_color = vec4(0.74, 0.8, 0.84, 1.0);
uniform float strength = 0.4;
uniform float fill = 0.0;
uniform int rect_count = 0;
uniform vec4 rects[MAX_RECTS];
uniform vec4 rect_dims[MAX_RECTS];
uniform vec4 hover_rect = vec4(0.0);
uniform vec4 hover_dims = vec4(0.0);
uniform int snapped_edge = -1;
uniform vec4 ok_color : source_color = vec4(0.45, 0.92, 1.0, 1.0);
uniform vec4 bad_color : source_color = vec4(1.0, 0.36, 0.26, 1.0);
uniform vec4 plan_color : source_color = vec4(0.95, 0.68, 0.32, 1.0);

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// 有向矩形的有符号距离（米，内部为负）：r = (cx, cz, cos, sin)，h = (半宽, 半深)；AxisX = (cos, −sin)，AxisZ = (sin, cos)。
float rect_sdf(vec2 p, vec4 r, vec2 h) {
	vec2 d = p - r.xy;
	vec2 local = vec2(dot(d, vec2(r.z, -r.w)), dot(d, vec2(r.w, r.z)));
	vec2 q = abs(local) - h;
	return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
}

float line(float distance, float width) {
	float aa = max(fwidth(distance), 1e-4);
	return 1.0 - smoothstep(width - aa, width + aa, abs(distance));
}

void fragment() {
	vec2 p = world_pos.xz;
	// 到四条边的距离（米）：弧向按中线弧长近似。
	vec4 edges = vec4(UV.y * extent.y, (1.0 - UV.y) * extent.y, UV.x * extent.x, (1.0 - UV.x) * extent.x);
	float edge = min(min(edges.x, edges.y), min(edges.z, edges.w));
	float line_fade = mix(1.0, 0.6, gh_night);

	// 极坐标参考格：很淡，只在规划时提供尺度感。
	vec2 g = UV * cells;
	vec2 f = abs(fract(g + 0.5) - 0.5);
	vec2 w = fwidth(g);
	float grid = max(1.0 - smoothstep(0.0, w.x * 1.2, f.x), 1.0 - smoothstep(0.0, w.y * 1.2, f.y));

	vec3 color = owner_color.rgb;
	float alpha = grid * 0.22 * line_fade;
	// 边界：0.35 米亮线 + 内侧 2 米的渐隐带；四角加粗界桩。
	alpha += line(edge, 0.35) * 0.95 * line_fade;
	alpha += (1.0 - smoothstep(0.0, 2.0, edge)) * 0.12;
	float corner = step(max(min(edges.x, edges.y), min(edges.z, edges.w)), 3.2) * step(edge, 0.8);
	alpha += corner;
	alpha += fill;

	// 吸附到的街边：可建色的亮带。
	if (snapped_edge >= 0) {
		float snapped = snapped_edge == 0 ? edges.x : snapped_edge == 1 ? edges.y : snapped_edge == 2 ? edges.z : edges.w;
		float glow = 1.0 - smoothstep(0.0, 1.6, snapped);
		color = mix(color, ok_color.rgb, glow);
		alpha = max(alpha, glow * 0.9);
	}

	// 现有建筑与本地规划的占地：现有为暗色斜纹，规划为琥珀斜纹；都有清晰轮廓。
	float hatch = step(0.55, fract((p.x + p.y) * 0.45));
	for (int i = 0; i < MAX_RECTS; i++) {
		if (i >= rect_count) break;
		float sd = rect_sdf(p, rects[i], rect_dims[i].xy);
		if (sd > 1.0) continue;
		bool planned = rect_dims[i].z > 0.5;
		vec3 tone = planned ? plan_color.rgb : vec3(0.12, 0.13, 0.15);
		float inside = 1.0 - smoothstep(-0.05, 0.05, sd);
		color = mix(color, tone, inside * (planned ? 0.75 : 0.55));
		alpha = max(alpha, inside * (0.18 + hatch * (planned ? 0.4 : 0.28)));
		float outline = line(sd, 0.12);
		color = mix(color, planned ? plan_color.rgb : owner_color.rgb, outline);
		alpha = max(alpha, outline * 0.85);
	}

	// 摆放预览：占地填色、亮轮廓与 0.6 米退让圈。
	if (hover_dims.w > 0.5) {
		float sd = rect_sdf(p, hover_rect, hover_dims.xy);
		vec3 accent = mix(bad_color.rgb, ok_color.rgb, hover_dims.z);
		float inside = 1.0 - smoothstep(-0.05, 0.05, sd);
		float outline = line(sd, 0.18);
		float clearance = (1.0 - smoothstep(0.0, 0.6, sd)) * step(0.0, sd);
		color = mix(color, accent, max(inside, max(outline, clearance)));
		alpha = max(alpha, max(inside * (0.32 + 0.12 * hatch), max(outline, clearance * 0.25)));
	}

	ALBEDO = color;
	ALPHA = clamp(alpha, 0.0, 1.0) * strength;
}
