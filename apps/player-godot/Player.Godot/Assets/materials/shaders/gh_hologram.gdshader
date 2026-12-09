// 核心职责：规划预览的“全息蓝图”材质——半透明的建筑体积、菲涅尔亮边、沿高度滚动的扫描线与轻微闪烁，用于摆放幽灵与本地规划标记。
// 交互契约：作为 material_override 挂在规划幽灵的全部网格上；tint 决定可建（冷青）/冲突（灯笼红）/已规划（琥珀）的颜色。
// 约束与禁忌：只做表现，不写深度、不投影；亮度保持在雾中可读但不过曝，遵守“不用霓虹、不满屏发光”。
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back, shadows_disabled;

uniform vec4 tint : source_color = vec4(0.45, 0.92, 1.0, 1.0);
uniform float intensity = 0.55;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.2);
	float scan = smoothstep(0.85, 1.0, fract(world_pos.y * 1.4 - TIME * 0.6));
	float bands = 0.5 + 0.5 * sin(world_pos.y * 22.0);
	float flicker = 0.92 + 0.08 * sin(TIME * 13.0 + world_pos.x);
	float glow = (0.12 + 0.55 * fresnel + 0.35 * scan + 0.06 * bands) * flicker;
	ALBEDO = tint.rgb * glow * intensity;
	ALPHA = 1.0;
}
