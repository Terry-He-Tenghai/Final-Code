"""Add an isolated M7 OSC audio lane to the supplied Max patch JSON."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAIN = ROOT / "初步+接口_M7.maxpat"
VOICE = ROOT / "m7_user_voice.maxpat"
SOURCE = Path('/Users/tenghai/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_j2ap61o8ee8b22_696f/temp/drag/初步+接口(1).maxpat')
M7_RECEIVER = Path('/Users/tenghai/Documents/SomnoSync_M7_Live_ATR/M6_music_project/max/SomnoSync_M7_Receiver.maxpat')


def box(id_, text, x, y, width=110, kind="newobj", **extra):
    return {"box": {"id": id_, "maxclass": kind, "patching_rect": [x, y, width, 22],
                    "text": text, **extra}}


def wire(source, outlet, destination, inlet=0):
    return {"patchline": {"source": [source, outlet], "destination": [destination, inlet]}}


# A targeted outer voice preserves the receiver's overlapping-note FIFO identity.
# Its inner oscillator is the user's unmodified melodyPoly; release supplies its
# original MIDI note-off rather than replacing the sound design.
voice = {"patcher": {
    "fileversion": 1, "appversion": {"major": 9, "minor": 0, "revision": 5,
                                     "architecture": "x64", "modernui": 1},
    "classnamespace": "box", "rect": [100, 100, 700, 450],
    "boxes": [
        box("input", "in 1", 40, 40, 40, numinlets=1, numoutlets=1),
        box("route", "route play release", 40, 90, 135),
        box("unpack", "unpack f f f", 40, 140, 100),
        box("freq", "ftom", 40, 185, 45),
        box("round", "round 1.", 40, 205, 65),
        box("pitch", "i", 40, 225, 30),
        box("velocity", "* 5080.", 150, 185, 65),
        box("clip", "clip 1 127", 150, 225, 80),
        box("on", "pack i i", 40, 275, 75),
        box("off", "pack i 0", 335, 230, 75),
        box("note", "prepend midinote", 40, 315, 110),
        box("synth", "poly~ melodyPoly 1 @steal 0", 40, 355, 205),
        box("level", "*~ 0.25", 40, 390, 65),
        box("output", "out~ 1", 40, 430, 55),
        box("comment", "M7 voice: user's melodyPoly timbre, MIDI note-off on release", 285, 40, 390, kind="comment"),
    ],
    "lines": [wire("input", 0, "route"), wire("route", 0, "unpack"),
              wire("route", 1, "pitch", 1), wire("route", 1, "off"),
              wire("unpack", 0, "freq"), wire("freq", 0, "round"),
              wire("round", 0, "pitch"),
              wire("pitch", 0, "on"),
              wire("unpack", 1, "velocity"), wire("velocity", 0, "clip"),
              wire("clip", 0, "on", 1), wire("on", 0, "note"),
              wire("off", 0, "note"), wire("note", 0, "synth"),
              wire("synth", 0, "level"), wire("level", 0, "output")],
}}
# Route release as a bang to the stored MIDI pitch: its millisecond argument
# belongs to the stock receiver voice, not to this voice's existing envelope.
voice["patcher"]["lines"].remove(wire("route", 1, "pitch", 1))
voice["patcher"]["lines"].remove(wire("route", 1, "off"))
voice["patcher"]["boxes"].append(box("bang", "t b", 335, 185, 35))
voice["patcher"]["lines"].extend([wire("route", 1, "bang"),
                                     wire("bang", 0, "pitch"),
                                     wire("pitch", 0, "off")])
# The pitch must not retrigger note-on during release; use a separate cold
# integer store for note-off while leaving the on-pitch path untouched.
voice["patcher"]["lines"].remove(wire("pitch", 0, "off", 0))
voice["patcher"]["lines"].remove(wire("bang", 0, "pitch"))
voice["patcher"]["boxes"].append(box("offpitch", "i", 335, 185, 30))
voice["patcher"]["lines"].extend([wire("round", 0, "offpitch", 1),
                                     wire("bang", 0, "offpitch"),
                                     wire("offpitch", 0, "off")])
# Max's unpack outputs right-to-left: velocity reaches the cold pack inlet
# before the leftmost frequency is converted to the hot pitch inlet.
VOICE.write_text(json.dumps(voice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

patch = json.loads(SOURCE.read_text(encoding="utf-8"))
p = patch["patcher"]
new = [
    box("m7-title", "M7 OSC | 9000 | manual ARM; original patch remains independent", 3400, 40, 620, kind="comment"),
    box("m7-udp", "udpreceive 9000", 3400, 85, 125),
    box("m7-js", "js m7_user_receiver.js", 3400, 150, 175),
    box("m7-arm", "", 3630, 85, 24, kind="toggle"),
    box("m7-arm-label", "ARM M7 output", 3660, 85, 155, kind="comment"),
    box("m7-arm-msg", "prepend arm", 3630, 115, 95),
    box("m7-arm-init", "loadmess 0", 3800, 85, 95),
    box("m7-test", "localtest", 3860, 115, 75, kind="message"),
    box("m7-stop", "stop", 3940, 115, 60, kind="message"),
    box("m7-status", "route status connection stage phrase cutoff velocity_scale notes arm voices pad_notes", 3820, 200, 520),
    box("m7-status-text", "MUTED_WAITING_FOR_USER", 3820, 250, 260, kind="message"),
    box("m7-status-set", "prepend set", 3820, 225, 90),
    box("m7-arm-set", "prepend set", 4120, 250, 95),
    box("m7-voices", "poly~ m7_user_voice 32 @steal 0", 3400, 285, 235),
    box("m7-pad", "poly~ m7_pad_voice 16 @steal 0", 3650, 285, 235),
    box("m7-sum", "+~", 3400, 335, 45),
    box("m7-noise", "pink~", 3900, 285, 55),
    box("m7-noise-ramp", "line~ 0.", 3990, 285, 75),
    box("m7-noise-mul", "*~", 3900, 335, 45),
    box("m7-bed", "+~", 3400, 385, 45),
    box("m7-cutoff-ramp", "line~ 5000.", 3650, 385, 100),
    box("m7-filter", "svf~ 5000. 0.1", 3400, 435, 130),
    box("m7-dry", "*~ 0.88", 3400, 460, 75),
    box("m7-wet", "*~ 0.12", 3540, 510, 75),
    box("m7-mix", "+~", 3400, 550, 45),
    box("m7-gate-ramp", "line~ 0.", 3650, 480, 75),
    box("m7-gate", "*~", 3400, 480, 45),
    box("m7-trim", "*~ 0.12589254", 3400, 530, 115),
    box("m7-limit", "clip~ -0.707 0.707", 3400, 575, 150),
    box("m7-dac", "ezdac~", 3400, 635, 50, kind="ezdac~"),
    box("m7-note", "DSP / sound card must be enabled manually. Do not open another 9000 receiver.", 3500, 650, 590, kind="comment"),
]
# The original M7 receiver's embedded, fixed reverb is DSP only; it adds no
# network protocol, automation or dependency to the supplied user's patch.
reverb = next(entry['box'] for entry in json.loads(M7_RECEIVER.read_text(encoding='utf-8'))['patcher']['boxes']
              if entry['box'].get('text') == 'p fixed_test_reverb')
reverb = json.loads(json.dumps(reverb))
reverb['id'] = 'm7-reverb'
reverb['patching_rect'] = [3650, 460, 155, 22]
new.append({'box': reverb})
p["boxes"].extend(new)
links = [("m7-udp", 0, "m7-js", 0), ("m7-arm-init", 0, "m7-arm", 0),
         ("m7-arm", 0, "m7-arm-msg", 0), ("m7-arm-msg", 0, "m7-js", 0),
         ("m7-test", 0, "m7-js", 0), ("m7-stop", 0, "m7-js", 0),
         ("m7-js", 5, "m7-status", 0), ("m7-status", 0, "m7-status-set", 0),
         ("m7-status-set", 0, "m7-status-text", 0),
         ("m7-status", 7, "m7-arm-set", 0), ("m7-arm-set", 0, "m7-arm", 0),
         ("m7-js", 0, "m7-voices", 0), ("m7-js", 1, "m7-cutoff-ramp", 0),
         ("m7-js", 2, "m7-gate-ramp", 0), ("m7-js", 3, "m7-pad", 0),
         ("m7-js", 4, "m7-noise-ramp", 0),
         ("m7-voices", 0, "m7-sum", 0), ("m7-pad", 0, "m7-sum", 1),
         ("m7-noise", 0, "m7-noise-mul", 0), ("m7-noise-ramp", 0, "m7-noise-mul", 1),
         ("m7-sum", 0, "m7-bed", 0), ("m7-noise-mul", 0, "m7-bed", 1),
         ("m7-bed", 0, "m7-filter", 0), ("m7-cutoff-ramp", 0, "m7-filter", 1),
         ("m7-filter", 0, "m7-dry", 0), ("m7-filter", 0, "m7-reverb", 0),
         ("m7-reverb", 0, "m7-wet", 0),
         ("m7-dry", 0, "m7-mix", 0), ("m7-wet", 0, "m7-mix", 1),
         ("m7-mix", 0, "m7-gate", 0), ("m7-gate-ramp", 0, "m7-gate", 1),
         ("m7-gate", 0, "m7-trim", 0), ("m7-trim", 0, "m7-limit", 0),
         ("m7-limit", 0, "m7-dac", 0), ("m7-limit", 0, "m7-dac", 1)]
p["lines"].extend(wire(*entry) for entry in links)
p["dependency_cache"] = [{"name": name, "patcherrelativepath": ".", "type": "JSON", "implicit": 1}
                          for name in ("melodyPoly.maxpat", "m7_user_voice.maxpat", "m7_pad_voice.maxpat")]
MAIN.write_text(json.dumps(patch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
