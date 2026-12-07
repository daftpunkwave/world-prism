// 核心职责：GH/Character——角色四个材质槽（皮肤、布料、装备、头发/角质）共用的着色器：顶点色 Tint 承载配色设计，
//          材质库的灰度细节贴图提供织物、皮革、金属与皮肤的微观质感；积雪落在肩与帽檐，湿冷时布料加深。
// 交互契约：COLOR_0.rgb 为该区域底色，COLOR_0.a 为近似遮蔽；UV 为 0.5 米每单位的盒式投影；slot_kind 0 皮肤、1 布料、2 装备、3 头发。
//          装备槽中接近纯冷青的高亮区域按 emissive_gear 发光（泊星者配件与眼部）；bio_glow 为真时改认青绿色区域并按夜色呼吸发光
//          （根庭的孢子囊、幼体的发光气孔）；highlight 由呈现层在悬停与选中时写入。
// 约束与禁忌：派系色只来自 Tint 中的点缀；不在皮肤上发光；不改动骨骼动画。
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

global uniform float gh_snow_amount;
global uniform float gh_wetness;
global uniform float gh_night;

uniform sampler2D detail_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D detail_roughness : hint_roughness_r, filter_linear_mipmap, repeat_enable;
uniform int slot_kind = 1;
uniform float detail_scale = 2.0;
uniform float detail_strength : hint_range(0.0, 1.0) = 0.55;
uniform float base_roughness : hint_range(0.0, 1.0) = 0.85;
uniform float metallic_value : hint_range(0.0, 1.0) = 0.0;
uniform float emissive_gear : hint_range(0.0, 4.0) = 0.0;
uniform bool bio_glow = false;
instance uniform float highlight = 0.0;
instance uniform vec3 highlight_color : source_color = vec3(0.95, 0.72, 0.38);

varying vec3 world_normal;

void vertex() {
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 tint = COLOR.rgb;
	float occlusion = COLOR.a;
	vec2 uv = UV * detail_scale;
	vec3 detail = texture(detail_albedo, uv).rgb;
	float detail_luma = dot(detail, vec3(0.299, 0.587, 0.114));
	// 细节贴图以亮度调制底色：保留 Tint 的色相，只叠加纹理明暗。
	vec3 albedo = tint * mix(1.0, detail_luma * 1.9, detail_strength);
	float rough = mix(base_roughness, texture(detail_roughness, uv).r, 0.5);
	float metal = metallic_value;

	if (slot_kind == 0) {
		// 皮肤：轻微的次表面暖色与较低的粗糙度变化。
		albedo = tint * mix(0.95, 1.05, detail_luma);
		rough = 0.58;
		SSS_STRENGTH = 0.35;
	}
	float wet = gh_wetness * (slot_kind == 1 ? 0.5 : 0.25);
	albedo *= mix(1.0, 0.75, wet);
	rough = mix(rough, rough * 0.6, wet);

	float snow = smoothstep(0.55, 0.95, world_normal.y) * gh_snow_amount * (slot_kind == 0 ? 0.0 : 0.75);
	albedo = mix(albedo, vec3(0.9, 0.92, 0.96), snow * 0.6);

	vec3 emission = vec3(0.0);
	if (slot_kind == 2 && emissive_gear > 0.0 && !bio_glow) {
		// Tint 为线性值：冷青发光区约为 (0.21, 0.81, 1.0)，按通道而非亮度判定。
		float cyan = smoothstep(0.85, 0.97, tint.b) * smoothstep(0.6, 0.75, tint.g) * smoothstep(0.45, 0.3, tint.r);
		emission = vec3(0.45, 0.9, 1.0) * cyan * emissive_gear * (0.85 + 0.15 * sin(TIME * 1.3));
	} else if (slot_kind == 2 && emissive_gear > 0.0) {
		// 根庭菌光：绿通道明显高于红蓝的亮青绿区域发光，白天微弱、入夜才亮，缓慢呼吸。
		float teal = smoothstep(0.55, 0.8, tint.g) * smoothstep(0.12, 0.3, tint.g - max(tint.r, tint.b * 0.8));
		float breathe = 0.7 + 0.3 * sin(TIME * 0.5 + world_normal.x * 2.0);
		emission = vec3(0.3, 1.0, 0.65) * teal * emissive_gear * mix(0.25, 1.0, smoothstep(0.1, 0.7, gh_night)) * breathe;
	}
	emission += highlight_color * highlight * 0.35;

	ALBEDO = albedo;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	METALLIC = metal;
	AO = occlusion;
	AO_LIGHT_AFFECT = 0.35;
	NORMAL_MAP = mix(vec3(0.5, 0.5, 1.0), texture(detail_normal, uv).rgb, slot_kind == 0 ? 0.15 : 0.8);
	EMISSION = emission;
	RIM = 0.25;
	RIM_TINT = 0.4;
}
