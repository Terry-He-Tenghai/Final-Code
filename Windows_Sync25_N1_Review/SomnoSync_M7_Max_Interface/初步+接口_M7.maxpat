{
    "patcher": {
        "fileversion": 1,
        "appversion": {
            "major": 9,
            "minor": 1,
            "revision": 4,
            "architecture": "x64",
            "modernui": 1
        },
        "classnamespace": "box",
        "rect": [ 34.0, 96.0, 1642.0, 928.0 ],
        "boxes": [
            {
                "box": {
                    "id": "obj-7",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3124.088405609131, 228.57142639160156, 42.0, 22.0 ],
                    "text": "60 0 0"
                }
            },
            {
                "box": {
                    "id": "obj-139",
                    "maxclass": "newobj",
                    "numinlets": 0,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 420.76920568943024, 762.2340371012688, 55.0, 22.0 ],
                    "text": "r volumn"
                }
            },
            {
                "box": {
                    "id": "obj-52",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3005.855854064226, 742.753629386425, 100.5847909450531, 22.0 ],
                    "text": "midinote 60 0"
                }
            },
            {
                "box": {
                    "id": "obj-50",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2821.1618601977825, 675.8503336906433, 101.0, 22.0 ],
                    "text": "prepend midinote"
                }
            },
            {
                "box": {
                    "id": "obj-118",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 2820.481752872467, 742.753629386425, 170.0, 22.0 ],
                    "text": "poly~ melodyPoly 16 @steal 1",
                    "varname": "poly~_AC"
                }
            },
            {
                "box": {
                    "id": "obj-117",
                    "maxclass": "newobj",
                    "numinlets": 0,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2821.1618601977825, 545.1851673126221, 55.0, 22.0 ],
                    "text": "r melody"
                }
            },
            {
                "box": {
                    "id": "obj-115",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 3182.993166923523, 376.8707447052002, 43.0, 22.0 ],
                    "text": "s bass"
                }
            },
            {
                "box": {
                    "id": "obj-113",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 3121.088405609131, 376.8707447052002, 48.0, 22.0 ],
                    "text": "s chord"
                }
            },
            {
                "box": {
                    "id": "obj-112",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 3059.1836442947388, 376.8707447052002, 57.0, 22.0 ],
                    "text": "s melody"
                }
            },
            {
                "box": {
                    "id": "obj-109",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3059.1836442947388, 228.57142639160156, 49.0, 22.0 ],
                    "text": "60 80 0"
                }
            },
            {
                "box": {
                    "id": "obj-105",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "", "" ],
                    "patching_rect": [ 3059.1836442947388, 290.47618770599365, 69.0, 22.0 ],
                    "text": "zl.swap 1 2"
                }
            },
            {
                "box": {
                    "id": "obj-100",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "", "" ],
                    "patching_rect": [ 3059.1836442947388, 259.18367099761963, 69.0, 22.0 ],
                    "text": "zl.swap 0 2"
                }
            },
            {
                "box": {
                    "id": "obj-97",
                    "maxclass": "newobj",
                    "numinlets": 4,
                    "numoutlets": 4,
                    "outlettype": [ "", "", "", "" ],
                    "patching_rect": [ 3059.1836442947388, 331.97278594970703, 205.90278759598732, 22.0 ],
                    "text": "route 0 1 2"
                }
            },
            {
                "box": {
                    "id": "obj-89",
                    "maxclass": "newobj",
                    "numinlets": 0,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3059.1836442947388, 193.87754917144775, 45.0, 22.0 ],
                    "text": "r notes"
                }
            },
            {
                "box": {
                    "id": "obj-67",
                    "lastchannelcount": 0,
                    "maxclass": "live.gain~",
                    "numinlets": 2,
                    "numoutlets": 5,
                    "outlettype": [ "signal", "signal", "", "float", "list" ],
                    "parameter_enable": 1,
                    "patching_rect": [ 2633.333449482918, 982.5137045383453, 48.0, 136.0 ],
                    "saved_attribute_attributes": {
                        "valueof": {
                            "parameter_longname": "live.gain~[1]",
                            "parameter_mmax": 6.0,
                            "parameter_mmin": -70.0,
                            "parameter_modmode": 3,
                            "parameter_shortname": "live.gain~[1]",
                            "parameter_type": 0,
                            "parameter_unitstyle": 4
                        }
                    },
                    "varname": "live.gain~[1]"
                }
            },
            {
                "box": {
                    "id": "obj-60",
                    "maxclass": "toggle",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2664.333449482918, 900.9009003639221, 24.0, 24.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-58",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 2633.333449482918, 935.0740434527397, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-41",
                    "maxclass": "newobj",
                    "numinlets": 6,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 420.76920568943024, 823.8461047410965, 97.0, 22.0 ],
                    "text": "scale 0. 1. 0.2 1."
                }
            },
            {
                "box": {
                    "id": "obj-24",
                    "maxclass": "newobj",
                    "numinlets": 0,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2055.730962753296, 300.4608122110367, 45.0, 22.0 ],
                    "text": "r cutoff"
                }
            },
            {
                "box": {
                    "id": "obj-12",
                    "maxclass": "newobj",
                    "numinlets": 6,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 1902.9412381649017, 300.4608122110367, 117.0, 22.0 ],
                    "text": "scale 0. 1. 800 2000"
                }
            },
            {
                "box": {
                    "id": "obj-10",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2108.0, 478.0, 150.0, 20.0 ]
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-137",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 206.0, 174.0, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-135",
                    "maxclass": "number",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 206.0, 100.0, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-133",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 206.0, 135.0, 63.70370161533356, 22.0 ],
                    "text": "mtof"
                }
            },
            {
                "box": {
                    "id": "obj-128",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 1892.97391679883, 637.9085168838501, 69.9346427321434, 20.0 ],
                    "text": "resonance"
                }
            },
            {
                "box": {
                    "id": "obj-127",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2115.68634134531, 610.9346616864204, 69.9346427321434, 20.0 ],
                    "text": "resonance"
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-125",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2055.730962753296, 609.9346616864204, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-124",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 1902.9412381649017, 609.9346616864204, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-122",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 731.5, 222.05883729457855, 40.0, 22.0 ],
                    "text": "*~ 0.2"
                }
            },
            {
                "box": {
                    "id": "obj-116",
                    "linecount": 2,
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2033.0, 335.441848218441, 146.21847867965698, 37.0 ],
                    "text": "频率基准值 400 - 1000 （可以和pad调制同步）"
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-114",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 1902.9412381649017, 368.0908837914467, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-107",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 690.265542268753, 150.4424899816513, 54.0, 22.0 ],
                    "text": "mc.*~ -1"
                }
            },
            {
                "box": {
                    "id": "obj-106",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 1035.8025518655777, 158.04937970638275, 72.0, 22.0 ],
                    "text": "2., 3. 50000"
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-104",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 977.7778558731079, 116.07406771183014, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "fontface": 0,
                    "fontname": "Arial",
                    "fontsize": 12.0,
                    "id": "obj-99",
                    "maxclass": "number~",
                    "mode": 2,
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "float" ],
                    "patching_rect": [ 977.7778558731079, 265.45679569244385, 91.11110812425613, 22.0 ],
                    "sig": 0.0
                }
            },
            {
                "box": {
                    "id": "obj-49",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 977.7778558731079, 158.04937970638275, 45.0, 22.0 ],
                    "text": "$1 500"
                }
            },
            {
                "box": {
                    "id": "obj-37",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 757.448159724474, 180.95238414406776, 47.811000764369965, 20.0 ],
                    "text": "Depth"
                }
            },
            {
                "box": {
                    "id": "obj-29",
                    "linecount": 2,
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 1032.0988478660583, 108.66665971279144, 47.811000764369965, 35.0 ],
                    "text": "基准值2. - 3.5"
                }
            },
            {
                "box": {
                    "cols": 1,
                    "fontface": 0,
                    "fontname": "Arial",
                    "fontsize": 12.0,
                    "id": "obj-103",
                    "maxclass": "jit.cellblock",
                    "numinlets": 2,
                    "numoutlets": 4,
                    "outlettype": [ "list", "", "", "" ],
                    "patching_rect": [ 455.8139605522156, 1090.697691321373, 96.80850994586945, 52.12765920162201 ],
                    "rows": 1
                }
            },
            {
                "box": {
                    "id": "obj-102",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 977.7778558731079, 196.32098770141602, 48.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "obj-101",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 687.254944562912, 318.0, 108.88888531923294, 23.0 ],
                    "text": "值越小，声音越亮"
                }
            },
            {
                "box": {
                    "cols": 8,
                    "fontface": 0,
                    "fontname": "Arial",
                    "fontsize": 12.0,
                    "id": "obj-98",
                    "maxclass": "jit.cellblock",
                    "numinlets": 2,
                    "numoutlets": 4,
                    "outlettype": [ "list", "", "", "" ],
                    "patching_rect": [ 917.0212700366974, 400.00000953674316, 623.8938555121422, 49.55752611160278 ],
                    "rows": 1
                }
            },
            {
                "box": {
                    "id": "obj-96",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1861.9402319192886, 94.0, 84.0, 22.0 ],
                    "text": "mc.unpack~ 1"
                }
            },
            {
                "box": {
                    "id": "obj-95",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 1861.9402319192886, 49.0, 156.0, 22.0 ],
                    "text": "mc.phasor~ 0.12 @chans 8"
                }
            },
            {
                "box": {
                    "id": "obj-87",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 690.5, 294.0, 62.0, 22.0 ],
                    "text": "mc.+~ 2.4"
                }
            },
            {
                "box": {
                    "id": "obj-92",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 690.5, 260.2941337823868, 60.0, 22.0 ],
                    "text": "mc.*~ 0.3"
                }
            },
            {
                "box": {
                    "id": "obj-81",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 690.5, 121.95122241973877, 111.0, 22.0 ],
                    "text": "mc.cos~ @chans 8"
                }
            },
            {
                "box": {
                    "id": "obj-80",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 466.9230490922928, 870.7691788673401, 98.31932187080383, 23.0 ],
                    "text": "基准 0.3 - 0.8"
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-75",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 420.76920568943024, 870.7691788673401, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-40",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 206.12244701385498, 936.0544128417969, 233.6248009800911, 22.0 ],
                    "text": "mc.*~"
                }
            },
            {
                "box": {
                    "id": "obj-39",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2495.485153913498, 687.6470875144005, 60.0, 22.0 ],
                    "text": "clip 0.5 2."
                }
            },
            {
                "box": {
                    "id": "obj-38",
                    "linecount": 2,
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2549.41187107563, 646.5294390320778, 75.29412078857422, 35.0 ],
                    "text": "attack 倍率\n0.5 -2."
                }
            },
            {
                "box": {
                    "format": 6,
                    "id": "obj-36",
                    "maxclass": "flonum",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2495.485153913498, 653.5294390320778, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-20",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "patching_rect": [ 2484.985153913498, 716.339891910553, 29.5, 22.0 ],
                    "text": "* ~"
                }
            },
            {
                "box": {
                    "id": "obj-16",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "float" ],
                    "patching_rect": [ 2484.985153913498, 623.9346616864204, 32.0, 22.0 ],
                    "text": "/ 13."
                }
            },
            {
                "box": {
                    "id": "obj-14",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "bang", "float" ],
                    "patching_rect": [ 2717.0, 528.2894686460495, 29.5, 22.0 ],
                    "text": "t b f"
                }
            },
            {
                "box": {
                    "id": "obj-91",
                    "linecount": 2,
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2521.657208919525, 609.9346616864204, 103.04878294467926, 35.0 ],
                    "text": "起音/Attack\n100 - 300"
                }
            },
            {
                "box": {
                    "id": "obj-90",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2778.658602833748, 460.74031722545624, 67.07317233085632, 23.0 ],
                    "text": "音符长度"
                }
            },
            {
                "box": {
                    "id": "obj-86",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2778.674052298069, 494.0, 79.78723347187042, 20.0 ],
                    "text": "1400 - 4000"
                }
            },
            {
                "box": {
                    "id": "obj-84",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "patching_rect": [ 2445.7694664001465, 461.24031722545624, 32.0, 22.0 ],
                    "text": "+ 12"
                }
            },
            {
                "box": {
                    "id": "obj-83",
                    "maxclass": "button",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2395.2694664001465, 294.5, 24.0, 24.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-79",
                    "maxclass": "number",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2624.17595243454, 465.93956339359283, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-77",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2624.17595243454, 405.5, 129.0, 22.0 ],
                    "text": "random @range 60 80"
                }
            },
            {
                "box": {
                    "id": "obj-76",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2778.658602833748, 405.5, 149.0, 22.0 ],
                    "text": "random @range 100 5000"
                }
            },
            {
                "box": {
                    "id": "obj-74",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "", "" ],
                    "patching_rect": [ 2445.7694664001465, 405.5, 173.0, 22.0 ],
                    "text": "zl.lookup 48 50 52 55 57 59 60"
                }
            },
            {
                "box": {
                    "id": "obj-73",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2445.7694664001465, 337.5, 59.0, 22.0 ],
                    "text": "random 7"
                }
            },
            {
                "box": {
                    "id": "obj-70",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2353.749943882227, 566.6666531562805, 50.0, 22.0 ],
                    "text": "67"
                }
            },
            {
                "box": {
                    "id": "obj-68",
                    "maxclass": "number",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2586.2923466563225, 716.339891910553, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-66",
                    "maxclass": "number",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2717.0, 494.0, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-64",
                    "maxclass": "newobj",
                    "numinlets": 6,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2586.2923466563225, 778.4313971400261, 97.0, 22.0 ],
                    "text": "scale 0 127 0. 1."
                }
            },
            {
                "box": {
                    "id": "obj-63",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 2445.7694664001465, 847.0588502883911, 96.88701140880585, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1103",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4147.916508436203, 727.3718581199646, 84.0, 22.0 ],
                    "text": "cycle~ 220"
                }
            },
            {
                "box": {
                    "addpoints": [ 0.0, 0.0, 0, 120.37037037037038, 0.75, 0, 5000.0, 0.0, 0 ],
                    "classic_curve": 1,
                    "domain": 5000.0,
                    "id": "obj-1104",
                    "maxclass": "function",
                    "numinlets": 1,
                    "numoutlets": 4,
                    "outlettype": [ "float", "", "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 4247.916504621506, 681.5385265350342, 125.0, 75.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1105",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 4254.166504383087, 771.1218564510345, 76.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "obj-1106",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4147.916508436203, 816.955188035965, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1107",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4147.916508436203, 852.371853351593, 40.0, 22.0 ],
                    "text": "*~ 0.8"
                }
            },
            {
                "box": {
                    "id": "obj-1108",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "patching_rect": [ 4387.4998326301575, 627.3718619346619, 55.0, 22.0 ],
                    "text": "* 2"
                }
            },
            {
                "box": {
                    "id": "obj-1109",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4387.4998326301575, 727.3718581199646, 84.0, 22.0 ],
                    "text": "cycle~ 220"
                }
            },
            {
                "box": {
                    "addpoints": [ 0.0, 0.0, 0, 120.37037037037038, 0.75, 0, 3148.1481481481483, 0.0, 0 ],
                    "classic_curve": 1,
                    "domain": 5000.0,
                    "id": "obj-1110",
                    "maxclass": "function",
                    "numinlets": 1,
                    "numoutlets": 4,
                    "outlettype": [ "float", "", "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 4485.4164955616, 681.5385265350342, 125.0, 75.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1111",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 4495.833161830902, 771.1218564510345, 76.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "obj-1112",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4387.4998326301575, 816.955188035965, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1113",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4387.4998326301575, 852.371853351593, 80.0, 22.0 ],
                    "text": "*~ 0.2"
                }
            },
            {
                "box": {
                    "id": "obj-1114",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "patching_rect": [ 4629.166490077972, 627.3718619346619, 55.0, 22.0 ],
                    "text": "* 3"
                }
            },
            {
                "box": {
                    "id": "obj-1115",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4629.166490077972, 727.3718581199646, 84.0, 22.0 ],
                    "text": "cycle~ 220"
                }
            },
            {
                "box": {
                    "addpoints": [ 0.0, 0.0, 0, 120.37037037037038, 0.75, 0, 465.46891199803986, 0.56211057305336, 0, 1944.4444444444446, 0.0, 0 ],
                    "classic_curve": 1,
                    "domain": 5000.0,
                    "id": "obj-1116",
                    "maxclass": "function",
                    "numinlets": 1,
                    "numoutlets": 4,
                    "outlettype": [ "float", "", "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 4729.166486263275, 681.5385265350342, 125.0, 75.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1117",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 4735.416486024857, 771.1218564510345, 76.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "obj-1118",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4629.166490077972, 816.955188035965, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1119",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4629.166490077972, 852.371853351593, 80.0, 22.0 ],
                    "text": "*~ 0.12"
                }
            },
            {
                "box": {
                    "id": "obj-1120",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "patching_rect": [ 4868.749814271927, 627.3718619346619, 55.0, 22.0 ],
                    "text": "* 4"
                }
            },
            {
                "box": {
                    "id": "obj-1121",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4868.749814271927, 727.3718581199646, 84.0, 22.0 ],
                    "text": "cycle~ 220"
                }
            },
            {
                "box": {
                    "addpoints": [ 0.0, 0.0, 0, 120.37037037037038, 0.75, 0, 1018.5185185185185, 0.0, 0 ],
                    "classic_curve": 1,
                    "domain": 5000.0,
                    "id": "obj-1122",
                    "maxclass": "function",
                    "numinlets": 1,
                    "numoutlets": 4,
                    "outlettype": [ "float", "", "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 4968.74981045723, 681.5385265350342, 125.0, 75.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1123",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 4977.0831434726715, 771.1218564510345, 76.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "obj-1124",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4868.749814271927, 816.955188035965, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1125",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4868.749814271927, 852.371853351593, 80.0, 22.0 ],
                    "text": "*~ 0.07"
                }
            },
            {
                "box": {
                    "id": "obj-1126",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4147.916508436203, 908.6218512058258, 50.0, 22.0 ],
                    "text": "+~"
                }
            },
            {
                "box": {
                    "id": "obj-1127",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4629.166490077972, 900.2885181903839, 50.0, 22.0 ],
                    "text": "+~"
                }
            },
            {
                "box": {
                    "id": "obj-1128",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 4147.916508436203, 946.1218497753143, 50.0, 22.0 ],
                    "text": "+~"
                }
            },
            {
                "box": {
                    "id": "obj-62",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patcher": {
                        "fileversion": 1,
                        "appversion": {
                            "major": 9,
                            "minor": 1,
                            "revision": 4,
                            "architecture": "x64",
                            "modernui": 1
                        },
                        "classnamespace": "box",
                        "rect": [ 132.0, 96.0, 1347.0, 928.0 ],
                        "boxes": [
                            {
                                "box": {
                                    "id": "obj-18",
                                    "maxclass": "message",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "" ],
                                    "patching_rect": [ 899.2308502197266, 96.92308616638184, 29.5, 22.0 ],
                                    "text": "2"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-16",
                                    "maxclass": "message",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "" ],
                                    "patching_rect": [ 855.3846969604492, 96.92308616638184, 29.5, 22.0 ],
                                    "text": "1"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-14",
                                    "maxclass": "preset",
                                    "numinlets": 1,
                                    "numoutlets": 5,
                                    "outlettype": [ "preset", "int", "preset", "int", "" ],
                                    "patching_rect": [ 855.3846969604492, 167.69232368469238, 100.0, 40.0 ],
                                    "preset_data": [
                                        {
                                            "number": 1,
                                            "data": [ 4, "obj-3", "function", "clear", 7, "obj-3", "function", "add", 0.0, 0.0, 0, 7, "obj-3", "function", "add", 18.474535105076242, 1.0, 0, 7, "obj-3", "function", "add", 32.463142846493014, 0.344282590548197, 0, 7, "obj-3", "function", "add", 55.1915779075724, 0.0, 0, 5, "obj-3", "function", "domain", 260.0, 6, "obj-3", "function", "range", 0.0, 1.0, 5, "obj-3", "function", "mode", 0, 4, "obj-5", "function", "clear", 7, "obj-5", "function", "add", 0.0, 0.0, 0, 7, "obj-5", "function", "add", 20.505675610075606, 1.0, 0, 7, "obj-5", "function", "add", 37.234042553191486, 0.5225, 0, 7, "obj-5", "function", "add", 58.51063829787234, 0.255833333333333, 0, 7, "obj-5", "function", "add", 87.62179378499376, 0.0, 0, 5, "obj-5", "function", "domain", 260.0, 6, "obj-5", "function", "range", 0.0, 1.0, 5, "obj-5", "function", "mode", 0, 4, "obj-6", "function", "clear", 7, "obj-6", "function", "add", 0.0, 0.0, 0, 7, "obj-6", "function", "add", 21.283600981352254, 1.0, 0, 7, "obj-6", "function", "add", 52.40803016415563, 0.606374522050222, 0, 7, "obj-6", "function", "add", 77.41257669866347, 0.367058280309041, 0, 7, "obj-6", "function", "add", 135.2062775416577, 0.0, 0, 5, "obj-6", "function", "domain", 260.0, 6, "obj-6", "function", "range", 0.0, 1.0, 5, "obj-6", "function", "mode", 0, 4, "obj-8", "function", "clear", 7, "obj-8", "function", "add", 0.0, 0.0, 0, 7, "obj-8", "function", "add", 20.689682810442225, 1.0, 0, 7, "obj-8", "function", "add", 66.32735236739477, 0.715951371192932, 0, 7, "obj-8", "function", "add", 134.44863640247507, 0.304425933361053, 0, 7, "obj-8", "function", "add", 260.53216260798433, 0.0, 0, 5, "obj-8", "function", "domain", 260.0, 6, "obj-8", "function", "range", 0.0, 1.0, 5, "obj-8", "function", "mode", 0 ]
                                        },
                                        {
                                            "number": 2,
                                            "data": [ 4, "obj-3", "function", "clear", 7, "obj-3", "function", "add", 0.0, 0.0, 0, 7, "obj-3", "function", "add", 18.474535105076242, 1.0, 0, 7, "obj-3", "function", "add", 37.15680104198191, 0.221055878798167, 0, 7, "obj-3", "function", "add", 55.1915779075724, 0.0, 0, 5, "obj-3", "function", "domain", 260.0, 6, "obj-3", "function", "range", 0.0, 1.0, 5, "obj-3", "function", "mode", 0, 4, "obj-5", "function", "clear", 7, "obj-5", "function", "add", 0.0, 0.0, 0, 7, "obj-5", "function", "add", 20.505675610075606, 1.0, 0, 7, "obj-5", "function", "add", 44.603627326218, 0.417134318351746, 0, 7, "obj-5", "function", "add", 58.51063829787234, 0.255833333333333, 0, 7, "obj-5", "function", "add", 87.62179378499376, 0.0, 0, 5, "obj-5", "function", "domain", 260.0, 6, "obj-5", "function", "range", 0.0, 1.0, 5, "obj-5", "function", "mode", 0, 4, "obj-6", "function", "clear", 7, "obj-6", "function", "add", 0.0, 0.0, 0, 7, "obj-6", "function", "add", 21.283600981352254, 1.0, 0, 7, "obj-6", "function", "add", 59.05921348443273, 0.496374827226003, 0, 7, "obj-6", "function", "add", 77.41257669866347, 0.367058280309041, 0, 7, "obj-6", "function", "add", 135.2062775416577, 0.0, 0, 5, "obj-6", "function", "domain", 260.0, 6, "obj-6", "function", "range", 0.0, 1.0, 5, "obj-6", "function", "mode", 0, 4, "obj-8", "function", "clear", 7, "obj-8", "function", "add", 0.0, 0.0, 0, 7, "obj-8", "function", "add", 20.689682810442225, 1.0, 0, 7, "obj-8", "function", "add", 91.22443719958584, 0.496374827226003, 0, 7, "obj-8", "function", "add", 134.44863640247507, 0.304425933361053, 0, 7, "obj-8", "function", "add", 260.53216260798433, 0.0, 0, 5, "obj-8", "function", "domain", 260.0, 6, "obj-8", "function", "range", 0.0, 1.0, 5, "obj-8", "function", "mode", 0 ]
                                        }
                                    ]
                                }
                            },
                            {
                                "box": {
                                    "addpoints": [ 0.0, 0.0, 0, 154.0, 1.0, 0, 323.42219904699283, 0.196134282747904, 0, 426.6733522854639, 0.0, 0 ],
                                    "classic_curve": 1,
                                    "domain": 2010.0,
                                    "id": "obj-3",
                                    "maxclass": "function",
                                    "numinlets": 1,
                                    "numoutlets": 4,
                                    "outlettype": [ "float", "", "", "bang" ],
                                    "parameter_enable": 0,
                                    "patching_rect": [ 838.8975168863932, 338.46156120300293, 200.0, 100.0 ]
                                }
                            },
                            {
                                "box": {
                                    "addpoints": [ 0.0, 0.0, 0, 154.0, 1.0, 0, 334.80975995989604, 0.448599772453308, 0, 452.33224222585915, 0.255833333333333, 0, 677.3838673378369, 0.0, 0 ],
                                    "classic_curve": 1,
                                    "domain": 2010.0,
                                    "id": "obj-5",
                                    "maxclass": "function",
                                    "numinlets": 1,
                                    "numoutlets": 4,
                                    "outlettype": [ "float", "", "", "bang" ],
                                    "parameter_enable": 0,
                                    "patching_rect": [ 603.5128790537516, 338.46156120300293, 200.0, 100.0 ]
                                }
                            },
                            {
                                "box": {
                                    "addpoints": [ 0.0, 0.0, 0, 154.0, 1.0, 0, 405.1543870382794, 0.606374522050222, 0, 598.4587660165909, 0.367058280309041, 0, 1045.2485302258924, 0.0, 0 ],
                                    "classic_curve": 1,
                                    "domain": 2010.0,
                                    "id": "obj-6",
                                    "maxclass": "function",
                                    "numinlets": 1,
                                    "numoutlets": 4,
                                    "outlettype": [ "float", "", "", "bang" ],
                                    "parameter_enable": 0,
                                    "patching_rect": [ 386.58978144327796, 341.46342277526855, 200.0, 100.0 ]
                                }
                            },
                            {
                                "box": {
                                    "addpoints": [ 0.0, 0.0, 0, 154.0, 1.0, 0, 512.761454840244, 0.715951371192932, 0, 1039.3913814191335, 0.304425933361053, 0, 2014.114026315569, 0.0, 0 ],
                                    "classic_curve": 1,
                                    "domain": 2010.0,
                                    "id": "obj-8",
                                    "maxclass": "function",
                                    "numinlets": 1,
                                    "numoutlets": 4,
                                    "outlettype": [ "float", "", "", "bang" ],
                                    "parameter_enable": 0,
                                    "patching_rect": [ 172.74360720316568, 341.46342277526855, 200.0, 100.0 ]
                                }
                            },
                            {
                                "box": {
                                    "comment": "",
                                    "id": "obj-11",
                                    "index": 2,
                                    "maxclass": "inlet",
                                    "numinlets": 0,
                                    "numoutlets": 1,
                                    "outlettype": [ "int" ],
                                    "patching_rect": [ 296.3235237598419, 22.058823108673096, 30.0, 30.0 ]
                                }
                            },
                            {
                                "box": {
                                    "fontname": "Arial",
                                    "fontsize": 11.595187,
                                    "id": "obj-40",
                                    "maxclass": "message",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "" ],
                                    "patching_rect": [ 296.3235237598419, 88.97058653831482, 44.0, 21.0 ],
                                    "text": "1 $1 1."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-4",
                                    "maxclass": "message",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "" ],
                                    "patching_rect": [ 562.4999892711639, 83.82352781295776, 81.0, 22.0 ],
                                    "text": "setdomain $1"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-7",
                                    "maxclass": "button",
                                    "numinlets": 1,
                                    "numoutlets": 1,
                                    "outlettype": [ "bang" ],
                                    "parameter_enable": 0,
                                    "patching_rect": [ 173.07693481445312, 187.40740126371384, 24.0, 24.0 ]
                                }
                            },
                            {
                                "box": {
                                    "comment": "velocity",
                                    "id": "obj-2",
                                    "index": 3,
                                    "maxclass": "inlet",
                                    "numinlets": 0,
                                    "numoutlets": 1,
                                    "outlettype": [ "float" ],
                                    "patching_rect": [ 562.4999892711639, 16.91176438331604, 30.0, 30.0 ]
                                }
                            },
                            {
                                "box": {
                                    "comment": "pitch(midi)",
                                    "id": "obj-1",
                                    "index": 1,
                                    "maxclass": "inlet",
                                    "numinlets": 0,
                                    "numoutlets": 1,
                                    "outlettype": [ "float" ],
                                    "patching_rect": [ 50.0, 17.0, 30.0, 30.0 ]
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-170",
                                    "maxclass": "comment",
                                    "numinlets": 1,
                                    "numoutlets": 0,
                                    "patching_rect": [ 896.1539268493652, 621.5385112762451, 52.0, 23.0 ],
                                    "text": "比例"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-169",
                                    "maxclass": "comment",
                                    "numinlets": 1,
                                    "numoutlets": 0,
                                    "patching_rect": [ 663.846212387085, 621.5385112762451, 52.0, 23.0 ],
                                    "text": "比例"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-168",
                                    "maxclass": "comment",
                                    "numinlets": 1,
                                    "numoutlets": 0,
                                    "patching_rect": [ 445.38465309143066, 621.5385112762451, 52.0, 23.0 ],
                                    "text": "比例"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-166",
                                    "maxclass": "number",
                                    "numinlets": 1,
                                    "numoutlets": 2,
                                    "outlettype": [ "", "bang" ],
                                    "parameter_enable": 0,
                                    "patching_rect": [ 50.0, 100.0, 50.0, 22.0 ]
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-164",
                                    "maxclass": "newobj",
                                    "numinlets": 1,
                                    "numoutlets": 1,
                                    "outlettype": [ "" ],
                                    "patching_rect": [ 50.0, 269.23078536987305, 32.0, 22.0 ],
                                    "text": "mtof"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-162",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 799.2308406829834, 481.5384979248047, 34.0, 22.0 ],
                                    "text": "*~ 4."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-161",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 531.5385074615479, 481.5384979248047, 34.0, 22.0 ],
                                    "text": "*~ 3."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-160",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 311.5384864807129, 481.5384979248047, 34.0, 22.0 ],
                                    "text": "*~ 2."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-159",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 799.2308406829834, 647.6923599243164, 29.5, 22.0 ],
                                    "text": "*~"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-157",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 899.2308502197266, 592.3077392578125, 47.0, 22.0 ],
                                    "text": "*~ 0.06"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-158",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "bang" ],
                                    "patching_rect": [ 899.2308502197266, 532.3077335357666, 48.0, 22.0 ],
                                    "text": "line~ 0."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-156",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 799.2308406829834, 532.3077335357666, 66.0, 22.0 ],
                                    "text": "cycle~ 880"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-153",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 663.846212387085, 590.7692775726318, 40.0, 22.0 ],
                                    "text": "*~ 0.1"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-152",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 446.9231147766113, 590.7692775726318, 40.0, 22.0 ],
                                    "text": "*~ 0.3"
                                }
                            },
                            {
                                "box": {
                                    "fontface": 0,
                                    "fontname": "Arial",
                                    "fontsize": 12.0,
                                    "id": "obj-149",
                                    "maxclass": "number~",
                                    "mode": 2,
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "float" ],
                                    "patching_rect": [ 739.2308349609375, 590.7692775726318, 56.0, 22.0 ],
                                    "sig": 0.0
                                }
                            },
                            {
                                "box": {
                                    "fontface": 0,
                                    "fontname": "Arial",
                                    "fontsize": 12.0,
                                    "id": "obj-148",
                                    "maxclass": "number~",
                                    "mode": 2,
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "float" ],
                                    "patching_rect": [ 388.9231147766113, 587.2881495952606, 56.0, 22.0 ],
                                    "sig": 0.0
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-146",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "bang" ],
                                    "patching_rect": [ 663.846212387085, 532.3077335357666, 48.0, 22.0 ],
                                    "text": "line~ 0."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-143",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "bang" ],
                                    "patching_rect": [ 446.9231147766113, 532.3077335357666, 48.0, 22.0 ],
                                    "text": "line~ 0."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-141",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 531.5385074615479, 647.6923599243164, 29.5, 22.0 ],
                                    "text": "*~"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-140",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 124.0, 716.0, 47.0, 22.0 ],
                                    "text": "*~ 0.25"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-139",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 311.5384864807129, 647.6923599243164, 29.5, 22.0 ],
                                    "text": "*~"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-138",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 531.5385074615479, 532.3077335357666, 66.0, 22.0 ],
                                    "text": "cycle~ 660"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-137",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 311.5384864807129, 532.3077335357666, 66.0, 22.0 ],
                                    "text": "cycle~ 440"
                                }
                            },
                            {
                                "box": {
                                    "fontface": 0,
                                    "fontname": "Arial",
                                    "fontsize": 12.0,
                                    "id": "obj-135",
                                    "maxclass": "number~",
                                    "mode": 2,
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "float" ],
                                    "patching_rect": [ 233.07694053649902, 590.7692775726318, 56.0, 22.0 ],
                                    "sig": 0.0
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-134",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 123.84616088867188, 647.6923599243164, 29.5, 22.0 ],
                                    "text": "*~"
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-129",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 2,
                                    "outlettype": [ "signal", "bang" ],
                                    "patching_rect": [ 233.07694053649902, 532.3077335357666, 48.0, 22.0 ],
                                    "text": "line~ 0."
                                }
                            },
                            {
                                "box": {
                                    "id": "obj-118",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 123.84616088867188, 532.3077335357666, 66.0, 22.0 ],
                                    "text": "cycle~ 220"
                                }
                            },
                            {
                                "box": {
                                    "comment": "",
                                    "id": "obj-171",
                                    "index": 1,
                                    "maxclass": "outlet",
                                    "numinlets": 1,
                                    "numoutlets": 0,
                                    "patching_rect": [ 124.0, 797.0, 30.0, 30.0 ]
                                }
                            }
                        ],
                        "lines": [
                            {
                                "patchline": {
                                    "destination": [ "obj-166", 0 ],
                                    "source": [ "obj-1", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-40", 0 ],
                                    "source": [ "obj-11", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-134", 0 ],
                                    "source": [ "obj-118", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-134", 1 ],
                                    "order": 1,
                                    "source": [ "obj-129", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-135", 0 ],
                                    "order": 0,
                                    "source": [ "obj-129", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-140", 0 ],
                                    "source": [ "obj-134", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-139", 0 ],
                                    "source": [ "obj-137", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-141", 0 ],
                                    "source": [ "obj-138", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-140", 0 ],
                                    "source": [ "obj-139", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-3", 0 ],
                                    "order": 0,
                                    "source": [ "obj-14", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-5", 0 ],
                                    "order": 1,
                                    "source": [ "obj-14", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-6", 0 ],
                                    "order": 2,
                                    "source": [ "obj-14", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-8", 0 ],
                                    "order": 3,
                                    "source": [ "obj-14", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-171", 0 ],
                                    "source": [ "obj-140", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-140", 0 ],
                                    "source": [ "obj-141", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-148", 0 ],
                                    "order": 1,
                                    "source": [ "obj-143", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-152", 0 ],
                                    "order": 0,
                                    "source": [ "obj-143", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-149", 0 ],
                                    "order": 0,
                                    "source": [ "obj-146", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-153", 0 ],
                                    "order": 1,
                                    "source": [ "obj-146", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-139", 1 ],
                                    "source": [ "obj-152", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-141", 1 ],
                                    "source": [ "obj-153", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-159", 0 ],
                                    "source": [ "obj-156", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-159", 1 ],
                                    "source": [ "obj-157", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-157", 0 ],
                                    "source": [ "obj-158", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-140", 0 ],
                                    "source": [ "obj-159", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-14", 0 ],
                                    "source": [ "obj-16", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-137", 0 ],
                                    "source": [ "obj-160", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-138", 0 ],
                                    "source": [ "obj-161", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-156", 0 ],
                                    "source": [ "obj-162", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-118", 0 ],
                                    "order": 3,
                                    "source": [ "obj-164", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-160", 0 ],
                                    "order": 2,
                                    "source": [ "obj-164", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-161", 0 ],
                                    "order": 1,
                                    "source": [ "obj-164", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-162", 0 ],
                                    "order": 0,
                                    "source": [ "obj-164", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-164", 0 ],
                                    "order": 1,
                                    "source": [ "obj-166", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-7", 0 ],
                                    "order": 0,
                                    "source": [ "obj-166", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-14", 0 ],
                                    "source": [ "obj-18", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-4", 0 ],
                                    "source": [ "obj-2", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-158", 0 ],
                                    "source": [ "obj-3", 1 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-3", 0 ],
                                    "order": 0,
                                    "source": [ "obj-4", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-5", 0 ],
                                    "order": 1,
                                    "source": [ "obj-4", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-6", 0 ],
                                    "order": 2,
                                    "source": [ "obj-4", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-8", 0 ],
                                    "order": 3,
                                    "source": [ "obj-4", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-3", 0 ],
                                    "order": 0,
                                    "source": [ "obj-40", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-5", 0 ],
                                    "order": 1,
                                    "source": [ "obj-40", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-6", 0 ],
                                    "order": 2,
                                    "source": [ "obj-40", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-8", 0 ],
                                    "order": 3,
                                    "source": [ "obj-40", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-146", 0 ],
                                    "source": [ "obj-5", 1 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-143", 0 ],
                                    "source": [ "obj-6", 1 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-3", 0 ],
                                    "order": 0,
                                    "source": [ "obj-7", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-5", 0 ],
                                    "order": 1,
                                    "source": [ "obj-7", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-6", 0 ],
                                    "order": 2,
                                    "source": [ "obj-7", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-8", 0 ],
                                    "order": 3,
                                    "source": [ "obj-7", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "obj-129", 0 ],
                                    "source": [ "obj-8", 1 ]
                                }
                            }
                        ]
                    },
                    "patching_rect": [ 2445.7517112493515, 785.6209398508072, 97.0, 22.0 ],
                    "text": "p melody_timbre"
                }
            },
            {
                "box": {
                    "id": "obj-59",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 777.7777522802353, 73.42857074737549, 51.0, 20.0 ],
                    "text": "pad"
                }
            },
            {
                "box": {
                    "id": "obj-57",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 1801.9905347824097, 369.0908837914467, 81.48148798942566, 20.0 ],
                    "text": "pink noise"
                }
            },
            {
                "box": {
                    "id": "obj-55",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1803.7312787771225, 746.1539173126221, 47.0, 22.0 ],
                    "text": "*~ 0.05"
                }
            },
            {
                "box": {
                    "id": "obj-54",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1803.7312787771225, 710.7692985534668, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-48",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1803.7312787771225, 392.30772972106934, 65.0, 22.0 ],
                    "text": "pink~"
                }
            },
            {
                "box": {
                    "id": "obj-53",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 4,
                    "outlettype": [ "signal", "signal", "signal", "signal" ],
                    "patching_rect": [ 1803.7312787771225, 650.5166757106781, 78.0, 22.0 ],
                    "text": "svf~ 800. 0.3"
                }
            },
            {
                "box": {
                    "id": "obj-47",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 297.8367338180542, 978.9115552902222, 81.0, 22.0 ],
                    "text": "loadmess -18"
                }
            },
            {
                "box": {
                    "id": "obj-5",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 2493.461769104004, 1018.5184851288795, 81.0, 22.0 ],
                    "text": "loadmess -18"
                }
            },
            {
                "box": {
                    "id": "obj-11",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 1705.0, 746.1539173126221, 74.0, 22.0 ],
                    "text": "loadmess -6"
                }
            },
            {
                "box": {
                    "id": "obj-31",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2040.0001945495605, 870.7693138122559, 150.0, 23.0 ],
                    "text": "而且音量好小"
                }
            },
            {
                "box": {
                    "id": "obj-35",
                    "linecount": 2,
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2040.0001945495605, 827.6923866271973, 150.0, 37.0 ],
                    "text": "这个音色有点冷\nreso开高了吧"
                }
            },
            {
                "box": {
                    "id": "obj-42",
                    "maxclass": "number",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2530.2694664001465, 235.5, 55.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-45",
                    "maxclass": "newobj",
                    "numinlets": 5,
                    "numoutlets": 4,
                    "outlettype": [ "int", "", "", "int" ],
                    "patching_rect": [ 2445.7694664001465, 207.5, 75.0, 22.0 ],
                    "text": "counter 0 15"
                }
            },
            {
                "box": {
                    "id": "obj-46",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "bang" ],
                    "patching_rect": [ 2445.7694664001465, 132.5, 69.0, 22.0 ],
                    "text": "metro 5000"
                }
            },
            {
                "box": {
                    "id": "obj-1002",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 2153.8463592529297, 87.69231605529785, 70.0, 23.0 ],
                    "text": "播放 / 停止"
                }
            },
            {
                "box": {
                    "id": "obj-1003",
                    "maxclass": "toggle",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2304.7694664001465, 100.5, 24.0, 24.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1005",
                    "maxclass": "button",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2445.7694664001465, 161.5, 24.0, 24.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1008",
                    "maxclass": "number",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "", "bang" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2496.2694664001465, 101.5, 66.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1035",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 2,
                    "outlettype": [ "float", "float" ],
                    "patching_rect": [ 2445.7694664001465, 520.5, 69.0, 22.0 ],
                    "text": "makenote"
                }
            },
            {
                "box": {
                    "id": "obj-1045",
                    "maxclass": "ezdac~",
                    "numinlets": 2,
                    "numoutlets": 0,
                    "patching_rect": [ 2414.7542048692703, 1306.0109865665436, 45.0, 45.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1129",
                    "lastchannelcount": 0,
                    "maxclass": "live.gain~",
                    "numinlets": 2,
                    "numoutlets": 5,
                    "outlettype": [ "signal", "signal", "", "float", "list" ],
                    "parameter_enable": 1,
                    "patching_rect": [ 2445.9258457422256, 1092.5925567746162, 48.0, 120.0 ],
                    "saved_attribute_attributes": {
                        "valueof": {
                            "parameter_longname": "live.gain~[2]",
                            "parameter_mmax": 6.0,
                            "parameter_mmin": -70.0,
                            "parameter_modmode": 3,
                            "parameter_shortname": "live.gain~[1]",
                            "parameter_type": 0,
                            "parameter_unitstyle": 4
                        }
                    },
                    "varname": "live.gain~[2]"
                }
            },
            {
                "box": {
                    "id": "obj-1131",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1970.7694187164307, 392.30772972106934, 65.0, 22.0 ],
                    "text": "pink~"
                }
            },
            {
                "box": {
                    "id": "obj-1136",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 4,
                    "outlettype": [ "signal", "signal", "signal", "signal" ],
                    "patching_rect": [ 1970.7694187164307, 650.7692928314209, 78.0, 22.0 ],
                    "text": "svf~ 800. 0.3"
                }
            },
            {
                "box": {
                    "id": "obj-1137",
                    "maxclass": "toggle",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2108.0, 649.7692928314209, 24.0, 24.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-1138",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1970.7694187164307, 710.7692985534668, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1139",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 1970.7694187164307, 746.1539173126221, 47.0, 22.0 ],
                    "text": "*~ 0.05"
                }
            },
            {
                "box": {
                    "id": "obj-1140",
                    "lastchannelcount": 0,
                    "maxclass": "live.gain~",
                    "numinlets": 2,
                    "numoutlets": 5,
                    "outlettype": [ "signal", "signal", "", "float", "list" ],
                    "parameter_enable": 1,
                    "patching_rect": [ 1941.7694187164307, 827.6923866271973, 48.0, 120.0 ],
                    "saved_attribute_attributes": {
                        "valueof": {
                            "parameter_longname": "live.gain~[3]",
                            "parameter_mmax": 6.0,
                            "parameter_mmin": -70.0,
                            "parameter_modmode": 3,
                            "parameter_shortname": "live.gain~[2]",
                            "parameter_type": 0,
                            "parameter_unitstyle": 4
                        }
                    },
                    "varname": "live.gain~[3]"
                }
            },
            {
                "box": {
                    "id": "obj-1200",
                    "maxclass": "newobj",
                    "numinlets": 8,
                    "numoutlets": 8,
                    "outlettype": [ "bang", "bang", "bang", "bang", "bang", "bang", "bang", "" ],
                    "patching_rect": [ 2445.7694664001465, 259.5, 242.0, 22.0 ],
                    "text": "select 0 2 4 7 9 11 14"
                }
            },
            {
                "box": {
                    "id": "obj-1209",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 2445.9258457422256, 971.8518199920654, 50.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "obj-1210",
                    "maxclass": "toggle",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 2518.5771617889404, 934.0740434527397, 24.0, 24.0 ]
                }
            },
            {
                "box": {
                    "id": "obj-44",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 378.0, 495.0, 38.0, 22.0 ],
                    "text": "mc./~"
                }
            },
            {
                "box": {
                    "fontface": 0,
                    "fontname": "Arial",
                    "fontsize": 12.0,
                    "id": "obj-43",
                    "maxclass": "number~",
                    "mode": 2,
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "float" ],
                    "patching_rect": [ 786.7470170259476, 813.9499983787537, 56.0, 22.0 ],
                    "sig": 0.0
                }
            },
            {
                "box": {
                    "id": "obj-30",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 690.5, 660.5294390320778, 84.0, 22.0 ],
                    "text": "mc.unpack~ 1"
                }
            },
            {
                "box": {
                    "cols": 1,
                    "fontface": 0,
                    "fontname": "Arial",
                    "fontsize": 12.0,
                    "id": "obj-25",
                    "maxclass": "jit.cellblock",
                    "numinlets": 2,
                    "numoutlets": 4,
                    "outlettype": [ "list", "", "", "" ],
                    "patching_rect": [ 917.0212700366974, 674.4680802822113, 96.80850994586945, 52.12765920162201 ],
                    "rows": 1
                }
            },
            {
                "box": {
                    "id": "obj-23",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 690.5, 591.055760204792, 164.0, 22.0 ],
                    "text": "mc.mixdown~ 1 @autogain 0"
                }
            },
            {
                "box": {
                    "id": "obj-22",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 651.5526345968246, 695.2662784457207, 80.0, 22.0 ],
                    "text": "loadmess 0.5"
                }
            },
            {
                "box": {
                    "id": "obj-4",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 651.5526345968246, 747.8978533148766, 58.0, 22.0 ],
                    "text": "pow~"
                }
            },
            {
                "box": {
                    "id": "obj-2",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 692.3077583312988, 522.9047399759293, 164.0, 22.0 ],
                    "text": "mc.*~"
                }
            },
            {
                "box": {
                    "id": "obj-34",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 438.0, 246.15386962890625, 92.0, 22.0 ],
                    "text": "spread 0.45 0.6"
                }
            },
            {
                "box": {
                    "id": "obj-33",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "bang" ],
                    "patching_rect": [ 818.4616165161133, 121.95122241973877, 58.0, 22.0 ],
                    "text": "loadbang"
                }
            },
            {
                "box": {
                    "id": "obj-32",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 499.0, 294.0, 99.0, 22.0 ],
                    "text": "spread 0.75 0.13"
                }
            },
            {
                "box": {
                    "id": "obj-28",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 499.0, 378.46157455444336, 108.0, 22.0 ],
                    "text": "mc.sig~ @chans 5"
                }
            },
            {
                "box": {
                    "id": "obj-27",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 438.0, 341.6154270172119, 108.0, 22.0 ],
                    "text": "mc.sig~ @chans 3"
                }
            },
            {
                "box": {
                    "id": "obj-26",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 438.0, 416.33988243341446, 80.0, 22.0 ],
                    "text": "mc.combine~"
                }
            },
            {
                "box": {
                    "id": "obj-21",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "signal" ],
                    "patching_rect": [ 206.0, 978.9115552902222, 84.0, 22.0 ],
                    "text": "mc.unpack~ 2"
                }
            },
            {
                "box": {
                    "id": "obj-19",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 206.0, 690.265542268753, 251.0, 22.0 ],
                    "text": "mc.stereo~ @autogain 1 @pancontrolmode 1"
                }
            },
            {
                "box": {
                    "id": "obj-18",
                    "lastchannelcount": 0,
                    "maxclass": "live.gain~",
                    "numinlets": 2,
                    "numoutlets": 5,
                    "outlettype": [ "signal", "signal", "", "float", "list" ],
                    "parameter_enable": 1,
                    "patching_rect": [ 206.1728559732437, 1029.6297118663788, 84.0, 140.0 ],
                    "saved_attribute_attributes": {
                        "valueof": {
                            "parameter_longname": "live.gain~",
                            "parameter_mmax": 6.0,
                            "parameter_mmin": -70.0,
                            "parameter_modmode": 3,
                            "parameter_shortname": "live.gain~",
                            "parameter_type": 0,
                            "parameter_unitstyle": 4
                        }
                    },
                    "varname": "live.gain~"
                }
            },
            {
                "box": {
                    "id": "obj-17",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 206.0, 554.0, 191.0, 22.0 ],
                    "text": "mc.*~"
                }
            },
            {
                "box": {
                    "id": "obj-15",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 206.0, 294.0, 108.0, 22.0 ],
                    "text": "mc.sig~ @chans 8"
                }
            },
            {
                "box": {
                    "id": "obj-13",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 206.0, 238.6154270172119, 100.0, 22.0 ],
                    "text": "harmonic 1 116.5"
                }
            },
            {
                "box": {
                    "id": "obj-9",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 692.3077583312988, 378.46157455444336, 145.9259211421013, 22.0 ],
                    "text": "mc.pow~"
                }
            },
            {
                "box": {
                    "id": "obj-8",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 818.4616165161133, 312.3077220916748, 108.0, 22.0 ],
                    "text": "mc.sig~ @chans 8"
                }
            },
            {
                "box": {
                    "id": "obj-3",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 818.4616165161133, 209.2307891845703, 97.0, 22.0 ],
                    "text": "subharmonic 1 1"
                }
            },
            {
                "box": {
                    "id": "obj-1",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "multichannelsignal" ],
                    "patching_rect": [ 206.0, 341.6154270172119, 120.0, 22.0 ],
                    "text": "mc.cycle~ @chans 8"
                }
            },
            {
                "box": {
                    "id": "m7-udp",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3400.0, 85.0, 125.0, 22.0 ],
                    "text": "udpreceive 9000"
                }
            },
            {
                "box": {
                    "id": "m7-js",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 6,
                    "outlettype": [ "", "", "", "", "", "" ],
                    "patching_rect": [ 3400.0, 150.0, 175.0, 22.0 ],
                    "saved_object_attributes": {
                        "filename": "m7_user_receiver.js",
                        "parameter_enable": 0
                    },
                    "text": "js m7_user_receiver.js"
                }
            },
            {
                "box": {
                    "id": "m7-arm",
                    "maxclass": "toggle",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "int" ],
                    "parameter_enable": 0,
                    "patching_rect": [ 3630.0, 85.0, 24.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "m7-arm-label",
                    "maxclass": "comment",
                    "numinlets": 1,
                    "numoutlets": 0,
                    "patching_rect": [ 3660.0, 85.0, 155.0, 20.0 ],
                    "text": "ARM M7 output"
                }
            },
            {
                "box": {
                    "id": "m7-arm-msg",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3630.0, 115.0, 95.0, 22.0 ],
                    "text": "prepend arm"
                }
            },
            {
                "box": {
                    "id": "m7-arm-init",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3800.0, 85.0, 95.0, 22.0 ],
                    "text": "loadmess 0"
                }
            },
            {
                "box": {
                    "id": "m7-test",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3860.0, 115.0, 75.0, 22.0 ],
                    "text": "localtest"
                }
            },
            {
                "box": {
                    "id": "m7-stop",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3940.0, 115.0, 60.0, 22.0 ],
                    "text": "stop"
                }
            },
            {
                "box": {
                    "id": "m7-status",
                    "maxclass": "newobj",
                    "numinlets": 11,
                    "numoutlets": 11,
                    "outlettype": [ "", "", "", "", "", "", "", "", "", "", "" ],
                    "patching_rect": [ 3820.0, 200.0, 520.0, 22.0 ],
                    "text": "route status connection stage phrase cutoff velocity_scale notes arm voices pad_notes"
                }
            },
            {
                "box": {
                    "id": "m7-status-text",
                    "maxclass": "message",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3820.0, 250.0, 260.0, 22.0 ],
                    "text": "FADE_HEARTBEAT_TIMEOUT"
                }
            },
            {
                "box": {
                    "id": "m7-status-set",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 3820.0, 225.0, 90.0, 22.0 ],
                    "text": "prepend set"
                }
            },
            {
                "box": {
                    "id": "m7-arm-set",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "" ],
                    "patching_rect": [ 4120.0, 250.0, 95.0, 22.0 ],
                    "text": "prepend set"
                }
            },
            {
                "box": {
                    "id": "m7-voices",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 285.0, 235.0, 22.0 ],
                    "text": "poly~ m7_user_voice 32 @steal 0",
                    "varname": "poly~_AB"
                }
            },
            {
                "box": {
                    "id": "m7-pad",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3650.0, 285.0, 235.0, 22.0 ],
                    "text": "poly~ m7_pad_voice 16 @steal 0",
                    "varname": "poly~_AA"
                }
            },
            {
                "box": {
                    "id": "m7-sum",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 335.0, 45.0, 22.0 ],
                    "text": "+~"
                }
            },
            {
                "box": {
                    "id": "m7-noise",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3900.0, 285.0, 55.0, 22.0 ],
                    "text": "pink~"
                }
            },
            {
                "box": {
                    "id": "m7-noise-ramp",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 3990.0, 285.0, 75.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "m7-noise-mul",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3900.0, 335.0, 45.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "m7-bed",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 385.0, 45.0, 22.0 ],
                    "text": "+~"
                }
            },
            {
                "box": {
                    "id": "m7-cutoff-ramp",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 3650.0, 385.0, 100.0, 22.0 ],
                    "text": "line~ 5000."
                }
            },
            {
                "box": {
                    "id": "m7-filter",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 4,
                    "outlettype": [ "signal", "signal", "signal", "signal" ],
                    "patching_rect": [ 3400.0, 435.0, 130.0, 22.0 ],
                    "text": "svf~ 5000. 0.1"
                }
            },
            {
                "box": {
                    "id": "m7-dry",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 460.0, 75.0, 22.0 ],
                    "text": "*~ 0.88"
                }
            },
            {
                "box": {
                    "id": "m7-wet",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3540.0, 510.0, 75.0, 22.0 ],
                    "text": "*~ 0.12"
                }
            },
            {
                "box": {
                    "id": "m7-mix",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 550.0, 45.0, 22.0 ],
                    "text": "+~"
                }
            },
            {
                "box": {
                    "id": "m7-gate-ramp",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 2,
                    "outlettype": [ "signal", "bang" ],
                    "patching_rect": [ 3650.0, 480.0, 75.0, 22.0 ],
                    "text": "line~ 0."
                }
            },
            {
                "box": {
                    "id": "m7-gate",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 480.0, 45.0, 22.0 ],
                    "text": "*~"
                }
            },
            {
                "box": {
                    "id": "m7-trim",
                    "maxclass": "newobj",
                    "numinlets": 2,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 530.0, 115.0, 22.0 ],
                    "text": "*~ 0.125893"
                }
            },
            {
                "box": {
                    "id": "m7-limit",
                    "maxclass": "newobj",
                    "numinlets": 3,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patching_rect": [ 3400.0, 575.0, 150.0, 22.0 ],
                    "text": "clip~ -0.707 0.707"
                }
            },
            {
                "box": {
                    "id": "m7-dac",
                    "maxclass": "ezdac~",
                    "numinlets": 2,
                    "numoutlets": 0,
                    "patching_rect": [ 3400.0, 635.0, 50.0, 22.0 ]
                }
            },
            {
                "box": {
                    "id": "m7-reverb",
                    "maxclass": "newobj",
                    "numinlets": 1,
                    "numoutlets": 1,
                    "outlettype": [ "signal" ],
                    "patcher": {
                        "fileversion": 1,
                        "appversion": {
                            "major": 9,
                            "minor": 1,
                            "revision": 4,
                            "architecture": "x64",
                            "modernui": 1
                        },
                        "classnamespace": "box",
                        "rect": [ 50.0, 50.0, 740.0, 410.0 ],
                        "boxes": [
                            {
                                "box": {
                                    "id": "title",
                                    "maxclass": "comment",
                                    "numinlets": 1,
                                    "numoutlets": 0,
                                    "patching_rect": [ 25.0, 15.0, 660.0, 45.0 ],
                                    "text": "Fixed quiet test ambience. Four feedback combs + two allpass filters. No adaptive reverb control."
                                }
                            },
                            {
                                "box": {
                                    "comment": "",
                                    "id": "input",
                                    "index": 1,
                                    "maxclass": "inlet",
                                    "numinlets": 0,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 30.0, 75.0, 30.0, 30.0 ]
                                }
                            },
                            {
                                "box": {
                                    "id": "comb0",
                                    "maxclass": "newobj",
                                    "numinlets": 5,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 25.0, 130.0, 165.0, 22.0 ],
                                    "text": "comb~ 100. 29.7 0. 0.16 0.72"
                                }
                            },
                            {
                                "box": {
                                    "id": "comb1",
                                    "maxclass": "newobj",
                                    "numinlets": 5,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 195.0, 130.0, 165.0, 22.0 ],
                                    "text": "comb~ 100. 37.1 0. 0.16 0.72"
                                }
                            },
                            {
                                "box": {
                                    "id": "comb2",
                                    "maxclass": "newobj",
                                    "numinlets": 5,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 365.0, 130.0, 165.0, 22.0 ],
                                    "text": "comb~ 100. 41.1 0. 0.16 0.72"
                                }
                            },
                            {
                                "box": {
                                    "id": "comb3",
                                    "maxclass": "newobj",
                                    "numinlets": 5,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 535.0, 130.0, 165.0, 22.0 ],
                                    "text": "comb~ 100. 43.7 0. 0.16 0.72"
                                }
                            },
                            {
                                "box": {
                                    "id": "sum1",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 110.0, 185.0, 60.0, 22.0 ],
                                    "text": "+~"
                                }
                            },
                            {
                                "box": {
                                    "id": "sum2",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 455.0, 185.0, 60.0, 22.0 ],
                                    "text": "+~"
                                }
                            },
                            {
                                "box": {
                                    "id": "sum3",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 280.0, 225.0, 60.0, 22.0 ],
                                    "text": "+~"
                                }
                            },
                            {
                                "box": {
                                    "id": "norm",
                                    "maxclass": "newobj",
                                    "numinlets": 2,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 280.0, 265.0, 70.0, 22.0 ],
                                    "text": "*~ 0.25"
                                }
                            },
                            {
                                "box": {
                                    "id": "ap1",
                                    "maxclass": "newobj",
                                    "numinlets": 3,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 80.0, 310.0, 150.0, 22.0 ],
                                    "text": "allpass~ 20. 5. 0.5"
                                }
                            },
                            {
                                "box": {
                                    "id": "ap2",
                                    "maxclass": "newobj",
                                    "numinlets": 3,
                                    "numoutlets": 1,
                                    "outlettype": [ "signal" ],
                                    "patching_rect": [ 280.0, 310.0, 155.0, 22.0 ],
                                    "text": "allpass~ 20. 1.7 0.5"
                                }
                            },
                            {
                                "box": {
                                    "comment": "",
                                    "id": "output",
                                    "index": 1,
                                    "maxclass": "outlet",
                                    "numinlets": 1,
                                    "numoutlets": 0,
                                    "patching_rect": [ 500.0, 310.0, 30.0, 30.0 ]
                                }
                            }
                        ],
                        "lines": [
                            {
                                "patchline": {
                                    "destination": [ "ap2", 0 ],
                                    "source": [ "ap1", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "output", 0 ],
                                    "source": [ "ap2", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "sum1", 0 ],
                                    "source": [ "comb0", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "sum1", 1 ],
                                    "source": [ "comb1", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "sum2", 0 ],
                                    "source": [ "comb2", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "sum2", 1 ],
                                    "source": [ "comb3", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "comb0", 0 ],
                                    "order": 3,
                                    "source": [ "input", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "comb1", 0 ],
                                    "order": 2,
                                    "source": [ "input", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "comb2", 0 ],
                                    "order": 1,
                                    "source": [ "input", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "comb3", 0 ],
                                    "order": 0,
                                    "source": [ "input", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "ap1", 0 ],
                                    "source": [ "norm", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "sum3", 0 ],
                                    "source": [ "sum1", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "sum3", 1 ],
                                    "source": [ "sum2", 0 ]
                                }
                            },
                            {
                                "patchline": {
                                    "destination": [ "norm", 0 ],
                                    "source": [ "sum3", 0 ]
                                }
                            }
                        ]
                    },
                    "patching_rect": [ 3650.0, 460.0, 155.0, 22.0 ],
                    "text": "p fixed_test_reverb"
                }
            }
        ],
        "lines": [
            {
                "patchline": {
                    "destination": [ "m7-arm-msg", 0 ],
                    "source": [ "m7-arm", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-arm", 0 ],
                    "source": [ "m7-arm-init", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-js", 0 ],
                    "source": [ "m7-arm-msg", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-arm", 0 ],
                    "source": [ "m7-arm-set", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-filter", 0 ],
                    "source": [ "m7-bed", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-filter", 1 ],
                    "source": [ "m7-cutoff-ramp", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-mix", 0 ],
                    "source": [ "m7-dry", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-dry", 0 ],
                    "order": 1,
                    "source": [ "m7-filter", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-reverb", 0 ],
                    "order": 0,
                    "source": [ "m7-filter", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-trim", 0 ],
                    "source": [ "m7-gate", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-gate", 1 ],
                    "source": [ "m7-gate-ramp", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-cutoff-ramp", 0 ],
                    "source": [ "m7-js", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-gate-ramp", 0 ],
                    "source": [ "m7-js", 2 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-noise-ramp", 0 ],
                    "source": [ "m7-js", 4 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-pad", 0 ],
                    "source": [ "m7-js", 3 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-status", 0 ],
                    "source": [ "m7-js", 5 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-voices", 0 ],
                    "source": [ "m7-js", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-dac", 1 ],
                    "order": 0,
                    "source": [ "m7-limit", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-dac", 0 ],
                    "order": 1,
                    "source": [ "m7-limit", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-gate", 0 ],
                    "source": [ "m7-mix", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-noise-mul", 0 ],
                    "source": [ "m7-noise", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-bed", 1 ],
                    "source": [ "m7-noise-mul", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-noise-mul", 1 ],
                    "source": [ "m7-noise-ramp", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-sum", 1 ],
                    "source": [ "m7-pad", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-wet", 0 ],
                    "source": [ "m7-reverb", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-arm-set", 0 ],
                    "source": [ "m7-status", 7 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-status-set", 0 ],
                    "source": [ "m7-status", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-status-text", 0 ],
                    "source": [ "m7-status-set", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-js", 0 ],
                    "source": [ "m7-stop", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-bed", 0 ],
                    "source": [ "m7-sum", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-js", 0 ],
                    "source": [ "m7-test", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-limit", 0 ],
                    "source": [ "m7-trim", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-js", 0 ],
                    "source": [ "m7-udp", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-sum", 0 ],
                    "source": [ "m7-voices", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "m7-mix", 1 ],
                    "source": [ "m7-wet", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-17", 0 ],
                    "source": [ "obj-1", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-105", 0 ],
                    "source": [ "obj-100", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-46", 0 ],
                    "source": [ "obj-1003", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-45", 0 ],
                    "source": [ "obj-1005", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-46", 1 ],
                    "source": [ "obj-1008", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-122", 0 ],
                    "order": 1,
                    "source": [ "obj-102", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-99", 0 ],
                    "order": 0,
                    "source": [ "obj-102", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-62", 0 ],
                    "order": 0,
                    "source": [ "obj-1035", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-68", 0 ],
                    "source": [ "obj-1035", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-70", 1 ],
                    "order": 1,
                    "source": [ "obj-1035", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-49", 0 ],
                    "source": [ "obj-104", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-97", 0 ],
                    "source": [ "obj-105", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-102", 0 ],
                    "source": [ "obj-106", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-92", 0 ],
                    "source": [ "obj-107", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-100", 0 ],
                    "source": [ "obj-109", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1140", 0 ],
                    "source": [ "obj-11", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1106", 0 ],
                    "source": [ "obj-1103", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1105", 0 ],
                    "source": [ "obj-1104", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1106", 1 ],
                    "source": [ "obj-1105", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1107", 0 ],
                    "source": [ "obj-1106", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1126", 0 ],
                    "source": [ "obj-1107", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1109", 0 ],
                    "source": [ "obj-1108", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1112", 0 ],
                    "source": [ "obj-1109", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1111", 0 ],
                    "source": [ "obj-1110", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1112", 1 ],
                    "source": [ "obj-1111", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1113", 0 ],
                    "source": [ "obj-1112", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1126", 1 ],
                    "source": [ "obj-1113", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1115", 0 ],
                    "source": [ "obj-1114", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1118", 0 ],
                    "source": [ "obj-1115", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1117", 0 ],
                    "source": [ "obj-1116", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1118", 1 ],
                    "source": [ "obj-1117", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1119", 0 ],
                    "source": [ "obj-1118", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1127", 0 ],
                    "source": [ "obj-1119", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1121", 0 ],
                    "source": [ "obj-1120", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1124", 0 ],
                    "source": [ "obj-1121", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1123", 0 ],
                    "source": [ "obj-1122", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1124", 1 ],
                    "source": [ "obj-1123", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1125", 0 ],
                    "source": [ "obj-1124", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1127", 1 ],
                    "source": [ "obj-1125", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1128", 0 ],
                    "source": [ "obj-1126", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1128", 1 ],
                    "source": [ "obj-1127", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 1 ],
                    "source": [ "obj-1129", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 0 ],
                    "source": [ "obj-1129", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1136", 0 ],
                    "source": [ "obj-1131", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1138", 0 ],
                    "source": [ "obj-1136", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1138", 1 ],
                    "order": 0,
                    "source": [ "obj-1137", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-54", 1 ],
                    "order": 1,
                    "source": [ "obj-1137", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1139", 0 ],
                    "source": [ "obj-1138", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1140", 1 ],
                    "source": [ "obj-1139", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1136", 1 ],
                    "order": 0,
                    "source": [ "obj-114", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-53", 1 ],
                    "order": 1,
                    "source": [ "obj-114", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 1 ],
                    "source": [ "obj-1140", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 0 ],
                    "source": [ "obj-1140", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-50", 0 ],
                    "source": [ "obj-117", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-58", 0 ],
                    "source": [ "obj-118", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-114", 0 ],
                    "source": [ "obj-12", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 6 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 5 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 4 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 3 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 2 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-1200", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 6 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 5 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 4 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 3 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 2 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-1200", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 6 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 5 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 4 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 3 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 2 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-1200", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1129", 1 ],
                    "order": 0,
                    "source": [ "obj-1209", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1129", 0 ],
                    "order": 1,
                    "source": [ "obj-1209", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1209", 1 ],
                    "source": [ "obj-1210", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-92", 1 ],
                    "source": [ "obj-122", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-53", 2 ],
                    "source": [ "obj-124", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1136", 2 ],
                    "source": [ "obj-125", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-15", 0 ],
                    "source": [ "obj-13", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-137", 0 ],
                    "source": [ "obj-133", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-133", 0 ],
                    "source": [ "obj-135", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-41", 0 ],
                    "source": [ "obj-139", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1035", 2 ],
                    "order": 1,
                    "source": [ "obj-14", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-16", 0 ],
                    "order": 2,
                    "source": [ "obj-14", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-62", 2 ],
                    "order": 0,
                    "source": [ "obj-14", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1", 0 ],
                    "source": [ "obj-15", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-20", 0 ],
                    "source": [ "obj-16", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-19", 0 ],
                    "source": [ "obj-17", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 1 ],
                    "source": [ "obj-18", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 0 ],
                    "source": [ "obj-18", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-40", 0 ],
                    "source": [ "obj-19", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-23", 0 ],
                    "source": [ "obj-2", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-62", 1 ],
                    "source": [ "obj-20", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-18", 1 ],
                    "source": [ "obj-21", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-18", 0 ],
                    "source": [ "obj-21", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-4", 0 ],
                    "source": [ "obj-22", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-25", 0 ],
                    "order": 0,
                    "source": [ "obj-23", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-30", 0 ],
                    "order": 1,
                    "source": [ "obj-23", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-114", 0 ],
                    "source": [ "obj-24", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-19", 1 ],
                    "source": [ "obj-26", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-26", 0 ],
                    "source": [ "obj-27", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-26", 1 ],
                    "source": [ "obj-28", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-8", 0 ],
                    "source": [ "obj-3", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-4", 1 ],
                    "order": 0,
                    "source": [ "obj-30", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-44", 1 ],
                    "order": 1,
                    "source": [ "obj-30", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-28", 0 ],
                    "source": [ "obj-32", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-13", 0 ],
                    "order": 3,
                    "source": [ "obj-33", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-3", 0 ],
                    "order": 0,
                    "source": [ "obj-33", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-32", 0 ],
                    "order": 1,
                    "source": [ "obj-33", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-34", 0 ],
                    "order": 2,
                    "source": [ "obj-33", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-27", 0 ],
                    "source": [ "obj-34", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-39", 0 ],
                    "source": [ "obj-36", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-20", 1 ],
                    "source": [ "obj-39", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-43", 0 ],
                    "source": [ "obj-4", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-21", 0 ],
                    "source": [ "obj-40", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-75", 0 ],
                    "source": [ "obj-41", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-17", 1 ],
                    "source": [ "obj-44", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1200", 0 ],
                    "order": 1,
                    "source": [ "obj-45", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-42", 0 ],
                    "order": 0,
                    "source": [ "obj-45", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1005", 0 ],
                    "source": [ "obj-46", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-18", 0 ],
                    "source": [ "obj-47", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-53", 0 ],
                    "source": [ "obj-48", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-102", 0 ],
                    "source": [ "obj-49", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1129", 0 ],
                    "source": [ "obj-5", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-118", 0 ],
                    "order": 1,
                    "source": [ "obj-50", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-52", 1 ],
                    "order": 0,
                    "source": [ "obj-50", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-54", 0 ],
                    "source": [ "obj-53", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-55", 0 ],
                    "source": [ "obj-54", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1140", 0 ],
                    "source": [ "obj-55", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-67", 1 ],
                    "order": 0,
                    "source": [ "obj-58", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-67", 0 ],
                    "order": 1,
                    "source": [ "obj-58", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-58", 1 ],
                    "source": [ "obj-60", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-63", 0 ],
                    "source": [ "obj-62", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1209", 0 ],
                    "source": [ "obj-63", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-63", 1 ],
                    "source": [ "obj-64", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-14", 0 ],
                    "source": [ "obj-66", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 1 ],
                    "source": [ "obj-67", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1045", 0 ],
                    "source": [ "obj-67", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-64", 0 ],
                    "source": [ "obj-68", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-100", 0 ],
                    "source": [ "obj-7", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-74", 0 ],
                    "source": [ "obj-73", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-84", 0 ],
                    "source": [ "obj-74", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-40", 1 ],
                    "source": [ "obj-75", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1035", 1 ],
                    "order": 1,
                    "source": [ "obj-77", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-79", 0 ],
                    "order": 0,
                    "source": [ "obj-77", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-9", 1 ],
                    "source": [ "obj-8", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-107", 0 ],
                    "source": [ "obj-81", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-73", 0 ],
                    "order": 2,
                    "source": [ "obj-83", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-76", 0 ],
                    "order": 0,
                    "source": [ "obj-83", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-77", 0 ],
                    "order": 1,
                    "source": [ "obj-83", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-1035", 0 ],
                    "source": [ "obj-84", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-9", 0 ],
                    "order": 1,
                    "source": [ "obj-87", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-98", 0 ],
                    "order": 0,
                    "source": [ "obj-87", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-109", 0 ],
                    "order": 1,
                    "source": [ "obj-89", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-7", 0 ],
                    "order": 0,
                    "source": [ "obj-89", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-2", 1 ],
                    "order": 0,
                    "source": [ "obj-9", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-2", 0 ],
                    "order": 1,
                    "source": [ "obj-9", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-44", 0 ],
                    "order": 2,
                    "source": [ "obj-9", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-87", 0 ],
                    "source": [ "obj-92", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-81", 0 ],
                    "order": 1,
                    "source": [ "obj-95", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-96", 0 ],
                    "order": 0,
                    "source": [ "obj-95", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-112", 0 ],
                    "source": [ "obj-97", 0 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-113", 0 ],
                    "source": [ "obj-97", 1 ]
                }
            },
            {
                "patchline": {
                    "destination": [ "obj-115", 0 ],
                    "source": [ "obj-97", 2 ]
                }
            }
        ],
        "parameters": {
            "obj-1129": [ "live.gain~[2]", "live.gain~[1]", 0 ],
            "obj-1140": [ "live.gain~[3]", "live.gain~[2]", 0 ],
            "obj-18": [ "live.gain~", "live.gain~", 0 ],
            "obj-67": [ "live.gain~[1]", "live.gain~[1]", 0 ],
            "parameterbanks": {
                "0": {
                    "index": 0,
                    "name": "",
                    "parameters": [ "-", "-", "-", "-", "-", "-", "-", "-" ],
                    "buttons": [ "-", "-", "-", "-", "-", "-", "-", "-" ]
                }
            },
            "inherited_shortname": 1
        },
        "autosave": 0
    }
}