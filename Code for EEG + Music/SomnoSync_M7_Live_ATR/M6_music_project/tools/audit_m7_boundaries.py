"""Reproduce the two Phase 5.1 MIDI boundary findings, without audio or UDP.

Run from M6_music_project: python tools/audit_m7_boundaries.py
Generated MIDI files live only in a temporary directory. The saved report and
short event trace contain the evidence needed to reproduce the findings.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

import mido

from m7.m7_config import load_m7_config
from m7.m7_generator import generate_phrase, prepare_master
from run_m7 import ReplaySession

PARAMETERS = ("melody_density", "velocity_scale", "duration_scale", "chord_density", "cutoff_hz")


def midi_facts(path):
    """Decode written MIDI independently of the generator's reported counts."""
    midi = mido.MidiFile(str(path))
    onsets, counts = [], Counter()
    for track in midi.tracks:
        name = next((m.name for m in track if m.type == "track_name"), "meta")
        tick = 0
        for message in track:
            tick += message.time
            if message.type == "note_on" and message.velocity > 0:
                counts[name] += 1
                onsets.append((name, tick, message.note, message.channel))
    return {"bytes": path.stat().st_size, "length_s": midi.length,
            "note_on_count": len(onsets), "tracks": dict(counts),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}, onsets


def midi_event_differences(old_path, new_path):
    def absolute_messages(path):
        messages = []
        for index, track in enumerate(mido.MidiFile(str(path)).tracks):
            tick = 0
            for message in track:
                tick += message.time
                fields = message.dict()
                fields.pop("time")
                messages.append({"track_index": index, "absolute_tick": tick, **fields})
        return messages
    return [{"historical": old, "current": new}
            for old, new in zip_longest(absolute_messages(old_path), absolute_messages(new_path))
            if old != new]


