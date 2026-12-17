{
  "patcher": {
    "fileversion": 1,
    "appversion": {"major": 9, "minor": 0, "revision": 5, "architecture": "x64"},
    "classnamespace": "box",
    "rect": [160.0, 160.0, 430.0, 190.0],
    "boxes": [
      {"box": {"id": "title", "maxclass": "comment", "text": "Received MIDI (diagnostic only)", "patching_rect": [20.0, 15.0, 250.0, 20.0]}},
      {"box": {"id": "receive", "maxclass": "newobj", "text": "r somno_lcd_notes", "patching_rect": [20.0, 50.0, 150.0, 22.0]}},
      {"box": {"id": "route", "maxclass": "newobj", "text": "route m7note", "patching_rect": [20.0, 85.0, 125.0, 22.0]}},
      {"box": {"id": "display", "maxclass": "message", "text": "pitch velocity channel track tick", "patching_rect": [20.0, 125.0, 380.0, 22.0]}}
    ],
    "lines": [
      {"patchline": {"source": ["receive", 0], "destination": ["route", 0]}},
      {"patchline": {"source": ["route", 0], "destination": ["display", 0]}}
    ]
  }
}
