/*
 * 核心职责：音频的跨功能契约——功能模块按稳定的音效 ID 播放提示音（界面、建造、派遣、存档等），并可临时压低音乐。
 * 交互契约：音频 provider 实现 IAudioPort；Play 的 cue ID 取自 Assets/audio/audio-manifest.json（如 "ui.confirm"、"sfx.build.place"）；
 *          PlayAt 在世界位置播放带距离衰减的单声道音效；Duck 返回句柄，释放后恢复音乐音量（交谈、表决等场合）。
 *          音频功能缺席时调用方应把端口视为可选（TryRequire），没有声音不影响任何玩法。
 * 约束与禁忌：声音只说明状态，不传递画面与文字之外的信息；不在这里定义音量偏好（偏好在 PlayerPreferences）。
 */
using System;
using Godot;

namespace WorldPrism.Player.Godot.Host.Contracts;

public interface IAudioPort
{
    /// <summary>播放界面或非空间化音效；未知 ID 静默忽略。</summary>
    void Play(string cueId, float volumeDb = 0f);

    /// <summary>在世界坐标处播放空间化音效（单声道、按距离衰减）。</summary>
    void PlayAt(string cueId, Vector3 position, float volumeDb = 0f);

    /// <summary>压低音乐（−9 dB），句柄释放后恢复；可叠加。</summary>
    IDisposable Duck();
}
