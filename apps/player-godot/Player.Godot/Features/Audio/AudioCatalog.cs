/*
 * 核心职责：音频清单——读取 Assets/audio/audio-manifest.json，把稳定的 cue ID 映射到资源路径、类别与是否循环，并按需加载音频流。
 * 交互契约：Load() 读取清单；清单缺失或某条缺失时按约定路径（ambience/amb.*、music/mus.*、sfx/<id>.ogg）兜底查找；
 *          Stream(id) 返回已缓存的 AudioStream（循环条目开启 loop），文件不存在返回 null。
 * 约束与禁忌：运行时用 FileAccess 读取清单，因此清单必须写进导出预设的 include_filter；不在这里播放声音。
 */
using System;
using System.Collections.Generic;
using System.Text.Json;
using Godot;

namespace WorldPrism.Player.Godot.Features.Audio;

public sealed record AudioCue(string Id, string Path, string Kind, bool Loop);

public sealed class AudioCatalog
{
    private const string ManifestPath = "res://Assets/audio/audio-manifest.json";
    private readonly Dictionary<string, AudioCue> _cues = new(StringComparer.Ordinal);
    private readonly Dictionary<string, AudioStream?> _streams = new(StringComparer.Ordinal);

    public int Count => _cues.Count;

    public static AudioCatalog Load()
    {
        var catalog = new AudioCatalog();
        var json = FileAccess.GetFileAsString(ManifestPath);
        if (string.IsNullOrEmpty(json)) return catalog;
        try
        {
            using var document = JsonDocument.Parse(json);
            foreach (var cue in document.RootElement.GetProperty("cues").EnumerateArray())
            {
                var id = cue.GetProperty("id").GetString();
                var path = cue.GetProperty("path").GetString();
                if (string.IsNullOrEmpty(id) || string.IsNullOrEmpty(path)) continue;
                var kind = cue.TryGetProperty("kind", out var k) ? k.GetString() ?? "sfx" : "sfx";
                var loop = cue.TryGetProperty("loop", out var l) && l.ValueKind == JsonValueKind.True;
                catalog._cues[id] = new AudioCue(id, path, kind, loop);
            }
        }
        catch (Exception error)
        {
            GD.PushWarning("[audio] manifest unreadable: " + error.Message);
        }
        GD.Print($"[audio] manifest cues={catalog.Count}");
        return catalog;
    }

    public AudioCue? Cue(string id)
    {
        if (_cues.TryGetValue(id, out var cue)) return cue;
        // 清单缺失时按约定路径兜底。
        var folder = id.StartsWith("amb.", StringComparison.Ordinal) ? "ambience" : id.StartsWith("mus.", StringComparison.Ordinal) ? "music" : "sfx";
        var path = $"res://Assets/audio/{folder}/{id}.ogg";
        if (!ResourceLoader.Exists(path)) return null;
        cue = new AudioCue(id, path, folder == "sfx" ? (id.StartsWith("ui.", StringComparison.Ordinal) ? "ui" : "sfx") : folder, folder != "sfx");
        _cues[id] = cue;
        return cue;
    }

    public AudioStream? Stream(string id)
    {
        if (_streams.TryGetValue(id, out var cached)) return cached;
        AudioStream? stream = null;
        if (Cue(id) is { } cue && ResourceLoader.Exists(cue.Path))
        {
            stream = GD.Load<AudioStream>(cue.Path);
            if (stream is AudioStreamOggVorbis ogg) ogg.Loop = cue.Loop;
            else if (stream is AudioStreamWav wav && cue.Loop) wav.LoopMode = AudioStreamWav.LoopModeEnum.Forward;
        }
        _streams[id] = stream;
        return stream;
    }
}
