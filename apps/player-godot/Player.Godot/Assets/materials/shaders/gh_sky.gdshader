// 核心职责：GH/Sky——长冬的天穹：低饱和灰蓝渐变、两层缓慢流动的云、太阳的冷白光晕；日出日落时地平线泛起琥珀色带、
//          云底被低角阳光照亮（黄金时刻），黄昏过渡到蓝调时刻；夜间沉为深蓝，低云底与地平线留下城市钠灯的琥珀辉光。
// 交互契约：gh_night 0–1、gh_golden 0–1 由时钟小时驱动；gh_frost_amount 提高云量与雾感；太阳方向取场景的第一盏方向光；
//          cloud_cover 与 storm（0–1）由天气功能写入：风暴时天穹压成低沉的铅灰、地平线发白（风雪遮天）、云层流得更快、太阳与金边被吞掉。
// 约束与禁忌：天空只提供氛围与环境光，不显示任何读数；不使用高饱和色，暖色只在低空与云边出现。
shader_type sky;
render_mode use_half_res_pass;

global uniform float gh_night;
global uniform float gh_frost_amount;
global uniform float gh_golden;

uniform sampler2D cloud_noise : filter_linear_mipmap, repeat_enable;
uniform vec3 day_zenith : source_color = vec3(0.33, 0.41, 0.5);
uniform vec3 day_horizon : source_color = vec3(0.72, 0.75, 0.77);
uniform vec3 golden_horizon : source_color = vec3(0.92, 0.7, 0.52);
uniform vec3 blue_hour : source_color = vec3(0.2, 0.27, 0.45);
uniform vec3 night_zenith : source_color = vec3(0.035, 0.05, 0.085);
uniform vec3 night_horizon : source_color = vec3(0.1, 0.12, 0.17);
uniform vec3 city_glow : source_color = vec3(0.58, 0.32, 0.13);
uniform float cloud_cover : hint_range(0.0, 1.0) = 0.66;
uniform float storm : hint_range(0.0, 1.0) = 0.0;

void sky() {
	vec3 dir = EYEDIR;
	float altitude = clamp(dir.y, -1.0, 1.0);
	float horizon_blend = pow(1.0 - max(altitude, 0.0), 3.0);
	vec3 day = mix(day_zenith, day_horizon, horizon_blend);
	// 风暴：天顶压暗去色，地平线被吹起的雪粉抬亮成一片灰白。
	vec3 storm_day = mix(vec3(0.46, 0.49, 0.53), vec3(0.8, 0.82, 0.84), pow(1.0 - max(altitude, 0.0), 1.6));
	day = mix(day, storm_day, storm * 0.85);
	// 蓝调时刻：太阳刚落下、夜色未深时，天穹是偏紫的深蓝而不是灰黑。
	float dusk = gh_night * (1.0 - gh_night) * 4.0;
	vec3 night = mix(mix(night_zenith, blue_hour, dusk * 0.6), night_horizon, horizon_blend);
	vec3 color = mix(day, night, gh_night);

	float sun_side = 0.0;
	vec3 sun_color = vec3(1.0);
	if (LIGHT0_ENABLED) {
		sun_color = LIGHT0_COLOR * LIGHT0_ENERGY;
		sun_side = max(dot(normalize(vec3(dir.x, 0.0, dir.z)), normalize(vec3(LIGHT0_DIRECTION.x, 0.0, LIGHT0_DIRECTION.z))), 0.0);
	}
	// 黄金时刻：朝太阳一侧的低空泛起琥珀色带，背向太阳的一侧留冷粉色。
	float band = exp(-max(altitude, 0.0) * 7.0) * gh_golden * (1.0 - storm * 0.85);
	color = mix(color, golden_horizon, band * (0.15 + 0.5 * pow(sun_side, 2.0)));
	color = mix(color, vec3(0.62, 0.55, 0.66), band * 0.25 * (1.0 - sun_side));

	// 云：两层噪声沿风向流动，越靠近地平线越压扁越厚；低角阳光照亮朝阳一侧的云底。
	vec2 cloud_uv = dir.xz / max(dir.y + 0.12, 0.05) * 0.12;
	float drift = 1.0 + storm * 5.0;
	float c1 = texture(cloud_noise, cloud_uv + vec2(TIME * 0.002, TIME * 0.0008) * drift).r;
	float c2 = texture(cloud_noise, cloud_uv * 2.3 - vec2(TIME * 0.003, 0.0) * drift).r;
	float cover = clamp(cloud_cover + gh_frost_amount * 0.25, 0.0, 1.0);
	float clouds = smoothstep(1.0 - cover, 1.0 - cover + 0.35, c1 * 0.65 + c2 * 0.35) * smoothstep(-0.02, 0.15, dir.y);
	vec3 cloud_day = mix(vec3(0.66, 0.68, 0.7), vec3(0.5, 0.53, 0.57), storm) * (0.82 + 0.28 * c2);
	vec3 cloud_lit = mix(cloud_day, golden_horizon * 1.05, gh_golden * (0.35 + 0.65 * sun_side) * (1.0 - c1 * 0.4));
	vec3 cloud_color = mix(cloud_lit, vec3(0.045, 0.05, 0.065) + blue_hour * dusk * 0.25, gh_night);
	color = mix(color, cloud_color, clouds * 0.85);

	if (LIGHT0_ENABLED) {
		float sun = max(dot(dir, LIGHT0_DIRECTION), 0.0);
		color += sun_color * pow(sun, 900.0) * 1.2 * (1.0 - clouds * 0.9) * (1.0 - gh_night) * (1.0 - storm);
		color += sun_color * pow(sun, 18.0) * (0.12 + 0.25 * gh_golden) * (1.0 - gh_night) * (1.0 - storm * 0.8);
	}

	// 夜间城市钠灯在低云底与地平线上的反光。
	float glow = exp(-max(altitude, 0.0) * 9.0) * gh_night;
	color += city_glow * glow * (0.35 + 0.65 * clouds) * 0.55;
	if (altitude < 0.0) color = mix(color, mix(day_horizon * 0.6, night_horizon, gh_night), smoothstep(0.0, -0.2, altitude));
	COLOR = color;
}