def audit_boundaries(project=PROJECT):
    project = Path(project).resolve()
    config = load_m7_config(project / "config/m7_adaptive_bounds.json")
    master = prepare_master(config)
    assets = (config.source_w, config.role_map, config.skeleton,
              config.fallback_path("N1"), project / "source/M6_N1_v10_regression_only.mid")
    before = {str(p.relative_to(project)): hashlib.sha256(p.read_bytes()).hexdigest() for p in assets}
    bounds = config.raw["music_bounds"]
    parameters = {label: {key: bounds[key]["N1"] + u * (bounds[key]["W"] - bounds[key]["N1"])
                          for key in PARAMETERS}
                  for label, u in (("W", 1.0), ("MID", 0.5), ("N1", 0.0))}
    core_ids = set(config.raw["anchor_policy"]["core_score_event_ids"])
    source_first = [e for e in master.events if e.track_name == "M6_W_Melody"
                    and e.start_tick < master.phrase_duration_tick]
    protected_first = [e for e in source_first if e.section in {"A", "B", "C"}
                       and e.score_skeleton_event_id and int(e.score_skeleton_event_id) in core_ids]
    protected_keys = {(e.start_tick, e.pitch, e.channel) for e in protected_first}
    cases = {}
    with tempfile.TemporaryDirectory(prefix="m7_boundary_audit_") as temp:
        for label, params in parameters.items():
            path = Path(temp) / f"m7_phrase00_{label}.mid"
            result = generate_phrase(config, 0, params, prepared=master, output_path=path)
            facts, onsets = midi_facts(path)
            melody = {(tick, pitch, channel) for name, tick, pitch, channel in onsets if "Melody" in name}
            historical = project / "outputs/m7_smoke_test" / path.name
            historical_facts, historical_onsets = midi_facts(historical)
            cases[label] = {"requested_melody_density": params["melody_density"],
                           "melody_note_ons": len(melody),
                           "chord_note_ons": sum(n for name, n in facts["tracks"].items() if "Chord" in name),
                           "bass_note_ons": sum(n for name, n in facts["tracks"].items() if "Bass" in name),
                           "actual_melody_density": len(melody) / len(source_first),
                           "protected_retained": len(protected_keys & melody),
                           "protected_retention_rate": len(protected_keys & melody) / len(protected_keys),
                           "missing_protected_onsets": sorted(protected_keys - melody),
                           "generator_count_matches_midi": result["melody_events_in_phrase"] == len(melody),
                           "historical_comparison": {
                               "onsets_identical": historical_onsets == onsets,
                               "bytes_identical": historical.read_bytes() == path.read_bytes(),
                               "historical_midi": historical_facts,
                               "absolute_message_differences": midi_event_differences(historical, path)},
                           "written_midi": facts}
        tail_path = Path(temp) / "phrase_13.mid"
        tail = generate_phrase(config, 13, parameters["N1"], prepared=master, output_path=tail_path)
        tail_facts, _ = midi_facts(tail_path)
        tail_identical = tail_path.read_bytes() == (project / "outputs/m7_smoke_test/n1_rolling_windows/phrase_13.mid").read_bytes()

    # Exercise the actual runner and its PhraseBoundaryQueue. The configured
    # 30-second stage dwell is preserved; only the EEG input is synthetic N1.
    frames = [{"timestamp": float(t), "stage": "N1", "confidence": 0.95,
               "arousal": 0.35, "signal_valid": True, "veto": False,
               "input_source": "synthetic_boundary_audit"} for t in range(130)]
    session = ReplaySession(config, frames, duration_s=129.0)
    snapshots = {}
    pop_due = session.queue.pop_due

    def observed_pop_due(tick, **kwargs):
        events = pop_due(tick, **kwargs)
        if tick in {34320, 35200}:
            snapshots[str(tick)] = session.queue.status()
        return events

    session.queue.pop_due = observed_pop_due
    summary = session.run()
    last_id = "cycle0:generated:M6_W_Melody:194"
    last_note = [e for e in session.notes if e["source_event_id"] == last_id]
    crossing = [e for e in session.notes if 33880 <= e["tick"] <= 35200]
    at_loop = [e for e in session.notes if e["tick"] == master.source_duration_tick]
    window_keys = ("phrase_index", "cycle", "source_phrase_index", "boundary_s", "duration_s",
                   "mode", "confirmed_stage", "origin", "melody_events", "note_events")
    windows = [{key: row[key] for key in window_keys} for row in session.phrases
               if row["phrase_index"] in {12, 13, 14}]
    trace = {"description": "Actual ReplaySession queue dispatches; synthetic N1, no OSC connection.",
             "ticks_per_beat": master.ticks_per_beat, "tempo_us_per_beat": master.tempo_us_per_beat,
             "windows": windows, "queue_after_dispatch": snapshots,
             "events_115_5_to_120_s": crossing}
    report = {
        "audit_version": "M7_Phase5_1", "status": "PENDING",
        "scope": "Symbolic MIDI and actual Python runner/queue; not Max DSP or listening validation.",
        "source_sha256": before,
        "clock": {"bpm": 60000000 / master.tempo_us_per_beat, "time_signature": [3, 4],
                  "ticks_per_beat": master.ticks_per_beat, "phrase_ticks": master.phrase_duration_tick,
                  "phrase_seconds": config.phrase_seconds, "source_ticks": master.source_duration_tick,
                  "source_seconds": mido.tick2second(master.source_duration_tick, master.ticks_per_beat, master.tempo_us_per_beat)},
        "protection": {"core_score_ids": sorted(core_ids), "core_score_id_count": len(core_ids),
                       "protected_melody_events_full_source": master.master_validation["protected_melody_events"],
                       "protected_by_section": master.master_validation["protected_by_section"],
                       "first_phrase_source_notes": len(source_first), "first_phrase_protected_notes": len(protected_first),
                       "first_phrase_hard_density_floor": len(protected_first) / len(source_first)},
        "first_phrase": cases,
        "tail": {"source_phrase_index": 13, "start_s": tail["start_s"], "end_s": tail["end_s"],
                 "window_duration_s": tail["duration_s"], "window_duration_ticks": tail["window_duration_tick"],
                 "partial_final_window": tail["partial_final_window"], "new_note_ons": len(tail["events"]),
                 "standalone_midi": tail_facts, "historical_clip_identical": tail_identical,
                 "window_role": "sustain_only_tail", "sustaining_note_events": last_note,
                 "next_cycle_start_s": windows[-1]["boundary_s"],
                 "standalone_midi_warning": "41-byte file has no note attacks and length 0. Its 3-second scheduling window is external metadata; do not concatenate clips by MidiFile.length."},
        "runner": {key: summary[key] for key in ("replay_duration_s", "phrase_windows", "note_ons", "note_offs",
                    "unpaired_note_ids", "duplicate_note_ons", "udp_bytes_sent", "errors", "queue_final")},
    }
    checks = {
        "scheme_A_28_core_ids_and_102_occurrences": len(core_ids) == 28 and master.master_validation["protected_melody_events"] == 102,
        "first_phrase_decoded_melody_counts_13_11_10": [cases[s]["melody_note_ons"] for s in ("W", "MID", "N1")] == [13, 11, 10],
        "first_phrase_all_10_protected_onsets_retained": all(c["protected_retained"] == 10 and not c["missing_protected_onsets"] for c in cases.values()),
        "first_phrase_decoded_chord_counts_24_each": all(c["chord_note_ons"] == 24 for c in cases.values()),
        "first_phrase_onsets_match_original_smoke_artifacts": all(c["historical_comparison"]["onsets_identical"] and c["generator_count_matches_midi"] for c in cases.values()),
        "tail_is_3_seconds_with_zero_new_attacks": tail["duration_s"] == 3.0 and tail["partial_final_window"] and len(tail["events"]) == 0,
        "tail_standalone_41_bytes_length_zero": tail_facts["bytes"] == 41 and tail_facts["note_on_count"] == 0 and tail_facts["length_s"] == 0 and tail_identical,
        "last_C4_on_115_5_off_120": [(e["kind"], e["tick"], e["pitch"]) for e in last_note] == [("note_on", 33880, 60), ("note_off", 35200, 60)],
        "queue_keeps_tail_voice_at_117": snapshots.get("34320", {}).get("active_note_count") == 1 and snapshots.get("34320", {}).get("next_event_tick") == 35200,
        "actual_runner_windows_108_117_120": [(w["boundary_s"], w["duration_s"]) for w in windows] == [(108.0, 9.0), (117.0, 3.0), (120.0, 9.0)],
        "loop_boundary_off_before_on_at_120": [(e["kind"], e["pitch"]) for e in at_loop] == [("note_off", 60), ("note_on", 64)],
        "no_late_dispatch_in_boundary_trace": all(e["dispatch_tick"] == e["tick"] for e in crossing),
        "runner_pairs_balanced_no_errors": summary["note_ons"] > 0 and summary["unpaired_note_ids"] == 0 and summary["duplicate_note_ons"] == 0 and not summary["errors"],
        "audit_has_no_audio_or_udp": summary["udp_bytes_sent"] == 0 and session.bridge is None,
        "source_assets_unchanged": all(hashlib.sha256(p.read_bytes()).hexdigest() == before[str(p.relative_to(project))] for p in assets),
    }
    report["checks"] = checks
    report["status"] = "PASS" if all(checks.values()) else "FAIL"
    return report, trace


