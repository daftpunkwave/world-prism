// 核心职责：GH/TerrainBlend——地形的多层混合：苔土、冻原草甸、碎石坡、沙地、湿泥、岩与积雪，世界坐标投影避免拉伸。
// 交互契约：顶点色 RGBA = 岩石倾向 / 湿泥 / 苔与植被 / 暖区（炉热融雪）；地表分区图 surface_map RGBA = 沙 / 碎石 / 冻原 / 风蚀，
//          按 surface_min（Godot XZ 起点）与 surface_size（米）映射到主图；主图之外分区权重为 0。
//          第二张分区图 surface_map_b：R 积雪偏置（0.5 中性；洼地、背风坡、冲沟 > 0.5，凸脊、迎风坡 < 0.5）、G 冲沟、B 山脊石棱、
//          A 生境（0.5 中性；> 0.5 根庭暖谷：绿苔湿土、地热不积雪；< 0.5 泊星者锚区：焦土、积雪减半）。
//          陡坡岩石两轴投影；山脊石棱露岩；积雪按坡度、海拔、gh_snow_amount 与积雪偏置叠加，边缘按地面贴图明暗“先填缝”，
//          风蚀与沙地处变薄成斑驳的残雪，让地面露出来（不再用随机噪声掀开积雪）。
//          每层只在权重大于阈值时采样（分支内采样），远处省去法线与细节层；贴图用三线性过滤以控制带宽。
//          大尺度变化（雪面冷暖、地面色调、冷暖土、宏观明暗）合成一张四通道噪声 macro_pack，一次采样取四个频率；
//          风蚀纹与冰晶闪点只在近景采样。
//          雪面：大尺度冷暖色差、黄金时刻的琥珀染色、近景的冰晶闪点与风蚀纹。
// 约束与禁忌：热区的“暖”只体现为融雪与湿地，不改变规则读数；不在地形上画任何文字或标识。
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

global uniform float gh_snow_amount;
global uniform float gh_wetness;
global uniform float gh_frost_amount;
global uniform float gh_heat;
global uniform float gh_night;
global uniform float gh_golden;

uniform sampler2D rock_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_rough : hint_roughness_r, filter_linear_mipmap, repeat_enable;
uniform sampler2D ground_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D ground_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D ground_rough : hint_roughness_r, filter_linear_mipmap, repeat_enable;
uniform sampler2D mud_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D mud_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D gravel_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D gravel_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D snow_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D snow_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D scree_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D scree_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D tundra_albedo : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D tundra_normal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D surface_map : filter_linear, repeat_disable;
uniform sampler2D surface_map_b : filter_linear, repeat_disable;
uniform sampler2D macro_noise : filter_linear_mipmap, repeat_enable;
uniform sampler2D macro_pack : filter_linear_mipmap, repeat_enable;

uniform vec2 surface_min = vec2(-1500.0, -1300.0);
uniform vec2 surface_size = vec2(3000.0, 2600.0);
uniform float rock_scale = 0.06;
uniform float ground_scale = 0.12;
uniform float mud_scale = 0.18;
uniform float gravel_scale = 0.22;
uniform float snow_scale = 0.08;
uniform float sand_scale = 0.1;
uniform float scree_scale = 0.16;
uniform float tundra_scale = 0.09;
uniform vec3 ground_tint : source_color = vec3(0.66, 0.64, 0.62);
uniform vec3 rock_tint : source_color = vec3(0.8, 0.79, 0.8);
uniform vec3 sand_tint : source_color = vec3(0.98, 0.93, 0.85);
uniform vec3 scree_tint : source_color = vec3(0.86, 0.84, 0.82);
uniform vec3 tundra_tint : source_color = vec3(1.0, 0.9, 0.62);
uniform float detail_distance = 180.0;

varying vec3 world_position;
varying vec3 world_normal;
varying vec4 weights;

// 防平铺：远处改用放大 2.7 倍的贴图平铺采样，平铺周期拉长、重复纹样消失；只有 500–700 米的过渡带采两次，其余每层只采一次。
vec3 layer(sampler2D tex, vec2 uv, float far) {
	if (far <= 0.001) return texture(tex, uv).rgb;
	if (far >= 0.999) return texture(tex, uv * 0.37).rgb;
	return mix(texture(tex, uv).rgb, texture(tex, uv * 0.37).rgb, far);
}

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	weights = COLOR;
}

