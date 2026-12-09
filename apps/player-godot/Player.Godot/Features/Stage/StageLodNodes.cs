/*
 * 核心职责：舞台内部的小型节点——按镜头远近分级的阴影与反射（ShadowLod）、中低档林块阴影分级（ScatterShadowLod）、旗面随风摆动（FlagFlutter）。
 * 交互契约：由 GrayharborStageProvider 创建并挂在舞台根下；只读镜头位置与舞台风强，按画质档调整渲染设置。
 * 约束与禁忌：只改渲染与动画，不影响任何读数或世界结果。
 */
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;

namespace WorldPrism.Player.Godot.Features.Stage;

/// <summary>
/// 远近分级：拉近（街区）用画质档的完整设置；拉远到全城视角时（仅高档）阴影降为 2 级分割并缩短距离、关闭屏幕空间反射——
/// 斜俯视远景里反射几乎看不见，4 级阴影的远端只占几个像素，两项合计约 7 ms；远景层次由 SSAO 与雾补足。
/// 近景时阴影距离随镜头高度连续变化（街区约 250 米、贴近街道约 170 米）：阴影级联只覆盖画面真正需要的深度，
/// 远端级联不再重画几百座看不清影子的房屋（街区视角阴影通道约占 260 万三角形）。
/// </summary>
public sealed partial class ShadowLod(DirectionalLight3D sun, global::Godot.Environment environment) : Node
{
    private GraphicsQuality _quality = GraphicsQuality.High;
    private bool _far;

    /// <summary>画质档变化后重新套用当前远近状态（ApplyGraphics 已把阴影重置为该档的近景设置）。</summary>
    public void Configure(GraphicsQuality quality)
    {
        _quality = quality;
        Apply(_far);
    }

    public override void _Process(double delta)
    {
        if (GetViewport()?.GetCamera3D() is not { } camera) return;
        var height = camera.GlobalPosition.Y;
        // 滞回：高于 300 m 进入远景档，低于 240 m 回到近景档，避免在阈值附近来回切换。
        var far = _far ? height > 240f : height > 300f;
        if (far != _far) Apply(far);
        if (_far && _quality == GraphicsQuality.High) return;
        var (minimum, maximum) = _quality switch { GraphicsQuality.Low => (150f, 200f), GraphicsQuality.Medium => (160f, 280f), _ => (170f, 360f) };
        var wanted = Mathf.Clamp((height * 2.2f) + 60f, minimum, maximum);
        if (Mathf.Abs(wanted - sun.DirectionalShadowMaxDistance) > 12f) sun.DirectionalShadowMaxDistance = wanted;
    }

    private void Apply(bool far)
    {
        _far = far;
        if (_quality != GraphicsQuality.High) return;
        sun.DirectionalShadowMode = far ? DirectionalLight3D.ShadowMode.Parallel2Splits : DirectionalLight3D.ShadowMode.Parallel4Splits;
        sun.DirectionalShadowMaxDistance = far ? 300f : 360f;
        environment.SsrEnabled = !far;
    }
}

/// <summary>中低档的林块阴影：每 0.4 秒按镜头距离只让阴影距离内、本来就投影的散布块投影（块为 128 米格，按包围盒中心计算）。</summary>
public sealed partial class ScatterShadowLod(IReadOnlyList<MultiMeshInstance3D> chunks, DirectionalLight3D sun) : Node
{
    private double _timer;

    public bool Enabled { get; set; }

    public override void _Process(double delta)
    {
        if (!Enabled) return;
        _timer -= delta;
        if (_timer > 0) return;
        _timer = 0.4;
        if (GetViewport()?.GetCamera3D() is not { } camera) return;
        var origin = camera.GlobalPosition;
        // 阴影距离从相机算起；块的半对角约 90 米，留出余量避免边缘的树影突然出现。
        var reach = sun.DirectionalShadowMaxDistance + 90f;
        foreach (var chunk in chunks)
        {
            if (!chunk.HasMeta("base_shadow") || (int)chunk.GetMeta("base_shadow") == (int)GeometryInstance3D.ShadowCastingSetting.Off) continue;
            var want = chunk.GetAabb().GetCenter().DistanceTo(origin) < reach ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off;
            if (chunk.CastShadow != want) chunk.CastShadow = want;
        }
    }
}

/// <summary>旗面摆动：只改变旗面朝向与轻微起伏，不影响任何读数。</summary>
public sealed partial class FlagFlutter : Node
{
    private double _time = GD.Randf() * 10;

    public override void _Process(double delta)
    {
        // 风越大摆得越快、幅度越大（暴风雪时旗面几乎被扯平、高频抖动）。
        var wind = StageEffects.Wind;
        _time += delta * Mathf.Lerp(0.7f, 2.4f, wind);
        if (GetParent() is Node3D cloth)
        {
            var swing = Mathf.Lerp(0.18f, 0.5f, wind);
            cloth.Rotation = new Vector3(Mathf.Sin((float)_time * 2.1f) * 0.05f, Mathf.Sin((float)_time * 1.3f) * swing, Mathf.Sin((float)_time * 2.9f) * Mathf.Lerp(0.03f, 0.09f, wind));
        }
    }
}
