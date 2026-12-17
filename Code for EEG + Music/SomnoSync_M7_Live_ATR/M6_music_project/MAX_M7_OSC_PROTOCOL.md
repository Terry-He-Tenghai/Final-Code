# SomnoSync M7 Lite — Python / Max OSC 契约（Phase 4）

## 1. 职责与实际完成状态

**Python 决定音乐与时间；Max 执行音源、DSP 和输出保护。**

| 事项 | Python | Max |
|---|---|---|
| EEG/参考标签解释、分期稳定规则、arousal 插值 | 决定 | 不重复判断 |
| 每 4 小节生成、v6 的 28 个核心锚点保护 | 决定 | 不再删音或重新编曲 |
| 音高、和声、时值、MIDI velocity、note_on/off 时序 | 决定并调度 | 按接收事件执行 |
| W/N1 预制 MIDI 兜底 | 选择资产并沿同一乐曲时间轴发送音符 | 只显示兜底状态，不启动独立播放器 |
| `cutoff_hz` 目标 | 发出 | 平滑并执行低通滤波 |
| `velocity_scale` | 已在生成/兜底事件中应用 | 仅显示审计，**不得再乘一次** |
| 音源、包络、固定混响、Pad、粉红噪声、输出 trim、淡出 | 不在 Python 合成音频 | 执行 |
| 接收端失联保护与最终输出 | 发送 transport heartbeat / stop | 独立看门狗、释音、淡出、数字采样值封顶 |

已提供 `max/SomnoSync_M7_Receiver.maxpat`、两个 poly~ 音源子文件、ES5 接收脚本与本机说明。JSON 图结构和 JS Mock 测试已经执行；**当前环境没有 Max/MSP，尚未验证 Max 实际加载、音频设备、滤波响应、听感、音量和端到端时延。** 本版音色为测试振荡器，不是 v6 试听时的钢琴音色。

## 2. 传输约定

- OSC 1.0 单消息，经 UDP；当前只使用 `i`、`f`、`s` 类型，不发送 bundle 或定时标签。
- Python 默认目的地址：`127.0.0.1:9000`。Max 使用原生 `udpreceive 9000`，直接输出已解析的 Max 消息；本 Patch 不依赖外部 OSC 解码器。
- Max 的端口监听不等于验证发送方身份。第一版只按本机回环链路验收，不承诺公网、跨机安全或可靠送达。
- `tick` 是 Python 时间轴上的绝对 MIDI tick，供审计和和弦成组使用；Max 不据此另建调度器。Python 在事件到期时发送。
- **默认 CLI 离线。** 只有显式 `--realtime --osc` 才发送；不允许加速的整夜离线回放直接灌入声音链路。
- Max 默认输出 gate 为 0，并要求用户手动 ARM；OSC 消息不能替用户开启输出。没有 heartbeat 时只允许用户手动本地 C4 试音。