void fragment() {
	vec2 p = world_position.xz;
	// 四通道宏观噪声（一张 625 米平铺）：r 约 150 米（雪面冷暖）、g 约 80 米（地面色调）、b 约 45 米（宏观明暗）、a 约 15 米（冷暖土）。
	vec4 mp = texture(macro_pack, p * 0.0016);
	float macro = mp.b;
	float detail = texture(macro_noise, p * 0.05).r;
	float tile_break = mix(0.82, 1.12, macro) * mix(0.94, 1.04, detail);
	float view_distance = length(VERTEX);
	// 远处细节淡出：法线与碎石层在远景几乎不可见，省掉对应采样。
	float near = 1.0 - smoothstep(detail_distance * 0.6, detail_distance, view_distance);
	float far = smoothstep(500.0, 700.0, view_distance);
	// 地面色调的中尺度变化：黄褐、灰绿与暗土相间，打破同一种颜色铺满开阔地。
	float hue = mp.g;
	float earth = mp.a;
	vec3 tone = mix(vec3(1.04, 0.97, 0.84), vec3(0.86, 0.92, 0.86), smoothstep(0.35, 0.68, hue));
	tone *= mix(0.74, 1.06, smoothstep(0.28, 0.66, earth));

	// 地表分区：沙 / 碎石 / 冻原 / 风蚀；主图之外为 0。边缘用细噪声扰动，避免分区图的软边看起来像渐变喷枪。
	vec2 suv = (p - surface_min) / surface_size;
	float inside = step(0.0, suv.x) * step(suv.x, 1.0) * step(0.0, suv.y) * step(suv.y, 1.0);
	vec4 zone = texture(surface_map, clamp(suv, vec2(0.0), vec2(1.0))) * inside;
	vec4 form = mix(vec4(0.5, 0.0, 0.0, 0.5), texture(surface_map_b, clamp(suv, vec2(0.0), vec2(1.0))), inside);
	float jitter = (detail - 0.5) * 0.35 + (macro - 0.5) * 0.15;
	float sand_w = smoothstep(0.25, 0.6, zone.r + jitter);
	float scree_w = smoothstep(0.25, 0.6, zone.g + jitter);
	// 草甸边缘按地面贴图明暗收边（亮的草丛先露出），而不是平滑渐变。
	float tundra_w = smoothstep(0.2, 0.55, zone.b + jitter * 0.8 + (detail - 0.5) * 0.2);
	float scour = clamp(zone.a + jitter * 0.6, 0.0, 1.0);
	// 生境：暖谷边缘按细噪声收边（苔地一块块伸进雪原），锚区焦土边缘更硬。
	float lush = smoothstep(0.56, 0.8, form.a + jitter * 0.3);
	float tech = smoothstep(0.44, 0.22, form.a + jitter * 0.2);

	vec3 albedo = layer(ground_albedo, p * ground_scale, far) * ground_tint * tone;
	// 冻土底色：去掉一半饱和度，偏冷灰褐，与枯黄的冻原草甸、暖棕的碎石坡拉开。
	albedo = mix(albedo, vec3(dot(albedo, vec3(0.3, 0.5, 0.2))) * vec3(0.98, 0.97, 1.0), 0.5);
	vec3 n = vec3(0.5, 0.5, 1.0);
	float rough = 0.85;
	if (near > 0.0) {
		n = mix(n, texture(ground_normal, p * ground_scale).rgb, near);
		rough = mix(rough, texture(ground_rough, p * ground_scale).r, near);
	}

	// 冻原草甸：枯黄的冻草与苔斑，按大尺度噪声在黄褐与灰绿之间变化。
	if (tundra_w > 0.02) {
		vec3 grass = layer(tundra_albedo, p * tundra_scale, far) * tundra_tint * tone;
		grass *= mix(vec3(1.0, 0.94, 0.8), vec3(0.86, 0.92, 0.84), smoothstep(0.3, 0.7, macro));
		albedo = mix(albedo, grass, tundra_w);
		if (near > 0.0) n = mix(n, texture(tundra_normal, p * tundra_scale).rgb, tundra_w * near);
		rough = mix(rough, 0.92, tundra_w);
	}

	float gravel_w = smoothstep(0.45, 0.75, macro) * (1.0 - weights.b) * 0.5 * near * (1.0 - tundra_w);
	if (gravel_w > 0.02) {
		albedo = mix(albedo, texture(gravel_albedo, p * gravel_scale).rgb * vec3(0.8, 0.79, 0.77), gravel_w);
		n = mix(n, texture(gravel_normal, p * gravel_scale).rgb, gravel_w);
	}

	// 碎石坡：棕灰的碎岩与砾石，比岩层更碎、更暖。
	if (scree_w > 0.02) {
		vec3 stones = layer(scree_albedo, p * scree_scale, far) * scree_tint * mix(0.85, 1.08, earth);
		// 碎石：中尺度的明暗块（大石与砾石带），远看也是斑驳的石滩而不是均匀的灰。
		float blocks = texture(macro_noise, p * 0.07 + vec2(0.4, 0.8)).r;
		stones *= mix(0.72, 1.16, smoothstep(0.3, 0.7, blocks));
		albedo = mix(albedo, stones, scree_w);
		if (near > 0.0) n = mix(n, texture(scree_normal, p * scree_scale).rgb, scree_w * near);
		rough = mix(rough, 0.88, scree_w);
	}

	// 沙地：海岸沙丘、河滩与风积沙，颜色压向冷灰以融入雪原（不做成热带沙滩）。
	if (sand_w > 0.02) {
		vec3 sand = layer(sand_albedo, p * sand_scale, far) * sand_tint * mix(0.9, 1.05, hue);
		// 寒带沙：灰褐、偏冷，比泥土浅（去掉三成饱和度），不是热带沙滩也不是烂泥。
		sand = mix(sand, vec3(dot(sand, vec3(0.333))) * vec3(1.0, 0.98, 0.95), 0.38);
		// 风积沙纹：沿主风向的中尺度沙脊（远看也能读出是沙地而不是泥地），背风侧略暗、积着薄雪。
		float dune = texture(macro_noise, vec2(p.x * 0.018 + p.y * 0.006, p.y * 0.05)).r;
		float ridge = smoothstep(0.35, 0.65, dune);
		sand *= mix(0.84, 1.1, ridge);
		sand = mix(sand, vec3(0.86, 0.88, 0.9), (1.0 - ridge) * 0.18);
		albedo = mix(albedo, sand, sand_w);
		if (near > 0.0) n = mix(n, texture(sand_normal, p * sand_scale).rgb, sand_w * near);
		rough = mix(rough, 0.95, sand_w);
	}

	// 根庭暖谷：地热下的绿苔湿地——保留苔地贴图本色并偏绿；鲜绿苔垫、黄绿草与深色腐殖湿土相间。
	if (lush > 0.01) {
		vec3 moss = layer(ground_albedo, p * ground_scale, far) * vec3(0.8, 1.0, 0.62) * mix(0.72, 1.08, earth);
		moss = mix(moss, moss * vec3(1.14, 1.04, 0.72), smoothstep(0.55, 0.8, hue) * 0.6);
		vec3 humus = texture(mud_albedo, p * mud_scale).rgb * vec3(0.42, 0.36, 0.28);
		moss = mix(moss, humus, smoothstep(0.58, 0.8, detail + (macro - 0.5) * 0.6) * 0.5);
		albedo = mix(albedo, moss, lush);
		if (near > 0.0) n = mix(n, texture(ground_normal, p * ground_scale).rgb, lush * near);
		rough = mix(rough, 0.62, lush);
	}
	// 泊星者锚区：焦土——去饱和发黑的烧结地面，带大尺度烧痕。
	if (tech > 0.01) {
		float burn = smoothstep(0.35, 0.7, texture(macro_noise, p * 0.012 + vec2(0.7, 0.2)).r);
		vec3 charred = vec3(dot(albedo, vec3(0.3, 0.5, 0.2))) * mix(vec3(0.46, 0.44, 0.43), vec3(0.24, 0.23, 0.23), burn);
		albedo = mix(albedo, charred, tech * 0.9);
		rough = mix(rough, 0.9, tech);
	}

	float slope = 1.0 - clamp(world_normal.y, 0.0, 1.0);
	// 岩石倾向（顶点色）在碎石区让位给碎石坡：只有真正的陡崖仍然是整块岩面。
	// 山脊石棱：凸起的陡脊上露出岩面（风把雪与土都吹走了）。
	float crest_w = smoothstep(0.25, 0.7, form.b + jitter * 0.5);
	float rock_w = clamp(weights.r * 1.0 * (1.0 - scree_w * 0.7) + smoothstep(0.34, 0.56, slope) + crest_w * 0.8, 0.0, 1.0);
	float moss_w = weights.b * (1.0 - rock_w);
	albedo = mix(albedo, albedo * vec3(0.65, 0.73, 0.59), moss_w * 0.6);

	// 冲沟：汇水线上的土更湿更暗（雪少时像一道道深色的沟）。
	float gully_w = smoothstep(0.2, 0.7, form.g) * (1.0 - rock_w * 0.5);
	albedo = mix(albedo, albedo * vec3(0.74, 0.72, 0.7), gully_w * 0.6);
	float mud_w = clamp(weights.g * 1.15 - detail * 0.25 + gully_w * 0.25, 0.0, 1.0) * (1.0 - rock_w);
	if (mud_w > 0.02) {
		albedo = mix(albedo, texture(mud_albedo, p * mud_scale).rgb * vec3(0.7, 0.66, 0.6), mud_w);
		n = mix(n, mix(vec3(0.5, 0.5, 1.0), texture(mud_normal, p * mud_scale).rgb, near), mud_w);
		rough = mix(rough, 0.45, mud_w);
	}

	if (rock_w > 0.02) {
		vec3 rock;
		if (slope > 0.35) {
			// 陡坡才用两轴投影，避免竖直崖面拉伸；平缓处的岩石倾向直接用俯视投影。
			vec2 side_uv = (abs(world_normal.x) > abs(world_normal.z) ? world_position.zy : world_position.xy) * rock_scale;
			float side = smoothstep(0.35, 0.65, slope);
			rock = mix(texture(rock_albedo, p * rock_scale).rgb, texture(rock_albedo, side_uv).rgb, side);
		} else {
			rock = texture(rock_albedo, p * rock_scale).rgb;
		}
		// 岩面的大尺度明暗与冷暖：风化的浅灰与湿暗的深灰相间，避免整面山一种深灰。
		rock *= mix(vec3(0.86, 0.87, 0.9), vec3(1.12, 1.08, 1.02), smoothstep(0.3, 0.7, hue)) * mix(0.85, 1.12, earth);
		albedo = mix(albedo, rock * rock_tint, rock_w);
		if (near > 0.0) {
			n = mix(n, mix(vec3(0.5, 0.5, 1.0), texture(rock_normal, p * rock_scale).rgb, near), rock_w);
			rough = mix(rough, texture(rock_rough, p * rock_scale).r, rock_w);
		}
	}
	albedo *= tile_break;

	// 积雪：平缓处、海拔越高越厚；暖区（炉热）融化为湿地；泥路上被车辙压开；风蚀与沙地处吹薄成残雪斑。
	float warm = weights.a * smoothstep(0.1, 0.8, gh_heat + 0.25);
	// 雪量大时（大雪、暴风雪之后）裸地也被盖上：各类“吹薄”的削减随积雪量增大而减弱。
	float blanket = mix(1.0, 0.35, smoothstep(0.7, 0.97, gh_snow_amount));
	float bias_pre = (form.r - 0.5) * 2.0;
	// 陡岩面上只有沟槽与凹处挂得住雪（顺坡的雪沟），平缓处正常积雪。
	float ledge = smoothstep(0.88, 0.55, slope) * clamp(bias_pre + form.g * 0.6, 0.0, 1.0) * 0.8;
	float snow_cover = gh_snow_amount * max(smoothstep(0.62, 0.25, slope), ledge) * (0.75 + 0.35 * smoothstep(5.0, 60.0, world_position.y));
	snow_cover *= (1.0 - warm * 0.9) * (1.0 - mud_w * 0.75);
	snow_cover *= 1.0 - scour * 0.8 * blanket;
	snow_cover *= 1.0 - max(max(sand_w * 0.8, scree_w * 0.6), tundra_w * 0.65) * blanket;
	// 积雪偏置：洼地、背风坡与冲沟里雪厚，凸脊与迎风坡雪薄；雪量越大偏置越弱（大雪把地形都盖平）。
	float bias = (form.r - 0.5) * 2.0;
	snow_cover += bias * mix(0.45, 0.22, smoothstep(0.6, 0.95, gh_snow_amount));
	// 风吹雪带：开阔平地上顺盛行西风（沿 X 拉长）的吹蚀条带，露出冻土与草根；洼地与背风处不吹。
	float streak = texture(macro_noise, vec2(p.x * 0.0045, p.y * 0.013) + vec2(0.27, 0.61)).r + (mp.b - 0.5) * 0.25;
	float open_flat = smoothstep(0.18, 0.06, slope) * (1.0 - smoothstep(60.0, 100.0, world_position.y));
	snow_cover *= 1.0 - smoothstep(0.52, 0.74, streak) * 0.42 * open_flat * (1.0 - clamp(bias, 0.0, 1.0)) * mix(1.0, 0.4, smoothstep(0.75, 0.95, gh_snow_amount));
	// 收边：雪先填进地面贴图里暗的缝隙与低处（按贴图明暗），边缘是自然的“残雪填缝”而不是噪声斑。
	float crevice = 0.5 - dot(albedo, vec3(0.3, 0.5, 0.2)) / max(dot(ground_tint, vec3(0.3, 0.5, 0.2)), 0.2);
	snow_cover = smoothstep(0.25, 0.65, snow_cover + crevice * 0.35 + (detail - 0.5) * 0.25 + (macro - 0.5) * 0.12);
	// 暖谷地热：雪落地即化，不论积雪量多大都不留雪（暖谷边缘按 lush 渐变到雪原）；锚区焦土余热：积雪减半。
	snow_cover *= (1.0 - smoothstep(0.0, 0.6, lush)) * (1.0 - tech * 0.45);

	float wet = clamp(gh_wetness * 0.6 + warm * 0.55 + mud_w * 0.4 + lush * 0.3, 0.0, 1.0);
	albedo *= mix(1.0, 0.68, wet);
	// 暖谷的苔地与腐殖土吸水不成镜面：湿只压暗、亮面几乎不变（否则夜里月光在岸坡上拉出一圈银边，远看像积雪）。
	rough = mix(rough, rough * 0.4, wet * (1.0 - 0.85 * lush));

	float sparkle = 0.0;
	if (snow_cover > 0.02) {
		vec3 snow = texture(snow_albedo, p * snow_scale).rgb * vec3(0.92, 0.94, 0.98);
		// 大尺度冷暖：风吹开的高处偏冷蓝，背风的洼地与城郊偏暖灰（煤灰与踩踏），打破一整片均匀的白。
		float drift = mp.r;
		snow *= mix(vec3(0.86, 0.9, 1.0), vec3(1.0, 0.97, 0.92), smoothstep(0.3, 0.75, drift));
		snow *= mix(0.9, 1.04, smoothstep(0.2, 0.8, macro));
		// 风蚀纹：沿主风向拉长的细条纹，只在近景。
		if (near > 0.0) {
			float ripple = texture(macro_noise, vec2(p.x * 0.11 + p.y * 0.03, p.y * 0.012)).r;
			snow *= 1.0 - (ripple - 0.5) * 0.08 * near;
		}
		// 黄金时刻：雪面整体染上一层淡琥珀。
		snow = mix(snow, snow * vec3(1.04, 0.97, 0.9), gh_golden * 0.35);
		albedo = mix(albedo, snow, snow_cover);
		if (near > 0.0) n = mix(n, texture(snow_normal, p * snow_scale).rgb, snow_cover * near);
		rough = mix(rough, 0.78, snow_cover);
		// 冰晶闪点：高频噪声的稀疏亮点，随视角变化；夜里只在灯下可见。
		if (near > 0.0) {
			float glint = texture(macro_noise, p * 1.9 + VIEW.xz * 0.35).r;
			sparkle = smoothstep(0.88, 0.97, glint) * snow_cover * near;
			rough = mix(rough, 0.18, sparkle);
		}
	}
	albedo = mix(albedo, vec3(0.8, 0.84, 0.88), gh_frost_amount * 0.25 * (1.0 - snow_cover));

	ALBEDO = albedo;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	METALLIC = 0.0;
	SPECULAR = mix(0.45, 0.9, sparkle);
	NORMAL_MAP = n;
	NORMAL_MAP_DEPTH = 1.0;
}
