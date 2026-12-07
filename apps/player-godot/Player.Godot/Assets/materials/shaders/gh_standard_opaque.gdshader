// 核心职责：GH/StandardOpaque——建筑、地标、道具、载具共用的主表面着色器。
// 交互契约：贴图为材质库的 BC/N/R/AO（+可选 M），UV 为世界尺度盒式投影；顶点色 Mask = R 烟熏、G 锈流与水渍、B 玻璃标记、A 近似遮蔽。
//          动态参数：全局 gh_snow_amount / gh_wetness / gh_frost_amount / gh_night，实例 soot_amount / rust_amount / emissive_heat。
//          雪按世界法线朝上的面累积，边缘结霜；湿度降低粗糙度并加深底色；玻璃面在夜间按 window_light 点亮。
// 约束与禁忌：雪、湿、锈、烟只由参数驱动，不画死在贴图里；发光只在玻璃与 role=radiator/signal/anchor-light/bio-glow/hearth 的部件上出现。
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

global uniform float gh_snow_amount;
global uniform float gh_wetness;
global uniform float gh_frost_amount;
global uniform float gh_night;
global uniform float gh_heat;
global uniform float gh_signal;

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D roughness_texture : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ao_texture : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D metal_texture : hint_default_black, filter_linear_mipmap, repeat_enable;
uniform sampler2D snow_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D snow_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rust_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grime_noise : filter_linear_mipmap, repeat_enable;

uniform vec3 tint : source_color = vec3(1.0);
uniform float uv_scale = 1.0;
uniform float metallic_value : hint_range(0.0, 1.0) = 0.0;
uniform bool use_metal_texture = false;
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;
uniform float roughness_bias : hint_range(-0.5, 0.5) = 0.0;
uniform float patina : hint_range(0.0, 1.0) = 0.0;
uniform float soot_amount : hint_range(0.0, 1.0) = 0.6;
uniform float rust_amount : hint_range(0.0, 1.0) = 0.45;
uniform float snow_scale = 0.35;
uniform float snow_bias : hint_range(0.0, 1.0) = 1.0;
uniform float emissive_heat : hint_range(0.0, 1.0) = 0.0;
uniform int surface_role = 0; // 0 普通, 1 散热片, 2 信号/天线, 3 锚区冷光, 4 根庭菌光, 5 巡裔灶火
uniform vec3 window_light : source_color = vec3(1.0, 0.68, 0.34);
uniform float window_seed = 0.0;
uniform float glass_roughness = 0.08;
uniform float highlight : hint_range(0.0, 1.0) = 0.0;
// 网格没有 Mask 顶点色时为 false：Godot 对缺失的 COLOR 给出白色，直接解释会把整件资产当成玻璃、烟熏与锈蚀。
uniform bool use_mask = true;
uniform vec3 highlight_color : source_color = vec3(0.95, 0.72, 0.38);

varying vec3 world_normal;
varying vec3 world_position;
varying vec4 mask;

float hash13(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}

void vertex() {
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	mask = use_mask ? COLOR : vec4(0.0, 0.0, 0.0, 1.0);
}

