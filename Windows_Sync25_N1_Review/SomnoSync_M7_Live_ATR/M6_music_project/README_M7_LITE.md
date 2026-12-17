> **历史阶段文档。** 当前运行入口、兜底行为和验收状态以 [Phase 5.1 统一入口](../START_HERE_CN.md) 为准。此文件的测试数量和未实现清单只代表当时阶段。

# SomnoSync M7 Lite — Phase 2 Integrated Prototype

## Frozen responsibility boundary

**Python decides WHAT to play and WHEN to schedule it. Max/MSP decides HOW it sounds.**

Python:
- EEG stage gating and Arousal smoothing
- W/N1 parameter interpolation
- note selection/deletion, density, MIDI velocity and duration
- four-bar phrase generation
- deciding when new melody is prohibited
- choosing a fallback instruction

Max/MSP:
- synth/sample playback
- envelopes and note release
- LPF, gain, reverb
- Pad and pink-noise mixing
- audio crossfades, output limiting and calibrated acoustic output

Python does not implement DSP. Max/MSP must not recompose, delete notes or independently invent melody.

## Four modules

- `m7/m7_config.py`: load and validate `config/m7_adaptive_bounds.json`
- `m7/m7_generator.py`: generate a four-bar MIDI phrase from the W master and role map
- `m7/m7_controller.py`: accept EEG frames, apply stage dwell and Arousal smoothing, return parameter decisions
- `m7/m7_fallback.py`: return safe playback instructions for W/N1 generation failures and unknown/deep-sleep states

## Scheme A protected notes

- 28 score-event IDs per A/B/C theme statement
- 4 selected C-section octave reinforcement events
- all 14 CODA melody events
- total protected melody events: 102

At the N1 endpoint, the generated note-on start/pitch selection matches the selected v6 reference:
- melody 102/102
- chords 269/269
- bass 27/27

The runtime generator does not load v6. The v6 MIDI is used only by offline tests.

## Four-bar window

The W master is 3/4 at 80 BPM. Four bars = 9 seconds.
The 120-second source yields 13 full windows and a final 3-second tail.

## EEG frame contract

```python
{
    "stage": "N1",
    "confidence": 0.82,
    "arousal": 0.48,
    "signal_valid": True,
    "veto": False,
    "timestamp": 123.0
}
```

`timestamp` must be monotonic seconds. Call `controller.update(frame)` for each frame.
Call `controller.check_stale(now_s)` from the host loop if frames stop arriving.
The caller is responsible for submitting a generated phrase only at the actual
four-bar playback boundary.

## Controller decision modes

- `DYNAMIC`: W/N1 confirmed; use returned parameters to generate the next phrase
- `STOP_MELODY`: confirmed N2/N3/REM; no new melody
- `SAFE`: veto, unknown/low confidence, invalid signal or stale EEG
- `HOLD`: no new frame yet, but the most recent frame remains fresh

## Fallback policy

- confirmed W + generator failure -> W preset MIDI
- confirmed N1 + generator failure -> N1 v6 preset MIDI
- UNKNOWN after N1 -> hold current soft profile; after 30 s fade to safe silence
- UNKNOWN after N2/N3/REM -> keep Pad + pink noise; after 30 s fade to safe silence
- N2/N3/REM -> never start W/N1 melodic fallback
- UNKNOWN -> never jump to W

`decide_fallback()` returns an instruction. It does not itself play MIDI or perform
audio fades; Max/MSP executes the audio action.

## Run tests

From `M6_music_project`:

```bash
python -m unittest discover -s tests -p "test_m7_*.py" -v
```

Expected: 31 tests pass.

## Current scope and limitations

Implemented and offline-tested:
- config loading and validation
- four-bar phrase generation from W
- scheme A core-anchor protection
- W / midpoint / N1 MIDI output
- event-selection regression against v6
- stage dwell and Arousal moving-average smoothing
- N2/N3/REM melody stop policy
- UNKNOWN/veto/stale handling and fallback routing

Not yet implemented:
- live event queue with note-off continuity across phrase boundaries
- actual double-buffered playback commit
- OpenBCI/Phase O live stream adapter
- OSC/Max/MSP bridge and audible DSP
- physical SPL calibration and end-to-end audio latency measurement

The offline MIDI phrase clips are a generation prototype, not yet a continuous
real-time audio playback system.
