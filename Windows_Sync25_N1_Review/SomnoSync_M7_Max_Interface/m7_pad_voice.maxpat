{
  "patcher": {
    "fileversion": 1,
    "appversion": {
      "major": 8,
      "minor": 6,
      "revision": 5,
      "architecture": "x64",
      "modernui": 1
    },
    "classnamespace": "box",
    "rect": [
      50,
      50,
      760,
      480
    ],
    "bglocked": 0,
    "openinpresentation": 0,
    "default_fontsize": 12.0,
    "default_fontface": 0,
    "default_fontname": "Arial",
    "gridonopen": 1,
    "gridsize": [
      15.0,
      15.0
    ],
    "boxes": [
      {
        "box": {
          "id": "title",
          "maxclass": "comment",
          "numinlets": 1,
          "numoutlets": 0,
          "patching_rect": [
            25.0,
            15.0,
            700.0,
            35.0
          ],
          "text": "PAD: Python's last received chord only"
        }
      },
      {
        "box": {
          "id": "input",
          "maxclass": "newobj",
          "numinlets": 1,
          "numoutlets": 1,
          "patching_rect": [
            30.0,
            70.0,
            65.0,
            22.0
          ],
          "text": "in 1"
        }
      },
      {
        "box": {
          "id": "route",
          "maxclass": "newobj",
          "numinlets": 1,
          "numoutlets": 3,
          "patching_rect": [
            30.0,
            110.0,
            145.0,
            22.0
          ],
          "text": "route play release"
        }
      },
      {
        "box": {
          "id": "unpack",
          "maxclass": "newobj",
          "numinlets": 1,
          "numoutlets": 3,
          "patching_rect": [
            30.0,
            150.0,
            120.0,
            22.0
          ],
          "text": "unpack f f f"
        }
      },
      {
        "box": {
          "id": "osc",
          "maxclass": "newobj",
          "numinlets": 2,
          "numoutlets": 1,
          "patching_rect": [
            30.0,
            235.0,
            65.0,
            22.0
          ],
          "text": "cycle~"
        }
      },
      {
        "box": {
          "id": "amp_pack",
          "maxclass": "newobj",
          "numinlets": 2,
          "numoutlets": 1,
          "patching_rect": [
            240.0,
            195.0,
            85.0,
            22.0
          ],
          "text": "pack f f"
        }
      },
      {
        "box": {
          "id": "release",
          "maxclass": "message",
          "numinlets": 2,
          "numoutlets": 1,
          "patching_rect": [
            340.0,
            150.0,
            65.0,
            22.0
          ],
          "text": "0. $1"
        }
      },
      {
        "box": {
          "id": "amp",
          "maxclass": "newobj",
          "numinlets": 2,
          "numoutlets": 2,
          "patching_rect": [
            240.0,
            235.0,
            80.0,
            22.0
          ],
          "text": "line~ 0."
        }
      },
      {
        "box": {
          "id": "multiply",
          "maxclass": "newobj",
          "numinlets": 2,
          "numoutlets": 1,
          "patching_rect": [
            180.0,
            350.0,
            60.0,
            22.0
          ],
          "text": "*~"
        }
      },
      {
        "box": {
          "id": "output",
          "maxclass": "newobj",
          "numinlets": 1,
          "numoutlets": 0,
          "patching_rect": [
            180.0,
            400.0,
            70.0,
            22.0
          ],
          "text": "out~ 1"
        }
      },
      {
        "box": {
          "id": "note",
          "maxclass": "comment",
          "numinlets": 1,
          "numoutlets": 0,
          "patching_rect": [
            350.0,
            255.0,
            350.0,
            90.0
          ],
          "text": "play frequency amplitude attack_ms | release milliseconds\nManual target allocation; no voice stealing. Envelope starts at zero."
        }
      }
    ],
    "lines": [
      {
        "patchline": {
          "source": [
            "input",
            0
          ],
          "destination": [
            "route",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "route",
            0
          ],
          "destination": [
            "unpack",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "route",
            1
          ],
          "destination": [
            "release",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "unpack",
            0
          ],
          "destination": [
            "osc",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "unpack",
            2
          ],
          "destination": [
            "amp_pack",
            1
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "unpack",
            1
          ],
          "destination": [
            "amp_pack",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "amp_pack",
            0
          ],
          "destination": [
            "amp",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "release",
            0
          ],
          "destination": [
            "amp",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "amp",
            0
          ],
          "destination": [
            "multiply",
            1
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "multiply",
            0
          ],
          "destination": [
            "output",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "osc",
            0
          ],
          "destination": [
            "multiply",
            0
          ]
        }
      }
    ]
  }
}
