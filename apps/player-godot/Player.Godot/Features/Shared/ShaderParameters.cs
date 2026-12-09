/*
 * 核心职责：给着色器材质写入可能缺失的贴图参数。
 * 交互契约：贴图为 null 时写入空 Variant，着色器使用该采样器的 hint 默认值；不为缺失贴图伪造替代内容。
 * 约束与禁忌：只做参数写入，不加载资源。
 */
using Godot;

namespace WorldPrism.Player.Godot.Features.Shared;

public static class ShaderParameters
{
    public static void SetTexture(this ShaderMaterial material, string name, Texture? texture) =>
        material.SetShaderParameter(name, texture is null ? default : Variant.From(texture));
}
