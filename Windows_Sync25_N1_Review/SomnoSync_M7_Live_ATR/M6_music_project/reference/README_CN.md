# M6 Unified Phrase Skeleton v0.1

This package combines the MusicXML melody transcription supplied in the conversation with the existing M6 W MIDI metadata.

Files:
- M6_Unified_Phrase_Skeleton_v0_1.json: MusicXML measure/event structure, W MIDI metadata, alignment caveats, N1 policy.
- M6_Score_to_MIDI_Pitch_Alignment.csv: ordered pitch alignment for review.

Important:
- The MusicXML is a single-staff melody skeleton, not a complete piano score.
- It contains 51 score note events (pickup + measures 1–16) versus 195 melody events in the W MIDI.
- MusicXML tempo is 66 BPM; W MIDI tempo is 80 BPM.
- Exact ordered pitch alignment does not establish timing alignment or prove unmatched MIDI notes are ornaments.
- Final measure 16 contains only two quarter-note beats in the supplied transcription; confirm whether a rest is missing or the bar is intentionally incomplete.
- Do not use the current alignment to auto-delete MIDI events.
- N1 v10 is for regression comparison only, not a generation input.


## 已确认的材料分工

- MusicXML：作为主题骨架，提供主题身份、旋律音高顺序、记谱小节与时值关系。
- M6 W MIDI：作为实际编曲与时间基线，提供 120 秒时间轴、80 BPM、和弦、低音、八度强化和 MIDI 力度。
- M6 N1 v10：只作为回归参考，不参与 N1 生成时的选音决策。

MusicXML 的 66 BPM 不覆盖 W MIDI 的 80 BPM；51 个乐谱音符也不假定与 W 的 195 个旋律事件一一对应。


## v0.3 新增：MusicXML 与 W 首段旋律对应

51 个 MusicXML 旋律音符按顺序与 W MIDI 前 36 秒旋律完成 51/51 音高匹配。W 首段共 54 个旋律事件，其中 3 个未被 MusicXML 主旋律骨架匹配的事件列为“额外编曲事件候选”，不自动认定为装饰音或删除对象。按乐谱拍位拟合 W 起音时间，得到约 0.7512 秒/四分音符（约 79.9 BPM），与 W MIDI 80 BPM 一致；MusicXML 66 BPM 作为记谱速度，不覆盖 W 的实际播放速度。


## v0.4 新增：跨段主题映射

- A/B 的 54 个 MIDI 旋律事件音高序列完全一致，B 相对 A 整体偏移 +36 秒。
- C 的 54 个起音组在折叠同起点八度重复后，得到与 A 完全一致的 54 事件基线，整体偏移 +72 秒。
- C 有 19/54 个起音组含八度重复；原始 C 旋律轨 73 个事件，折叠后 54 个基线事件。
- 51 个 MusicXML 主旋律音符可按顺序映射到 A/B/C 三次主题呈现。每次另有 3 个 MIDI 添加事件，其角色尚未确认，禁止自动删除。
