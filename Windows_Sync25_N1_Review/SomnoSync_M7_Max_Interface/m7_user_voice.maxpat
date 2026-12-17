{
  "patcher": {
    "fileversion": 1,
    "appversion": {
      "major": 9,
      "minor": 0,
      "revision": 5,
      "architecture": "x64",
      "modernui": 1
    },
    "classnamespace": "box",
    "rect": [
      100,
      100,
      700,
      450
    ],
    "boxes": [
      {
        "box": {
          "id": "input",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            40,
            40,
            22
          ],
          "text": "in 1",
          "numinlets": 1,
          "numoutlets": 1
        }
      },
      {
        "box": {
          "id": "route",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            90,
            135,
            22
          ],
          "text": "route play release"
        }
      },
      {
        "box": {
          "id": "unpack",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            140,
            100,
            22
          ],
          "text": "unpack f f f"
        }
      },
      {
        "box": {
          "id": "freq",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            185,
            45,
            22
          ],
          "text": "ftom"
        }
      },
      {
        "box": {
          "id": "round",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            205,
            65,
            22
          ],
          "text": "round 1."
        }
      },
      {
        "box": {
          "id": "pitch",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            225,
            30,
            22
          ],
          "text": "i"
        }
      },
      {
        "box": {
          "id": "velocity",
          "maxclass": "newobj",
          "patching_rect": [
            150,
            185,
            65,
            22
          ],
          "text": "* 5080."
        }
      },
      {
        "box": {
          "id": "clip",
          "maxclass": "newobj",
          "patching_rect": [
            150,
            225,
            80,
            22
          ],
          "text": "clip 1 127"
        }
      },
      {
        "box": {
          "id": "on",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            275,
            75,
            22
          ],
          "text": "pack i i"
        }
      },
      {
        "box": {
          "id": "off",
          "maxclass": "newobj",
          "patching_rect": [
            335,
            230,
            75,
            22
          ],
          "text": "pack i 0"
        }
      },
      {
        "box": {
          "id": "note",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            315,
            110,
            22
          ],
          "text": "prepend midinote"
        }
      },
      {
        "box": {
          "id": "synth",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            355,
            205,
            22
          ],
          "text": "poly~ melodyPoly 1 @steal 0"
        }
      },
      {
        "box": {
          "id": "level",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            390,
            65,
            22
          ],
          "text": "*~ 0.75"
        }
      },
      {
        "box": {
          "id": "output",
          "maxclass": "newobj",
          "patching_rect": [
            40,
            430,
            55,
            22
          ],
          "text": "out~ 1"
        }
      },
      {
        "box": {
          "id": "comment",
          "maxclass": "comment",
          "patching_rect": [
            285,
            40,
            390,
            22
          ],
          "text": "M7 voice: user's melodyPoly timbre, MIDI note-off on release"
        }
      },
      {
        "box": {
          "id": "bang",
          "maxclass": "newobj",
          "patching_rect": [
            335,
            185,
            35,
            22
          ],
          "text": "t b"
        }
      },
      {
        "box": {
          "id": "offpitch",
          "maxclass": "newobj",
          "patching_rect": [
            335,
            185,
            30,
            22
          ],
          "text": "i"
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
            "unpack",
            0
          ],
          "destination": [
            "freq",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "freq",
            0
          ],
          "destination": [
            "round",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "round",
            0
          ],
          "destination": [
            "pitch",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "pitch",
            0
          ],
          "destination": [
            "on",
            0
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
            "velocity",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "velocity",
            0
          ],
          "destination": [
            "clip",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "clip",
            0
          ],
          "destination": [
            "on",
            1
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "on",
            0
          ],
          "destination": [
            "note",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "off",
            0
          ],
          "destination": [
            "note",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "note",
            0
          ],
          "destination": [
            "synth",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "synth",
            0
          ],
          "destination": [
            "level",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "level",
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
            "route",
            1
          ],
          "destination": [
            "bang",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "round",
            0
          ],
          "destination": [
            "offpitch",
            1
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "bang",
            0
          ],
          "destination": [
            "offpitch",
            0
          ]
        }
      },
      {
        "patchline": {
          "source": [
            "offpitch",
            0
          ],
          "destination": [
            "off",
            0
          ]
        }
      }
    ],
    "dependency_cache": [
      {
        "name": "melodyPoly.maxpat",
        "patcherrelativepath": ".",
        "type": "JSON",
        "implicit": 1
      }
    ]
  }
}