def render_markdown(report):
    rows = []
    for label, case in report["first_phrase"].items():
        rows.append(f"| {label} | {case['requested_melody_density']:.5f} | {case['melody_note_ons']} | {case['actual_melody_density']:.4%} | {case['protected_retained']}/10 | {case['chord_note_ons']} | {case['written_midi']['bytes']} B |")
    passed = sum(report["checks"].values())
    return f"""# M7 Phase 5.1 MIDI 边界审计

结果：**{report['status']}，{passed}/{len(report['checks'])} 项检查通过**。重新生成临时 MIDI 并回读事件，同时执行真实 `ReplaySession` 和 `PhraseBoundaryQueue`。本审计检查符号事件与调度，Max DSP 与实听未执行。

## 1. 第 13 窗为什么只有 41 字节

当前母版为 **80 BPM、3/4、每 4 小节 9 秒，整曲 120 秒**。第 0–12 窗各 9 秒，第 13 窗覆盖 **117–120 秒**，是剩余 3 秒的延音窗口。

| 位置 | 实际调度与事件 |
| --- | --- |
| 第 12 窗，108–117 秒 | 115.5 秒发出 C4（MIDI 60）的 note_on；结束时间为 120 秒 |
| 第 13 窗，117–120 秒 | 没有新 note_on；117 秒队列仍有 1 个活动音，下一事件为 120 秒的 note_off |
| 120 秒循环边界 | 先关闭上一轮 C4，再发出下一轮 E4（MIDI 64）；下一轮第 0 窗从 120 秒开始 |

`phrase_13.mid` 回读为 **41 字节、0 个 note_on、`MidiFile.length == 0`**。它仅记录该窗口新产生的事件，不包含上一窗口已启动的音符，也不自行编码 3 秒等待。3 秒来自 runner 的 `window_duration_tick=880`；曲尾 C4 的 note_off 由共享队列保留。因此，**不能将这些独立 MIDI 按各自文件时长顺次拼接**。本次没有删除尾窗、补写重复 C4，或把循环错误地延到 126 秒。

这里只证明 Python 没有插入额外的静默窗口；音源的包络、衰减、音频设备以及听感仍需 Max 真机验证。

## 2. 首句三档文件为何体积接近

| 档位 | 请求密度 | 实际旋律音数 | 实际密度 | 保护音保留 | 和弦音数 | 文件体积 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(rows)}

首句共有 13 个旋律音，方案 A 锁定其中 10 个，硬下限为 **10/13 = 76.9231%**。可删音只有 3 个，故 W→MID→N1 实际减少 0、2、3 个音。该句的 24 个和弦音均保留，文件体积接近符合事件差异，不能用字节差代替密度检查。

配置中的 N1 `melody_density=0.5231` 是全曲端点标定值。当前生成器在各窗口内按照“已保护音 + 可选音配额”插值，并不强制每个窗口都降到 52.31%。全曲保护仍为 **28 个核心乐谱 ID**，在 A/B/C 段展开并加上已选八度加强与完整 CODA，共 **102 个受保护旋律事件**。本次未修改保护表、旋律素材或生成规则。

## 3. 证据与复现

- `midi_boundary_audit.json`：逐项检查、首句统计、源文件 SHA-256 和 runner 汇总。
- `midi_boundary_trace.json`：实际队列的 115.5–120 秒事件、117 秒状态、120 秒 note_off/note_on 顺序。
- 3 个首句临时 MIDI 与原 smoke 文件的全部 note_on（时刻、音高、通道）和文件体积相同；曲尾 MIDI 逐字节相同。
- **历史首句文件并非当前导出器的逐字节快照**：旧文件的和弦 `program_change` 写在 channel 0，当前导出器写在该声部的 channel 1；MID/N1 的少数 note_off 还反映早期时值规则。当前生成器按配置拉长保留音并限制到下一个保留音的起点。审计 JSON 列出了历史与当前的 SHA-256、绝对事件差异，避免将旧 smoke 产物当成新版输出。本次保留历史文件，不更改旋律起点或保护标准。
- runner 使用每秒一帧的**合成 N1 测试输入**，保留原有 30 秒分期稳定要求；不读取生理数据、不发送 UDP、不输出音频。

在 `M6_music_project` 目录执行：

```bash
python -m pip install -r requirements-m7.txt
python tools/audit_m7_boundaries.py
python -m unittest discover -s tests -p test_m7_boundary_audit.py -v
```

脚本返回码为 0 表示全部审计检查通过；任何检查失败均返回非零并写入 `FAIL`。默认输出位于 `reports/m7_phase5_1/`，临时 MIDI 自动清理。
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT / "reports/m7_phase5_1")
    args = parser.parse_args()
    report, trace = audit_boundaries()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, value in (("midi_boundary_audit.json", report), ("midi_boundary_trace.json", trace)):
        (args.output_dir / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.output_dir / "MIDI_BOUNDARY_AUDIT_CN.md").write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({"status": report["status"], "checks_passed": sum(report["checks"].values()),
                      "checks_total": len(report["checks"]), "output_dir": str(args.output_dir)}, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
