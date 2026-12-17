{
	"patcher" : 	{
		"fileversion" : 1,
		"appversion" : 		{
			"major" : 9,
			"minor" : 0,
			"revision" : 5,
			"architecture" : "x64",
			"modernui" : 1
		}
,
		"classnamespace" : "box",
		"rect" : [ 851.0, 182.0, 1010.0, 465.0 ],
		"gridsize" : [ 15.0, 15.0 ],
		"boxes" : [ 			{
				"box" : 				{
					"id" : "title",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 24.0, 15.0, 250.0, 20.0 ],
					"text" : "SomnoSync OSC Receiver"
				}

			}
, 			{
				"box" : 				{
					"id" : "udp",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 24.0, 54.0, 120.0, 22.0 ],
					"text" : "udpreceive 9000"
				}

			}
, 			{
				"box" : 				{
					"id" : "osc-route",
					"maxclass" : "newobj",
					"numinlets" : 2,
					"numoutlets" : 2,
					"outlettype" : [ "", "" ],
					"patching_rect" : [ 24.0, 94.0, 195.0, 22.0 ],
					"text" : "route /somnosync/midi/note"
				}

			}
, 			{
				"box" : 				{
					"id" : "note-tag",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 24.0, 136.0, 91.0, 22.0 ],
					"text" : "prepend note"
				}

			}
, 			{
				"box" : 				{
					"id" : "view-tag",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 496.0, 136.0, 105.0, 22.0 ],
					"text" : "prepend m7note"
				}

			}
, 			{
				"box" : 				{
					"id" : "view-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 496.0, 170.0, 127.0, 22.0 ],
					"text" : "s somno_lcd_notes"
				}

			}
, 			{
				"box" : 				{
					"id" : "arm",
					"maxclass" : "toggle",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "int" ],
					"parameter_enable" : 0,
					"patching_rect" : [ 306.0, 136.0, 22.0, 22.0 ]
				}

			}
, 			{
				"box" : 				{
					"id" : "arm-label",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 336.0, 136.0, 87.0, 23.0 ],
					"text" : "允许发声"
				}

			}
, 			{
				"box" : 				{
					"id" : "arm-tag",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 306.0, 170.0, 89.0, 22.0 ],
					"text" : "prepend arm"
				}

			}
, 			{
				"box" : 				{
					"id" : "session",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 169.0, 218.0, 190.0, 22.0 ],
					"saved_object_attributes" : 					{
						"filename" : "somno_osc_session.js",
						"parameter_enable" : 0
					}
,
					"text" : "js somno_osc_session.js"
				}

			}
, 			{
				"box" : 				{
					"id" : "out-route",
					"maxclass" : "newobj",
					"numinlets" : 7,
					"numoutlets" : 7,
					"outlettype" : [ "", "", "", "", "", "", "" ],
					"patching_rect" : [ 169.0, 258.0, 620.0, 22.0 ],
					"text" : "route note gate bed status cutoff velocity_scale"
				}

			}
, 			{
				"box" : 				{
					"id" : "notes-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 24.0, 318.0, 136.0, 22.0 ],
					"text" : "s somno_engine_notes"
				}

			}
, 			{
				"box" : 				{
					"id" : "gate-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 171.0, 318.0, 131.0, 22.0 ],
					"text" : "s somno_engine_gate"
				}

			}
, 			{
				"box" : 				{
					"id" : "bed-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 307.0, 318.0, 119.0, 22.0 ],
					"text" : "s somno_bed_gain"
				}

			}
, 			{
				"box" : 				{
					"id" : "status-set",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 457.0, 318.0, 83.0, 22.0 ],
					"text" : "prepend set"
				}

			}
, 			{
				"box" : 				{
					"id" : "status",
					"maxclass" : "message",
					"numinlets" : 2,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 457.0, 352.0, 220.0, 22.0 ],
					"text" : "PROFILE_W"
				}

			}
, 			{
				"box" : 				{
					"id" : "notes-label",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 24.0, 347.0, 140.0, 23.0 ],
					"text" : "音高 · 力度 · 轨道"
				}

			}
, 			{
				"box" : 				{
					"id" : "gate-label",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 171.0, 347.0, 136.0, 23.0 ],
					"text" : "总输出 · 渐变毫秒"
				}

			}
, 			{
				"box" : 				{
					"id" : "bed-label",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 307.0, 347.0, 136.0, 22.0 ],
					"text" : "背景音量与 Pad 开关"
				}

			}
, 			{
				"box" : 				{
					"id" : "open-lcd",
					"maxclass" : "message",
					"numinlets" : 2,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 496.0, 54.0, 247.0, 22.0 ],
					"text" : "loadunique SomnoSync_LCD_Notes.maxpat"
				}

			}
, 			{
				"box" : 				{
					"id" : "pcontrol",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 496.0, 94.0, 55.0, 22.0 ],
					"text" : "pcontrol"
				}

			}
, 			{
				"box" : 				{
					"id" : "pad-level-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 428.0, 291.0, 75.0, 22.0 ],
					"text" : "s volumn"
				}

			}
, 			{
				"box" : 				{
					"id" : "pad-level-label",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 387.0, 383.0, 93.0, 23.0 ],
					"text" : "Pad 基础音量"
				}

			}
