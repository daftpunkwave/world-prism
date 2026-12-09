// 核心职责：模态遮罩——模糊并压暗背后的画面，叠加冷色与四周暗角，把注意力收拢到居中的面板。
// 交互契约：挂在全屏 ColorRect 上；ColorRect 的颜色 alpha 控制整体淡入（0..1），UV 覆盖全屏。
// 约束与禁忌：只读 hint_screen_texture；不改变任何场景状态；减少动效时由调用方直接把 alpha 设为 1。
shader_type canvas_item;

uniform sampler2D screen_texture : hint_screen_texture, filter_linear_mipmap;
uniform float blur_lod : hint_range(0.0, 6.0) = 2.6;
uniform float dim : hint_range(0.0, 1.0) = 0.62;
uniform vec3 tint = vec3(0.02, 0.03, 0.04);

void fragment() {
	vec3 behind = textureLod(screen_texture, SCREEN_UV, blur_lod).rgb;
	float luminance = dot(behind, vec3(0.2126, 0.7152, 0.0722));
	behind = mix(vec3(luminance), behind, 0.5);
	vec2 c = UV - 0.5;
	float vignette = smoothstep(0.25, 0.85, length(c * vec2(1.3, 1.0)));
	vec3 color = mix(behind * (1.0 - dim), tint, 0.35) * (1.0 - vignette * 0.55);
	COLOR = vec4(color, COLOR.a);
}
