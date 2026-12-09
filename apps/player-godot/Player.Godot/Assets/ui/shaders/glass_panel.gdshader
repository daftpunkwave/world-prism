// 核心职责：界面“玻璃层”底板——对面板背后的画面做多点多级模糊与去饱和，按底板 alpha 叠加冷烟色，再加上沿微光、下沿压暗与细颗粒。
// 交互契约：挂在玻璃面板的底板 Panel 上；StyleBoxFlat 的底色 rgb 为烟色、alpha 为玻璃浓度；描边、角标与阴影由独立的装饰层绘制，不经过本着色器。
// 约束与禁忌：只读 hint_screen_texture，不写入任何场景数据；高对比度模式由主题改用不透明底色并移除本材质，而不是加深模糊。
shader_type canvas_item;

uniform sampler2D screen_texture : hint_screen_texture, filter_linear_mipmap;
uniform float blur_lod : hint_range(0.0, 6.0) = 3.4;
uniform float saturation : hint_range(0.0, 1.0) = 0.42;
uniform float grain : hint_range(0.0, 0.1) = 0.016;
uniform vec3 sheen = vec3(0.035, 0.045, 0.055);

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void fragment() {
	vec4 panel = COLOR;
	vec2 o = SCREEN_PIXEL_SIZE * 7.0;
	vec3 behind = textureLod(screen_texture, SCREEN_UV, blur_lod).rgb * 0.36;
	behind += textureLod(screen_texture, SCREEN_UV + vec2(o.x, o.y), blur_lod + 0.7).rgb * 0.16;
	behind += textureLod(screen_texture, SCREEN_UV + vec2(-o.x, o.y), blur_lod + 0.7).rgb * 0.16;
	behind += textureLod(screen_texture, SCREEN_UV + vec2(o.x, -o.y), blur_lod + 0.7).rgb * 0.16;
	behind += textureLod(screen_texture, SCREEN_UV + vec2(-o.x, -o.y), blur_lod + 0.7).rgb * 0.16;
	float luminance = dot(behind, vec3(0.2126, 0.7152, 0.0722));
	behind = mix(vec3(luminance), behind, saturation);
	vec3 glass = mix(behind, panel.rgb, clamp(panel.a, 0.0, 1.0));
	// 上沿冷光与下沿压暗：让面板像一块有厚度的烟玻璃，而不是平涂色块。
	float y = clamp(UV.y, 0.0, 1.0);
	glass += sheen * (1.0 - smoothstep(0.0, 0.45, y));
	glass *= mix(1.0, 0.88, smoothstep(0.55, 1.0, y));
	glass += (hash(FRAGCOORD.xy) - 0.5) * grain;
	COLOR = vec4(max(glass, vec3(0.0)), smoothstep(0.0, 0.03, panel.a));
}