`udpreceive` 的默认 OSC 解码行为见 [Cycling ’74 官方文档](https://docs.cycling74.com/legacy/max8/refpages/udpreceive)。

## 3. 消息表

表内 `int` 对应 OSC `i`，`float` 对应 `f`，`string` 对应 `s`。参数数量与顺序固定。

| OSC 地址 | 参数顺序 | Max 行为 |
|---|---|---|
| `/somnosync/midi/note` | `pitch:int, velocity:int, channel:int, track_id:int, tick:int` | `velocity > 0` 起音；`velocity = 0` 释音 |
| `/somnosync/phrase/commit` | `phrase_index:int, cutoff_hz:float, velocity_scale:float` | **纯审计/界面更新**，不启动声音、不恢复状态、不改变 DSP |
| `/somnosync/control/profile` | `stage:string, cutoff_hz:float, velocity_scale:float` | 仅 W/N1；启用该可信状态并平滑滤波目标 |
| `/somnosync/control/stop_melody` | `stage:string` | 仅 N2/N3/REM；禁止新旋律，已起音音符等待原定 note_off |
| `/somnosync/control/safe_hold` | `reason:string, fade_after_s:float, fade_duration_s:float` | 立即禁止三轨新 note_on，保留当前 DSP 与尾音，按时淡出 |
| `/somnosync/control/deep_sleep` | `reason:string` | 禁止新编排音符，维持最后收到的和弦 Pad + 粉红噪声；没有和弦则只有噪声 |
| `/somnosync/control/fade_to_silence` | `fade_duration_s:float, reason:string` | 释放所有 voice 并平滑降低包括混响、Pad、noise 在内的总输出 |
| `/somnosync/fallback/play_preset` | `preset:string`，仅 `W` / `N1` | **仅显示 Python 兜底标识**；真正音符仍通过 `/midi/note` 到达 |
| `/somnosync/control/heartbeat` | `sequence:int` | 每秒 1 条，表示 Python→Max 传输进程仍活跃 |
| `/somnosync/transport/stop` | `reason:string` | 回放结束 / Ctrl+C 时释放所有 voice，以 1.5 秒淡出到零，清空旧 Pad 和弦快照 |

### Note 字段

| 字段 | 范围/意义 |
|---|---|
| `pitch` | 0–127 |
| `velocity` | 0–127；0 是 note_off，不是新的静音 note_on |
| `channel` | **0 起算**，0–15 |
| `track_id` | 0 melody、1 chord、2 bass |
| `tick` | 非负 32 位整数；与 note_off 身份无关 |

voice 身份按 `(track_id, channel, pitch)` 分开管理；同身份重叠使用独立 voice 和 FIFO note_off。Max 在禁新音、SAFE、静音、深睡等状态下仍处理合法 note_off。释放包络结束前不复用该 voice，避免尾音被新音占掉。

### Phrase commit 与 DSP 的分工

静音的 STOP/SAFE 窗口也有全局 `phrase_index`。它们可携带 `cutoff_hz = 0`、`velocity_scale = 1` 作为空参数占位；**这个 0 不会进入滤波器**。正常动态窗口先发送 `control/profile`，再发送 `phrase/commit`。实际低通目标只由 `control/profile` 驱动。

Lite 接收器把 profile 的合法截止频率限制在 20–10000 Hz，并用 `line~` 在 1500 ms 内过渡；本机验收采样率使用 44.1 kHz 或 48 kHz。这是接收端 DSP 保护，不新增 EEG 映射。W/N1 的当前占位目标仍是 Python 配置的 5000/3000 Hz；没有擅自改成未经试听的 1500/800 Hz。

### SAFE、正常边界与优先级

正常 W/N1/N2/N3/REM 的音乐切换仍在乐句边界提交。**SAFE / veto / 断流是明确的异常例外，优先于乐句边界。** Python 立即取消尚未发出的三轨起音和下一 buffer，保留已经发声音符的原定 note_off；Max 同时拦截三轨新 note_on，让两端一致。

SAFE 默认先保持 30 秒，再用 15 秒淡出；这些秒数由消息参数给出，不在 Max 另做分期推断。重复 `safe_hold` 不能把截止时间向后推；SAFE 期间收到维持深睡床声的 `deep_sleep` 也不能取消淡出。明确、可信的新 `profile` 或新的深睡 `stop_melody` 策略才可结束旧 SAFE。UNKNOWN 不会自行恢复 W。

### 心跳与释音

首次收到 transport heartbeat 后才启用 3 秒看门狗。超过 3 秒无 heartbeat，则停止接收新起音、释放所有 voice，并用 1.5 秒淡出。恢复 heartbeat 本身不会重新播放；还需要 Python 的明确控制策略。

这里的 heartbeat **不是 EEG 采集心跳，不证明分类器或电极有效**。EEG stale / 低置信度 / veto 仍由 Python 控制器处理；Max 看门狗补的是“Python 或本地传输中断后，声音还能安全收束”这一层。

UDP 没有可靠投递与逐 note ID。本版不宣称能恢复所有丢包或乱序。另有 60 秒单 voice 保持上限，防止在 heartbeat 持续正常、单个 note_off 丢失时无限卡音；触发时显示 `NOTE_OFF_MISSING_RELEASED`。这是异常释音保护，不应用于设计超过 60 秒的正常 MIDI 持续音。

## 4. Pad 音高从哪里来

Max 只缓存 Python 已发送的 **track_id=1、同一绝对 tick 的和弦 note_on 音高集合**。不同音分包到达时，先收集，等组内输入安静至少 20 ms 后再更新快照；50 ms 的低优先级维护任务负责执行。普通 note_off 只释放前景 voice，不删除和弦快照。

进入深睡时，Pad 使用最近已经接收到并成组的和弦；不转调、不新增根音、不续写和声进行。若当时仍在接收同一 tick 的组，等待该组稳定再启动 Pad，避免只保留最后一个音。没有历史和弦时，Pad 保持无声。16 声部上限不足时不截取部分和弦，而是跳过 Pad 并显示状态，保留噪声。

“成组”仅指**已收到**的同 tick 消息。本版没有预期音符数/组结束确认，不能发现 UDP 中缺失的某个和弦分包；跨机或严格可靠场景需要扩展原子和弦快照协议。此限制不改变 Python 对和弦音高的唯一决定权。

## 5. Max 声音实现及固定值

| 部分 | 本版实现 | 地位 |
|---|---|---|
| 前景音源 | 32 个手动分配的 poly~ voice；基频正弦 + 0.18 倍二次谐波 | 链路测试音色 |
| MIDI velocity | `velocity / 127 × 0.025` 的测试音源归一化 | 不再乘 `velocity_scale` |
| 包络 | 起音 20 ms，普通 note_off 释放 250 ms | 固定的音源参数 |
| LPF | `line~ → svf~` 最左低通输出 | Python 给目标，Max 执行 |
| 混响 | 嵌入子 Patch：四个固定 comb~ + 两个 allpass~；dry/wet 0.88/0.12 | 不新增自适应控制变量 |
| Pad | 至多 16 个正弦 voice；来自最后和弦快照；起音 2000 ms、每 voice 幅度 0.010 | 只延续已知和声 |
| 粉红噪声 | `pink~`，深睡床声幅度 0.007，2000 ms 进入 | 低量测试初值，待本机标定 |
| 输出 | 手动 trim 默认 −18 dB；总 gate 包含所有湿声尾音 | 打开文件不会自动发声 |
| 封顶 | `clip~ -0.707 0.707` | 约 −3 dBFS 的数字采样值硬封顶；**不是 true-peak 动态 limiter，也不是耳旁声压校准** |

这些 DSP 数值是明确的测试实现初值，不能作为睡眠效果或声压安全的验证结果。`clip~` 若被频繁触发会产生削波失真；应先减小输出 trim、声卡/扬声器增益，再做声学标定。

## 6. 验证与官方依据

本地操作及未完成项见 [`max/README_CN.md`](max/README_CN.md)。当前可复现的检查：

```bash
python max/validate_patch.py
node max/test_receiver_node.js
```

它们分别检查 JSON/连接/依赖/输出必经保护路径，以及用 Node 模拟 Max JS API 后的状态、voice 与异常时间逻辑。**不执行 MSP 音频图。**

官方资料：

- [Max 8 原生 JSON 文档格式](https://docs.cycling74.com/legacy/max8/vignettes/compat_doc)；[同目录与搜索路径](https://docs.cycling74.com/legacy/max8/vignettes/search_path)。
- [`udpreceive`](https://docs.cycling74.com/legacy/max8/refpages/udpreceive)：OSC 兼容消息解析。
- [`js`](https://docs.cycling74.com/reference/js/)：使用兼容 Max 8 的 ES5，而非仅新版可用的 v8 对象。
- [`Task`](https://docs.cycling74.com/legacy/max8/vignettes/jstaskobject)：低优先级任务，不用于承诺采样精确调度。
- [`poly~`](https://docs.cycling74.com/reference/poly~/)、[`route`](https://docs.cycling74.com/reference/route/)：目标 voice 与消息分发。
- [`line~`](https://docs.cycling74.com/reference/line~/)、[`svf~`](https://docs.cycling74.com/reference/svf~/)：信号渐变与低通执行。
- [`comb~`](https://docs.cycling74.com/reference/comb~/)、[`allpass~`](https://docs.cycling74.com/reference/allpass~/)：固定混响子图的原生基础对象。
- [`pink~`](https://docs.cycling74.com/reference/pink~/)、[`clip~`](https://docs.cycling74.com/reference/clip~/)：噪声与数字采样值封顶。
