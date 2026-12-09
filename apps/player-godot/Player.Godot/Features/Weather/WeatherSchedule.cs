/*
 * 核心职责：天气排程与天气外观表——从世界时间确定性地推出一串天气段（晴、阴、小雪、大雪、暴风雪、冰雾），
 *          每段长度与转移按马尔可夫表抽样；段末 1.5 小时与下一段线性过渡；并按最近 36 小时的降雪历史推算积雪厚度。
 * 交互契约：LookAt(tick) 返回该画面时刻（含过渡）的天气外观；At(tick) 返回当前段、下一段与距转变的小时数；
 *          SnowHistory(tick) 返回 0–1 的近期降雪量（指数衰减累计）。同一种子下结果与调用顺序无关。
 * 约束与禁忌：只是表现层排程，不读取也不推断任何服务端状态；外观数值遵守《界面、特效与音频》的天气预算（小雪 ≤800 粒子、
 *          大雪 ≤2500、暴风雪 ≤6000），大雪时道路仍可读。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Weather;

public sealed class WeatherSchedule
{
    private const double TransitionHours = 1.5;
    private const double HistoryHours = 36;
    private readonly List<Segment> _segments = [];
    private readonly RandomNumberGenerator _random = new() { Seed = 0x4752_4159_4841_5242 };

    public readonly record struct Segment(double Start, double Length, WeatherKind Kind, Vector2 Wind)
    {
        public double End => Start + Length;
    }

    public WeatherSchedule()
    {
        // 序章开场：灰港在小雪里醒来（从 −4 小时开始，让第 0 小时已经下着雪）。
        _segments.Add(new Segment(-4, 9, WeatherKind.LightSnow, PrevailingWind()));
    }

    /// <summary>画面时刻所在的天气段、下一段，以及距下一段开始的小时数。</summary>
    public (Segment Current, Segment Next, double HoursLeft) At(double tick)
    {
        var index = IndexAt(tick);
        var current = _segments[index];
        Extend(current.End + 1);
        return (current, _segments[index + 1], current.End - tick);
    }

    public WeatherLook LookAt(double tick)
    {
        var (current, next, left) = At(tick);
        var look = Look(current.Kind) with { WindDirection = current.Wind };
        var window = Math.Min(TransitionHours, current.Length * 0.4);
        if (left > window) return look;
        var t = Mathf.SmoothStep(0f, 1f, (float)(1.0 - (left / window)));
        return WeatherLook.Lerp(look, Look(next.Kind) with { WindDirection = next.Wind }, t);
    }

    /// <summary>近 36 小时降雪的指数衰减累计（半衰约 8 小时），归一到 0–1：持续大雪半天约 0.8。</summary>
    public float SnowHistory(double tick)
    {
        var sum = 0.0;
        for (var hour = 0; hour <= HistoryHours; hour++)
            sum += LookAt(tick - hour).Snowfall * Math.Pow(0.917, hour);
        return (float)(1.0 - Math.Exp(-sum / 3.2));
    }

    /// <summary>天气外观表。比例项以 1 为不变；雾为深度雾的最大浓度与起止距离；Frost/Wetness 为全局材质参数基准。</summary>
    public static WeatherLook Look(WeatherKind kind) => kind switch
    {
        // 晴：低太阳的冷光，阴影清楚，远处只有薄薄的空气透视。
        WeatherKind.Clear => new(1.12f, 0.92f, 1f, -0.04f, 0.05f, 900f, 9000f, 0.65f, new Color(0.74f, 0.79f, 0.86f),
            0.32f, 0f, 0f, 0.22f, 0f, Vector2.Zero, 0.12f, 0.12f, 0f),
        // 阴：铅灰云层压低直射光，影子变淡，漫射光抬高。
        WeatherKind.Overcast => new(0.5f, 1.14f, 0.55f, 0.06f, 0.16f, 520f, 6000f, 1.2f, new Color(0.7f, 0.73f, 0.77f),
            0.86f, 0.3f, 0.02f, 0.4f, 0f, Vector2.Zero, 0.22f, 0.2f, 0f),
        // 小雪：常态的细雪，远景发白但轮廓清楚。
        WeatherKind.LightSnow => new(0.42f, 1.16f, 0.45f, 0.08f, 0.3f, 300f, 4200f, 1.6f, new Color(0.78f, 0.81f, 0.85f),
            0.92f, 0.45f, 0.22f, 0.45f, 0.05f, Vector2.Zero, 0.2f, 0.3f, 0f),
        // 大雪：能见度明显下降（约 2 公里外只剩剪影），道路仍可读。
        WeatherKind.HeavySnow => new(0.26f, 1.1f, 0.3f, 0.12f, 0.52f, 150f, 2400f, 2.3f, new Color(0.82f, 0.85f, 0.88f),
            1f, 0.72f, 0.62f, 0.62f, 0.3f, Vector2.Zero, 0.16f, 0.45f, 0f),
        // 暴风雪：风雪遮天，近处横飞的雪与贴地雪流；城区与热区仍能辨认。
        WeatherKind.Blizzard => new(0.14f, 1.02f, 0.18f, 0.16f, 0.68f, 70f, 1300f, 3.0f, new Color(0.84f, 0.87f, 0.9f),
            1f, 1f, 1f, 1f, 1f, Vector2.Zero, 0.12f, 0.72f, 0f),
        // 冰雾：无风的低温浓雾，钻石尘在光里闪；远景只留剪影与一个光点。
        _ => new(0.6f, 1.08f, 0.5f, 0.1f, 0.62f, 90f, 1500f, 3.4f, new Color(0.8f, 0.84f, 0.88f),
            0.6f, 0.2f, 0.06f, 0.08f, 0f, Vector2.Zero, 0.3f, 0.65f, 0f),
    };

    private static (WeatherKind Kind, float Weight)[] Transitions(WeatherKind from) => from switch
    {
        WeatherKind.Clear => [(WeatherKind.Overcast, 0.5f), (WeatherKind.LightSnow, 0.3f), (WeatherKind.IceFog, 0.2f)],
        WeatherKind.Overcast => [(WeatherKind.Clear, 0.3f), (WeatherKind.LightSnow, 0.5f), (WeatherKind.IceFog, 0.2f)],
        WeatherKind.LightSnow => [(WeatherKind.Overcast, 0.35f), (WeatherKind.HeavySnow, 0.4f), (WeatherKind.Clear, 0.25f)],
        WeatherKind.HeavySnow => [(WeatherKind.LightSnow, 0.5f), (WeatherKind.Blizzard, 0.3f), (WeatherKind.Overcast, 0.2f)],
        WeatherKind.Blizzard => [(WeatherKind.HeavySnow, 0.7f), (WeatherKind.LightSnow, 0.3f)],
        _ => [(WeatherKind.Clear, 0.5f), (WeatherKind.Overcast, 0.5f)],
    };

    private static (float Min, float Max) Duration(WeatherKind kind) => kind switch
    {
        WeatherKind.Clear => (4f, 9f),
        WeatherKind.Overcast => (3f, 8f),
        WeatherKind.LightSnow => (3f, 7f),
        WeatherKind.HeavySnow => (2f, 5f),
        WeatherKind.Blizzard => (2f, 4f),
        _ => (2f, 4f),
    };

    private int IndexAt(double tick)
    {
        Extend(tick);
        if (tick < _segments[0].Start) return 0;
        // 段数很少（一周约 40 段），线性查找即可。
        for (var i = _segments.Count - 1; i >= 0; i--)
            if (_segments[i].Start <= tick) return i;
        return 0;
    }

    private void Extend(double tick)
    {
        while (_segments[^1].End <= tick + 1)
        {
            var last = _segments[^1];
            var kind = Pick(Transitions(last.Kind));
            var (min, max) = Duration(kind);
            _segments.Add(new Segment(last.End, Math.Round(_random.RandfRange(min, max), 1), kind, PrevailingWind()));
        }
    }

    private WeatherKind Pick((WeatherKind Kind, float Weight)[] options)
    {
        var roll = _random.Randf();
        foreach (var (kind, weight) in options)
        {
            if (roll < weight) return kind;
            roll -= weight;
        }
        return options[^1].Kind;
    }

    /// <summary>盛行西风（吹向 +X、略偏南，与地表分区的迎风/背风坡一致），每段在 ±35° 内摆动。</summary>
    private Vector2 PrevailingWind()
    {
        var angle = Mathf.DegToRad(12f + _random.RandfRange(-35f, 35f));
        return new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
    }
}
