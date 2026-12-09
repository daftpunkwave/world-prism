// 核心职责：暴风雪的屏幕后处理——四周向内的灰白雪幕（风雪遮天）与沿风向横飞的细长雪线；大雪时只有很淡的边缘发白。
// 交互契约：intensity 0–1 由天气功能按“风暴 × 降雪 × 风强”写入；wind_angle 为屏幕上的风向（弧度）；streaks 为 0 时只留静态雪幕（减少动效）。
// 约束与禁忌：画在世界之上、HUD 之下（Overlay 槽底部），中心区域保持通透，关键界面与热区仍可辨；不拦截鼠标。
shader_type canvas_item;

uniform float intensity : hint_range(0.0, 1.0) = 0.0;
uniform float streaks : hint_range(0.0, 1.0) = 1.0;
uniform float wind_angle = 0.4;
uniform vec3 tint : source_color = vec3(0.86, 0.89, 0.93);

float hash(float n) { return fract(sin(n * 127.1) * 43758.5453); }

void fragment() {
	vec2 uv = UV;
	vec2 aspect = vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0);
	// 雪幕：屏幕四周（尤其上下）向内的灰白，中心保持通透。
	vec2 centered = (uv - 0.5) * vec2(1.25, 1.0);
	float edge = smoothstep(0.28, 0.8, length(centered));
	float veil = edge * 0.75 + 0.14;

	// 横飞雪线：沿风向旋转后的若干条带，每条带里有不同速度的短线段。
	vec2 p = (uv - 0.5) * aspect;
	float c = cos(wind_angle), s = sin(wind_angle);
	p = vec2(c * p.x + s * p.y, -s * p.x + c * p.y);
	float lines = 0.0;
	for (int layer = 0; layer < 3; layer++) {
		float density = 34.0 + float(layer) * 26.0;
		float lane = floor(p.y * density);
		float h = hash(lane + float(layer) * 91.7);
		float speed = 1.4 + h * 2.2 + float(layer) * 0.8;
		float along = fract(p.x * (2.0 + h * 2.0) - TIME * speed * 0.6 + h * 17.0);
		float seg = smoothstep(0.0, 0.05, along) * smoothstep(0.22 + h * 0.2, 0.06, along);
		float across = 1.0 - abs(fract(p.y * density) - 0.5) * 2.0;
		lines += seg * smoothstep(0.5, 1.0, across) * step(0.45, h) * (0.7 - float(layer) * 0.15);
	}
	float alpha = intensity * (veil + lines * streaks * 0.55 * (0.45 + edge));
	COLOR = vec4(tint, clamp(alpha, 0.0, 0.78));
}