, 			{
				"box" : 				{
					"id" : "status-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 506.097573041915894, 391.46342396736145, 70.0, 22.0 ],
					"text" : "s status"
				}

			}
, 			{
				"box" : 				{
					"id" : "noise-range",
					"maxclass" : "newobj",
					"numinlets" : 3,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 680.0, 308.0, 110.0, 22.0 ],
					"text" : "clip 800. 2000."
				}

			}
, 			{
				"box" : 				{
					"id" : "normalize-cutoff",
					"maxclass" : "newobj",
					"numinlets" : 6,
					"numoutlets" : 1,
					"outlettype" : [ "" ],
					"patching_rect" : [ 680.0, 343.0, 144.0, 22.0 ],
					"text" : "scale 800. 2000. 0. 1."
				}

			}
, 			{
				"box" : 				{
					"id" : "cutoff-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 680.0, 378.0, 72.0, 22.0 ],
					"text" : "s cutoff"
				}

			}
, 			{
				"box" : 				{
					"id" : "cutoff-label",
					"maxclass" : "comment",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 756.0, 378.0, 143.0, 22.0 ],
					"text" : "粉噪截止 Hz → 0–1"
				}

			}
, 			{
				"box" : 				{
					"id" : "velocity-out",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 848.0, 309.0, 110.0, 22.0 ],
					"text" : "s velocity_scale"
				}

			}
, 			{
				"box" : 				{
					"id" : "status-route",
					"maxclass" : "newobj",
					"numinlets" : 8,
					"numoutlets" : 8,
					"outlettype" : [ "", "", "", "", "", "", "", "" ],
					"patching_rect" : [ 1019.148928880691528, 312.765955209732056, 570.0, 22.0 ],
					"text" : "route stage connection pad_notes phrase arm notes voices"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-stage",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1019.148928880691528, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s stage"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-connection",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1108.510630369186401, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s connection"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-pad_notes",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1197.872331857681274, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s pad_notes"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-phrase",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1287.234033346176147, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s phrase"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-arm",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1378.723394393920898, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s arm"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-notes",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1468.085095882415771, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s notes"
				}

			}
, 			{
				"box" : 				{
					"id" : "s-voices",
					"maxclass" : "newobj",
					"numinlets" : 1,
					"numoutlets" : 0,
					"patching_rect" : [ 1557.446797370910645, 372.340422868728638, 86.0, 22.0 ],
					"text" : "s voices"
				}

			}
 ],
		"lines" : [ 			{
				"patchline" : 				{
					"destination" : [ "arm-tag", 0 ],
					"source" : [ "arm", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "session", 0 ],
					"source" : [ "arm-tag", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "normalize-cutoff", 0 ],
					"source" : [ "noise-range", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "cutoff-out", 0 ],
					"source" : [ "normalize-cutoff", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "session", 0 ],
					"source" : [ "note-tag", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "pcontrol", 0 ],
					"source" : [ "open-lcd", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "note-tag", 0 ],
					"order" : 1,
					"source" : [ "osc-route", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "session", 0 ],
					"source" : [ "osc-route", 1 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "view-tag", 0 ],
					"order" : 0,
					"source" : [ "osc-route", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "bed-out", 0 ],
					"order" : 1,
					"source" : [ "out-route", 2 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "gate-out", 0 ],
					"source" : [ "out-route", 1 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "noise-range", 0 ],
					"source" : [ "out-route", 4 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "notes-out", 0 ],
					"source" : [ "out-route", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "pad-level-out", 0 ],
					"order" : 0,
					"source" : [ "out-route", 2 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "status-out", 0 ],
					"order" : 0,
					"source" : [ "out-route", 3 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "status-route", 0 ],
					"source" : [ "out-route", 6 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "status-set", 0 ],
					"order" : 1,
					"source" : [ "out-route", 3 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "velocity-out", 0 ],
					"source" : [ "out-route", 5 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "out-route", 0 ],
					"source" : [ "session", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-arm", 0 ],
					"source" : [ "status-route", 4 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-connection", 0 ],
					"source" : [ "status-route", 1 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-notes", 0 ],
					"source" : [ "status-route", 5 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-pad_notes", 0 ],
					"source" : [ "status-route", 2 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-phrase", 0 ],
					"source" : [ "status-route", 3 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-stage", 0 ],
					"source" : [ "status-route", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "s-voices", 0 ],
					"source" : [ "status-route", 6 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "status", 0 ],
					"source" : [ "status-set", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "osc-route", 0 ],
					"source" : [ "udp", 0 ]
				}

			}
, 			{
				"patchline" : 				{
					"destination" : [ "view-out", 0 ],
					"source" : [ "view-tag", 0 ]
				}

			}
 ],
		"originid" : "pat-4178",
		"dependency_cache" : [ 			{
				"name" : "somno_osc_session.js",
				"bootpath" : "E:/自建/教学工作资料大全/学生上课记录+文件/其他/Terry/12.7调整/SomnoSync_M7_联调项目_2026-12-05/SomnoSync_M7_Max_Interface/SomnoSync_M7_分离版/code",
				"patcherrelativepath" : "../code",
				"type" : "TEXT",
				"implicit" : 1
			}
 ],
		"autosave" : 0
	}

}
