// 核心职责：GH/Water——河道、水渠、水库与海湾：冷色深浅、双层流动法线、岸边泡沫、屏幕空间折射与浮冰。
// 交互契约：flow 为流动方向与速度（UV 空间）；ice_amount 由全局冷度推导；深度差取自深度纹理形成岸边浅色与泡沫。
// 约束与禁忌：水面只表现，不参与碰撞与可达性；不使用高饱和蓝。屏幕纹理不用 mipmap（带 mip 的屏幕拷贝要逐级高斯模糊，
//          目标机上约 6 毫秒）；折射的柔化改为四点采样。
shader_type spatial;
render_mode blend_mix, depth_draw_always, cull_back, diffuse_burley, specular_schlick_ggx;

global uniform float gh_snow_amount;
global uniform float gh_frost_amount;

uniform sampler2D normal_a : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_b : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D ice_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D screen_texture : hint_screen_texture, filter_linear;
uniform sampler2D depth_texture : hint_depth_texture, filter_nearest;
uniform vec3 shallow_color : source_color = vec3(0.22, 0.3, 0.32);
uniform vec3 deep_color : source_color = vec3(0.05, 0.085, 0.1);
uniform vec2 flow = vec2(0.0, 0.03);
uniform float world_uv_scale = 0.06;
uniform float depth_fade = 3.5;
uniform float ice_bias = 0.0;
// 岸边白沫强度：河、海有浪沫；根庭的地热环水是静水，几乎没有。
uniform float foam_strength = 1.0;

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = world_position.xz * world_uv_scale;
	vec3 n1 = texture(normal_a, p + flow * TIME).rgb;
	vec3 n2 = texture(normal_b, p * 1.7 - flow.yx * TIME * 0.8 + 0.31).rgb;
	vec3 n = normalize(mix(n1, n2, 0.5) * 2.0 - 1.0) * 0.5 + 0.5;

	float scene_depth = texture(depth_texture, SCREEN_UV).r;
	vec4 world = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, scene_depth, 1.0);
	world.xyz /= world.w;
	float water_depth = clamp((-world.z + VERTEX.z) / depth_fade, 0.0, 1.0);

	vec2 refract_uv = SCREEN_UV + (n.xy - 0.5) * 0.03 * water_depth;
	vec2 px = 1.5 / VIEWPORT_SIZE;
	vec3 behind = (texture(screen_texture, refract_uv + vec2(px.x, px.y)).rgb + texture(screen_texture, refract_uv - vec2(px.x, px.y)).rgb
		+ texture(screen_texture, refract_uv + vec2(px.x, -px.y)).rgb + texture(screen_texture, refract_uv + vec2(-px.x, px.y)).rgb) * 0.25;
	vec3 water = mix(shallow_color, deep_color, water_depth);
	water = mix(behind * shallow_color * 2.2, water, smoothstep(0.0, 0.6, water_depth));
	float foam = (1.0 - smoothstep(0.0, 0.12, water_depth)) * (0.6 + 0.4 * n.r) * foam_strength;

	float ice = clamp(gh_snow_amount * 0.35 + gh_frost_amount * 0.8 + ice_bias - water_depth * 0.6, 0.0, 1.0);
	ice = smoothstep(0.35, 0.7, ice + (texture(normal_b, p * 0.3).r - 0.5) * 0.4);
	vec3 ice_color = texture(ice_albedo, world_position.xz * 0.05).rgb * vec3(0.8, 0.86, 0.9);

	ALBEDO = mix(mix(water, vec3(0.75, 0.8, 0.82), foam * 0.6), ice_color, ice);
	ROUGHNESS = mix(0.04, 0.35, ice);
	METALLIC = 0.0;
	SPECULAR = 0.6;
	NORMAL_MAP = mix(n, vec3(0.5, 0.5, 1.0), ice * 0.7);
	NORMAL_MAP_DEPTH = 0.6;
	ALPHA = mix(clamp(0.55 + water_depth * 0.45, 0.0, 1.0), 1.0, ice);
}
