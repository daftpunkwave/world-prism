/*
 * 核心职责：会话层音频 provider——按冬季首版规格播放三层环境（底层风雪、城市中层中继与泵、生活顶层）、暴风雪层与冬季主题音乐，
 *          为界面按钮自动挂接点击/悬停/开关音效，并实现 IAudioPort 供功能播放提示音（建造、派遣、存档、交谈等）。
 * 交互契约：音效清单读自 Assets/audio/audio-manifest.json（缺失时按约定路径查找，文件不存在则静默）；
 *          环境层音量每帧按画面合成：底层随风强与降雪，城市中层随中继读数（“热有声音”）且拉远时减弱，生活层只在镜头贴近城区时出现，
 *          暴风雪层随天气风暴感；寒冷的暴风雪与夜里依次抽掉生活层与城市中层（“冷是安静”）。交谈时压低音乐。
 *          音量、失焦静音来自玩家偏好；减少动效偏好不影响声音。
 * 约束与禁忌：声音只是表现，不读写任何规则数据；不在客户端合成或预测世界事件的声音；所有循环素材必须无缝。
 */
using System;
using System.Collections.Generic;
using Godot;
using WorldPrism.Player.Core.Ports;
using WorldPrism.Player.Godot.Host.Composition;
using WorldPrism.Player.Godot.Host.Contracts;

namespace WorldPrism.Player.Godot.Features.Audio;

public sealed class AudioProvider : IClientProvider, IAudioPort
{
    private AudioNode _node = null!;
    private AudioMixer _mixer = null!;
    private IPreferencePort _preferences = null!;
    private readonly List<IDisposable> _subscriptions = [];
    private IDisposable? _conversationDuck;
    private string? _relayLevel;

    public void Start(ProviderContext context)
    {
        _preferences = context.Require<IPreferencePort>(CapabilityIds.Preferences);
        var session = context.Require<ISessionServices>(CapabilityIds.Session);
        var stage = context.Require<IWorldStage>(CapabilityIds.Stage);
        var camera = context.Require<ICameraPort>(CapabilityIds.Camera);
        var selection = context.Require<ISelectionPort>(CapabilityIds.Selection);
        _mixer = new AudioMixer();
        _mixer.ApplyPreferences(_preferences.Current);
        _subscriptions.Add(_preferences.Subscribe(_mixer.ApplyPreferences));
        _node = new AudioNode(AudioCatalog.Load(), _mixer, stage, camera, context.Slots) { Name = "Audio" };
        context.WorldRoot.AddChild(_node);
        // 中继读数：城市中层的低频随它起伏；读数等级变化（稳定 ↔ 吃紧 ↔ 危急）时给一声继电器切换（“热有声音”）。
        _subscriptions.Add(session.Projection.Subscribe(state =>
        {
            if (state.Projection.Meters is not { } meters)
            {
                _node.Relay = 0.6f;
                return;
            }
            _node.Relay = meters.RelayStability.Value / 100f;
            var level = meters.RelayStability.Level.ToString();
            if (_relayLevel is not null && _relayLevel != level) Play("sfx.relay.shift", -2f);
            _relayLevel = level;
        }));
        // 交谈时压低音乐，并在打开时给一声短促的无线电咔哒。
        _subscriptions.Add(selection.SubscribeConversation(target =>
        {
            if (target is null)
            {
                _conversationDuck?.Dispose();
                _conversationDuck = null;
                return;
            }
            _conversationDuck ??= _mixer.Duck();
            Play("sfx.radio.open", -4f);
        }));
        context.Provide<IAudioPort>(this);
    }

    public void Play(string cueId, float volumeDb = 0f) => _node.Play(cueId, volumeDb);

    public void PlayAt(string cueId, Vector3 position, float volumeDb = 0f) => _node.PlayAt(cueId, position, volumeDb);

    public IDisposable Duck() => _mixer.Duck();

    public void Dispose()
    {
        _conversationDuck?.Dispose();
        foreach (var subscription in _subscriptions) subscription.Dispose();
        if (GodotObject.IsInstanceValid(_node)) _node.QueueFree();
    }
}