void fragment() {
	vec2 uv = UV * uv_scale;
	vec3 base = texture(albedo_texture, uv).rgb * tint;
	float rough = clamp(texture(roughness_texture, uv).r + roughness_bias, 0.04, 1.0);
	float ao = texture(ao_texture, uv).r * mix(0.55, 1.0, mask.a);
	float metal = use_metal_texture ? texture(metal_texture, uv).r : metallic_value;
	vec3 n_tex = texture(normal_texture, uv).rgb;
	float noise = texture(grime_noise, world_position.xz * 0.11 + world_position.y * 0.05).r;
	float fine = texture(grime_noise, world_position.xz * 0.9 + vec2(world_position.y * 0.7)).r;

	// 铜绿：只在朝上或背光的凹处出现，补齐氧化铜的母题。
	float verdigris = patina * smoothstep(0.35, 0.75, noise + (1.0 - mask.a) * 0.4);
	base = mix(base, vec3(0.32, 0.55, 0.47) * (0.7 + 0.3 * fine), verdigris * 0.8);
	metal = mix(metal, 0.0, verdigris);
	rough = mix(rough, 0.78, verdigris);

	// 锈流：自地面与凹处向上，按噪声破碎边缘。
	float rust = clamp(mask.g * rust_amount * 1.4 - (1.0 - noise) * 0.45, 0.0, 1.0);
	vec3 rust_color = texture(rust_albedo, uv * 0.7).rgb;
	base = mix(base, rust_color * 0.85, rust * 0.85);
	metal = mix(metal, 0.0, rust);
	rough = mix(rough, 0.86, rust);

	// 烟熏：烟囱口与炉口周围。
	float soot = clamp(mask.r * soot_amount * 1.5 - fine * 0.25, 0.0, 1.0);
	base *= mix(1.0, 0.18, soot);
	rough = mix(rough, 0.95, soot);

	// 湿：降低粗糙度、加深底色；墙脚更湿。
	float wet = clamp(gh_wetness * (0.55 + mask.g * 0.8), 0.0, 1.0);
	base *= mix(1.0, 0.62, wet * (1.0 - metal));
	rough = mix(rough, rough * 0.35, wet);

	// 雪：世界法线朝上的面累积，按噪声形成不规则边界；凹处积雪更多。
	float up = world_normal.y;
	float snow_mask = smoothstep(0.35, 0.85, up + (noise - 0.5) * 0.45 + (1.0 - mask.a) * 0.1);
	snow_mask *= smoothstep(0.0, 0.25, gh_snow_amount + noise * 0.25 - 0.15);
	snow_mask = clamp(snow_mask * gh_snow_amount * 1.6, 0.0, 1.0) * snow_bias;
	float heat_melt = smoothstep(0.2, 0.9, emissive_heat * gh_heat);
	snow_mask *= 1.0 - heat_melt;
	// 菌光与灶火部件本身是热的（活体或火边），不积雪。
	if (surface_role >= 4) snow_mask = 0.0;
	vec2 snow_uv = world_position.xz * snow_scale;
	vec3 snow_color = texture(snow_albedo, snow_uv).rgb * vec3(0.93, 0.95, 0.98);
	vec3 snow_n = texture(snow_normal, snow_uv).rgb;

	// 结霜：所有朝外的面蒙一层冷白，近似白障时的整体能见度下降。
	float frost = gh_frost_amount * (0.25 + 0.5 * fine) * (1.0 - snow_mask);

	bool is_glass = mask.b > 0.5;
	vec3 albedo = mix(base, snow_color, snow_mask);
	albedo = mix(albedo, vec3(0.82, 0.86, 0.9), frost * 0.5);
	float final_rough = mix(rough, 0.82, snow_mask);
	float final_metal = mix(metal, 0.0, snow_mask);
	vec3 emission = vec3(0.0);

	if (is_glass) {
		// 窗光按 1.2 米格随机亮灭；朝上的玻璃（温室顶、天窗）只透出微弱补光，避免整片屋顶发亮。
		float lit = step(0.38, hash13(floor(world_position * 0.8) + window_seed));
		float vertical = 1.0 - smoothstep(0.35, 0.75, abs(world_normal.y));
		albedo = vec3(0.05, 0.06, 0.065);
		final_rough = glass_roughness + frost * 0.4;
		final_metal = 0.0;
		// 傍晚先亮一部分窗（蓝调时刻），入夜后全部亮起。
		float night_glow = smoothstep(0.15, 0.7, gh_night) * mix(0.55, 1.0, step(0.62, hash13(floor(world_position * 0.8) + window_seed + 17.0)) + smoothstep(0.7, 0.95, gh_night));
		emission = window_light * lit * night_glow * (1.4 + fine * 0.5) * mix(0.12, 1.0, vertical);
		emission += window_light * lit * 0.05 * vertical;
	}
	if (surface_role == 1) {
		float pulse = 0.85 + 0.15 * sin(TIME * 1.7 + world_position.y * 0.6);
		emission += vec3(1.0, 0.36, 0.08) * pow(gh_heat, 1.5) * 3.2 * pulse * (1.0 - snow_mask);
	} else if (surface_role == 2) {
		emission += vec3(0.55, 0.85, 1.0) * gh_signal * 1.4 * (0.6 + 0.4 * step(0.5, fract(TIME * 0.5 + world_position.y * 0.02)));
	} else if (surface_role == 3) {
		emission += vec3(0.35, 0.85, 1.0) * 2.6 * (0.75 + 0.25 * sin(TIME * 0.6));
	} else if (surface_role == 4) {
		// 根庭菌光：青绿冷光缓慢呼吸，相位随位置错开；白天只是湿润的微光，入夜才亮起来。
		float breathe = 0.7 + 0.3 * sin(TIME * 0.45 + world_position.x * 0.13 + world_position.z * 0.11);
		emission += vec3(0.25, 0.95, 0.62) * mix(0.3, 2.2, smoothstep(0.1, 0.7, gh_night)) * breathe;
	} else if (surface_role == 5) {
		// 巡裔灶火：洞口、烟孔与门帘缝透出的火光，低频闪动；入夜更亮。
		float flicker = 0.78 + 0.22 * sin(TIME * 7.3 + world_position.y * 3.1) * sin(TIME * 3.1 + world_position.x * 0.7);
		emission += vec3(1.0, 0.5, 0.18) * mix(0.25, 2.6, smoothstep(0.1, 0.7, gh_night)) * flicker;
	}
	emission += highlight_color * highlight * (0.25 + 0.15 * sin(TIME * 4.0));

	ALBEDO = albedo;
	ROUGHNESS = final_rough;
	METALLIC = final_metal;
	SPECULAR = 0.5;
	AO = ao;
	AO_LIGHT_AFFECT = 0.25;
	NORMAL_MAP = mix(mix(vec3(0.5, 0.5, 1.0), n_tex, normal_strength), snow_n, snow_mask * 0.6);
	EMISSION = emission;
}
