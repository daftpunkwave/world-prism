// 核心职责：GH/Foliage——针叶、灌木与果园枯枝的风摆、积雪与透光。
// 交互契约：沿用模型自带 BC/N/R 贴图（CC0 来源）或材质库树皮；风强度来自全局 gh_wind_strength，摆幅随离地高度增加；
//          MultiMesh 实例以 INSTANCE_CUSTOM.x 提供相位偏移。
// 约束与禁忌：顶点动画只做表现，不参与碰撞；叶片透明裁切使用 alpha scissor，避免排序开销。
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley;

global uniform float gh_wind_strength;
global uniform float gh_snow_amount;
global uniform float gh_frost_amount;

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D roughness_texture : hint_roughness_r, filter_linear_mipmap, repeat_enable;
uniform bool use_roughness_texture = true;
uniform sampler2D snow_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float alpha_cutoff = 0.4;
uniform float sway = 0.12;
uniform float snow_bias = 0.0;
uniform float uv_scale = 1.0;
uniform bool world_uv = false;

varying vec3 world_normal;
varying vec3 world_position;

void vertex() {
	float phase = INSTANCE_CUSTOM.x * 6.2831 + (MODEL_MATRIX[3].x + MODEL_MATRIX[3].z) * 0.13;
	float height = max(VERTEX.y, 0.0);
	float bend = height * height * 0.04 * sway;
	float wind = gh_wind_strength * (0.6 + 0.4 * sin(TIME * 0.7 + phase * 0.5));
	VERTEX.x += sin(TIME * 1.6 + phase) * bend * wind;
	VERTEX.z += cos(TIME * 1.3 + phase * 1.3) * bend * wind * 0.7;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = world_uv ? vec2(world_position.x + world_position.z, world_position.y) * uv_scale : UV * uv_scale;
	vec4 texel = texture(albedo_texture, uv);
	vec3 albedo = texel.rgb * tint;
	float snow = smoothstep(0.2, 0.75, world_normal.y + snow_bias) * gh_snow_amount;
	snow = clamp(snow * 1.4, 0.0, 1.0);
	albedo = mix(albedo, texture(snow_albedo, world_position.xz * 0.2).rgb * vec3(0.9, 0.93, 0.97), snow);
	albedo = mix(albedo, vec3(0.78, 0.82, 0.86), gh_frost_amount * 0.3);
	ALBEDO = albedo;
	ROUGHNESS = mix(use_roughness_texture ? texture(roughness_texture, uv).r : 0.85, 0.8, snow);
	NORMAL_MAP = texture(normal_texture, uv).rgb;
	BACKLIGHT = vec3(0.12, 0.14, 0.1) * (1.0 - snow);
	ALPHA = texel.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_cutoff;
}
