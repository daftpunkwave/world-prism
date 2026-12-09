// 核心职责：GH/RoadOverlay——道路路面与三种通行状态的表现：开放为压实的碎石车辙，受限为琥珀警示虚线，关闭为红色断续与叉号。
// 交互契约：UV.x 横跨路宽（路面 0–1，路肩在外），UV.y 沿路每 8 米一单位；顶点色 A 为路肩融合透明度。
//          实例参数 road_state（0 开放、1 受限、2 关闭）、faction_tint（控制方色）、highlight（悬停/选中）由场景 provider 写入。
// 约束与禁忌：状态只改线型与颜色，不改路宽；风险与行程不在路面上画数字。
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley;

global uniform float gh_snow_amount;
global uniform float gh_wetness;

uniform sampler2D gravel_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D gravel_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D mud_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D snow_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_texture : filter_linear_mipmap, repeat_enable;
instance uniform float road_state = 0.0;
instance uniform vec3 faction_tint : source_color = vec3(0.6, 0.6, 0.6);
instance uniform float highlight = 0.0;

varying vec3 world_position;
varying float shoulder_alpha;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	shoulder_alpha = COLOR.a;
}

void fragment() {
	vec2 road_uv = vec2(UV.x, UV.y * 8.0);
	vec2 tex_uv = vec2(UV.x * 1.5, UV.y * 2.6);
	float noise = texture(noise_texture, world_position.xz * 0.08).r;
	vec3 gravel = texture(gravel_albedo, tex_uv).rgb * vec3(0.72, 0.7, 0.66);
	vec3 mud = texture(mud_albedo, tex_uv * 0.8).rgb * vec3(0.62, 0.58, 0.52);
	// 两道车辙：路面中线两侧各一条湿暗带。
	float rut = smoothstep(0.1, 0.0, abs(abs(UV.x - 0.5) - 0.22)) * (0.7 + 0.3 * noise);
	vec3 albedo = mix(gravel, mud, clamp(rut + gh_wetness * 0.3, 0.0, 1.0));
	float rough = mix(0.82, 0.38, rut * (0.4 + gh_wetness));

	float snow = clamp(gh_snow_amount * 1.1 - rut * 0.9 + (noise - 0.5) * 0.4, 0.0, 1.0);
	snow = smoothstep(0.3, 0.7, snow);
	albedo = mix(albedo, texture(snow_albedo, tex_uv).rgb * vec3(0.9, 0.92, 0.96), snow * 0.85);

	vec3 emission = vec3(0.0);
	float center = abs(UV.x - 0.5);
	if (road_state > 0.5 && road_state < 1.5) {
		// 受限：路两侧琥珀色虚线 + 控制方色的细边。
		float dash = step(0.5, fract(road_uv.y * 0.25));
		float edge = smoothstep(0.06, 0.0, abs(center - 0.44)) * dash;
		vec3 amber = vec3(0.95, 0.62, 0.2);
		albedo = mix(albedo, amber, edge);
		emission += amber * edge * 0.6;
		float side = smoothstep(0.03, 0.0, abs(center - 0.49));
		albedo = mix(albedo, faction_tint, side * 0.8);
	} else if (road_state > 1.5) {
		// 关闭：红色断续封条与间隔叉号。
		float block = step(0.6, fract(road_uv.y * 0.12));
		vec2 cell = vec2(UV.x - 0.5, fract(road_uv.y * 0.12) - 0.8);
		float cross_mark = smoothstep(0.035, 0.0, min(abs(cell.x - cell.y), abs(cell.x + cell.y))) * step(abs(cell.x), 0.18) * block;
		float band = smoothstep(0.08, 0.0, abs(center - 0.4)) * step(0.5, fract(road_uv.y * 0.5));
		vec3 red = vec3(0.86, 0.22, 0.16);
		albedo = mix(albedo, red, max(band, cross_mark));
		emission += red * max(band, cross_mark) * 0.9;
		albedo *= 0.85;
	}
	emission += vec3(0.95, 0.75, 0.42) * highlight * smoothstep(0.5, 0.0, center) * 0.35;

	ALBEDO = albedo;
	ROUGHNESS = rough;
	SPECULAR = 0.4;
	NORMAL_MAP = texture(gravel_normal, tex_uv).rgb;
	EMISSION = emission;
	// 路肩以抖动淡出融入地形，保持不透明渲染、无需排序。
	ALPHA = shoulder_alpha * (0.75 + 0.25 * noise);
	ALPHA_HASH_SCALE = 1.0;
}
