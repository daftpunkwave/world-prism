// 核心职责：界面“纸层”底板——在暖纸底色上生成纸纤维、细颗粒、大尺度云斑与边缘泛黄，可选一道三折信纸的横向折痕。
// 交互契约：挂在纸面底板 Panel 上；StyleBoxFlat 的底色即纸色，UV 由 StyleBoxFlat 提供（0..1 覆盖底板）；折痕强度由材质参数决定。
// 约束与禁忌：纹理全部程序生成，不读取任何贴图资源；只改变底板外观，纹理振幅保持在 ±4% 左右，不影响墨色文字的对比度。
shader_type canvas_item;

uniform float fiber_strength : hint_range(0.0, 0.2) = 0.05;
uniform float grain : hint_range(0.0, 0.1) = 0.02;
uniform float edge_age : hint_range(0.0, 1.0) = 0.55;
uniform float crease : hint_range(0.0, 1.0) = 0.0;
uniform vec3 aged_tint = vec3(0.92, 0.86, 0.76);

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

void fragment() {
	vec4 paper = COLOR;
	vec2 p = FRAGCOORD.xy;
	// 纤维：横向拉长的多层噪声，像压制纸浆的走向。
	float fibers = noise(p * vec2(0.035, 0.32)) * 0.55 + noise(p * vec2(0.11, 0.9)) * 0.3 + noise(p * vec2(0.4, 0.05)) * 0.15;
	vec3 color = paper.rgb * (1.0 + (fibers - 0.5) * fiber_strength);
	color += (hash(p) - 0.5) * grain;
	// 云斑：大尺度的轻微泛黄，避免整片纸色过于均匀。
	float cloud = noise(p * 0.0055);
	color = mix(color, color * aged_tint, cloud * 0.35);
	// 边缘泛黄：越靠近纸边越旧。
	vec2 uv = clamp(UV, 0.0, 1.0);
	float edge = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y));
	color = mix(color, color * aged_tint * 0.96, (1.0 - smoothstep(0.0, 0.1, edge)) * edge_age);
	// 三折信纸的折痕：上三分之一处一条暗线，下侧一道微亮。
	float line = exp(-pow((uv.y - 0.335) * 300.0, 2.0));
	float lift = exp(-pow((uv.y - 0.34) * 110.0, 2.0));
	color *= 1.0 - line * 0.08 * crease;
	color += vec3(lift * 0.022 * crease);
	COLOR = vec4(color, paper.a);
}
