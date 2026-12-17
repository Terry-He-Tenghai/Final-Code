> **Phase 4 历史运行说明。** 当前修复范围与验收见 [Phase 5.1 统一入口](../START_HERE_CN.md)。历史测试结果不表示本轮重新进行了 Max 真机验收。

# SomnoSync M7 Lite — Phase 4：可运行回放与 Max 接收原型

本版从已提供的 Phase 3 工程继续开发，沿用方案 A 的 v6 核心锚点、W 母版和两条批准的兜底 MIDI。当前主入口为 `run_m7.py`。Phase 1–3 文档保留用于追溯，当前行为以本文件、`MAX_M7_OSC_PROTOCOL.md` 和验收报告为准。

## 1. 本次完成的范围

- 将两份 30 秒 CSV 接入因果回放：每个 epoch 结束后才提供一条新标签，绝不提前使用后续标签。
- 将控制器、现场生成、双缓冲、音符队列、同位置预制兜底和 OSC 串成可运行程序。
- 长记录按原母版的 120 秒周期循环，采用全局窗口索引和唯一演奏事件 ID，保留每轮最后 3 秒尾窗。
- 提供 Max 原生接收 Patch、测试音源、低通滤波、固定轻混响、Pad、粉红噪声和安全淡出。
- 保留完整日志、MIDI 重放结果、CSV 审计、自动测试和实际本机 UDP 收包时序报告。

**Max Patch 已编写并做静态结构及 JavaScript 模拟验证；当前环境没有 Max 音频运行时，因此没有宣称已在 Max 打开、试听、测到声卡输出或完成声压标定。**

## 2. 先跑起来

建议 Python 3.10 或更新版本。以下命令都在 `M6_music_project` 目录执行。

```bash
python -m pip install -r requirements-m7.txt
python run_m7.py --demo normal
python run_m7.py --demo faults
```

前两组是明确标注的模拟分类输入，用于验证连续 Arousal、短暂分期抖动、N2/REM 禁旋律和异常安全路径，不是生理实验结果。运行后分别查看 `outputs/m7_phase4/synthetic_normal/` 和 `synthetic_faults/`。

完整 CSV 标签回放：

```bash
python run_m7.py --csv data/replay/07_SC4031E0_30s.csv
python run_m7.py --csv data/replay/09_SC4041E0_30s.csv
```

默认加速执行，不向音频端发送网络数据。每个输出目录包含：

| 文件 | 用途 |
|---|---|
| `summary.json` | 实际观察数、窗口数、音符配对、错误、生成耗时和结束状态 |
| `phrases.jsonl` | 每次边界提交、参数、快照时刻、模式、来源及生成/预制/静音选择 |
| `controls.jsonl` | 每条输入观察与安全路由；参考标签的置信度/Arousal 始终为 null |
| `note_events.jsonl` | 逐条 note_on/note_off、原定 tick、实际调度 tick 和事件 ID |
| `replay.mid` | Python 实际派发的 MIDI 结果；不包含 Max 的滤波、Pad、噪声或混响声音 |
| `input_audit.json` | CSV 来源、SHA-256、时长、时间连续性与已有质量标记检查 |

纯 MIDI 预览只能验证音符结构。切换 `cutoff_hz` 是否可听，必须进入 Max 音频链路。

## 3. 与 Max 连接

1. 保持 `max/` 中主 Patch、两个 voice 子 Patch 和 JavaScript 文件在同一目录。
2. 用 Max 打开 `max/SomnoSync_M7_Receiver.maxpat`，按照 `max/README_CN.md` 设置声卡、启用 DSP、手动打开输出。启动默认静音。
3. 先用 Patch 的本机 C4 测试确认音频路径，再启动 Python：

```bash
python run_m7.py --demo normal --realtime --osc --duration 180
```

默认发送到 `127.0.0.1:9000`。如需指定目标，可增加 `--host 127.0.0.1 --port 9000`。模拟输入先经过 30 秒稳定确认，第一段正常音乐通常从第 36 秒的调度边界开始，这段等待不表示故障。

真实 CSV 仍按原 30 秒速率播放：

```bash
python run_m7.py --csv data/replay/07_SC4031E0_30s.csv --realtime --osc --duration 180
```

CSV 的首个 epoch 在第 30 秒结束时提供，至少还需要下一条同阶段有效结果才完成 30 秒稳定确认；具体起声时间取决于原标签。

`--osc` 强制与 `--realtime` 同用，防止把加速整夜重放灌入 Max。按 Ctrl+C 会发送释放与 transport stop；Max 收不到 Python 心跳超过 3 秒，也会单独淡出。网络收包成功不等于音频执行成功。

本版音乐位置从会话第 0 秒起持续推进，等待稳定确认时保持静音；确认后按当时母版位置加入，**不会从曲首重启**。正常模拟第一次进入母版第 36 秒，两份 CSV 第一次进入母版第 63 秒。要完整观察 N2、REM、断流和超时淡出，请运行 360 秒的完整 demo；180 秒命令仅用于首轮接通检查。

## 4. Python 与 Max 的分工

| Python：音乐和调度 | Max：声音执行 |
|---|---|
| 读取 W、骨架、角色，保护锚点，确定保留哪些音 | 将收到的音高、力度和释音转换为声音 |
| 在 W/N1 端点间插值，算密度、力度、时值、和弦密度 | 执行低通、包络、固定混响、混音和淡出 |
| 4 小节预取、边界提交、绝对 tick、循环和尾音队列 | 立即执行收到的音符；tick 只用于审计和和弦分组 |
| 决定是否允许新音符、如何使用预制兜底 | 接收安全指令；独立监视 Python→Max 通信心跳 |
| 在原曲相同位置切片预制 W/N1，派发其音符 | 仅显示预制版本，不另开一个 MIDI 播放器 |

Max 不再乘一次 `velocity_scale`；Python 输出的 MIDI velocity 已处理完毕。Max Pad 使用 Python 已发送的最近一组和弦音高；没有可用和弦时只保留粉红噪声，不推导新的和声。

提供的 Max 音源是无需外部插件的振荡器测试音色，便于先通链路。它不是原先人工认可的钢琴声音。最终音色、包络、滤波端点、响度和听感需在本机试听后标定。

## 5. 五个控制参数和方案 A

| 参数 | W | N1 | 本版含义 |
|---|---:|---:|---|
| `melody_density` | 1.0 | 0.5231 | 全曲参考端点；每窗按自身保护音与可删音计算可行配额 |
| `velocity_scale` | 1.0 | 0.82 | Python 一次性缩放 MIDI 力度；数值仍是工程候选 |
| `duration_scale` | 1.0 | 1.10 | 仅旋律延长；不得越过下一保留音/下一窗口源音/源末端 |
| `chord_density` | 1.0 | 0.9573 | 沿用这份母版已认可的三处和弦合并，离散台阶变化 |
| `cutoff_hz` | 5000 | 3000 | Python 发目标、Max 执行；保留为链路验证候选，未完成听感标定 |

密度参数连续变化不意味着音符数量连续；音符数量必然取整。不同窗口的锚点比例不同，实际密度不强行等于同一个全局比值。持续时值也受到防撞上限约束，不保证每音都乘满 1.10。

方案 A 保护 28 个唯一乐谱事件 ID，在 A/B/C 三次主题中分别保留；再保留 C 段 4 个指定八度强化和 CODA 全部 14 音，因此全曲受保护旋律为 `28×3+4+14=102`。N1 端点的起点/音高选择与 v6 对齐为旋律 102、和弦 269、低音 27；力度和持续时值并不声称逐项复制 v6。

正常生成只由 W 母版、骨架和角色计算。启动时读取/校验母版并保存在内存，后续每窗重新选择音符，不预制整晚或缓存 N1 乐句。W 与 v6 MIDI 作为预制兜底保留；v10 仍仅作离线回归参考。

## 6. 实际时间轴与边界规则

这份工程的 W MIDI 是 **3/4、80 BPM、PPQ 220、120 秒**，所以四小节为 9 秒，每轮 13 个完整窗口加 3 秒尾窗。参考乐谱 JSON 另记有 66 BPM 的约 44.55 秒主题谱面；它与当前 120 秒编配 MIDI 不是同一播放长度。运行时以实际 MIDI 时钟为准。

“四小节”在此表示固定调度窗口。含弱起、重复段和尾声的编配，不承诺每个窗口都恰好等同独立完整自然乐句；主题身份靠保护音与跨窗释音共同维护。

- 下一窗口在边界前一拍（0.75 秒）读取当前控制快照并现场生成；正常参数在边界提交。
- 预取之后才确认新的有效阶段时，旧缓存不带到新阶段，必要时按原曲同位置使用相应 W/N1 预制切片。
- N2/N3/REM 从边界起不再发新 MIDI 音符，正在响的音继续收到原定 note_off；Pad/噪声交给 Max。
- UNKNOWN、低置信度、无效信号、veto、断流属于异常优先路径：立即取消尚未派发的攻击音和待提交缓存，保留已响音的释音；保持当前音色/安静背景，30 秒仍未恢复则按 15 秒淡出。它们不触发 W 预制曲。
- 合法 W/N1 下的生成失败可使用对应预制 MIDI；在原曲相同时间位置切片，不能从歌曲开头重播。
- 实时轮询若错过截止容差，跳过该窗口的新攻击音；不追发一串过期音符。正常跨轮从第 120 秒继续，不把尾窗错误补足成 9 秒。

30 秒分期稳定确认、20 秒 Arousal 均值、一次最多 9 秒的音乐边界等待是不同环节。不能把本版描述为“所有 EEG 变化 9 秒内可听”，也不能声称“零延迟”。

## 7. 输入能力和三个不同的时钟

CSV 的两套导联字段是 Fpz-Cz / Pz-Oz 频段特征和已有标签。它们没有原始波形、分类置信度、连续 Arousal，也不能证明 Fp1/Fp2 采集链路正确。

| 时钟/信号 | 入口 | 超时与用途 |
|---|---|---|
| 实际原始流存活 | `controller.heartbeat(now_s)` | 3 秒；只有真正原始流到达才更新 |
| 新分类结果 | `controller.update(frame)` | 独立原始心跳存在时按 35 秒结果超时，不能重复旧结果充新帧 |
| 参考标签 | 显式 `reference_replay=True` | 每 30 秒一次、35 秒超时；confidence/arousal 必须为 null |
| 音频通信存活 | Python 每秒发 `/somnosync/control/heartbeat` | Max 3 秒看门狗；它不能证明 EEG 在线 |

没有原始心跳的旧密集帧接口保留 3 秒兼容规则。将来接入每 30 秒一个结果的真实分类器时，必须另外连接实际采集 heartbeat，不能用重复的分类结果假装采集心跳。

真实分类器最小数据契约：

```python
controller.heartbeat(raw_frame_arrival_monotonic_s)
decision = controller.update({
    "timestamp": prediction_available_monotonic_s,
    "input_source": "classifier_prediction",
    "stage": "N1",
    "confidence": 0.82,
    "arousal": 0.48,
    "signal_valid": True,
    "veto": False,
}, now_s=current_monotonic_s)
```

以上数值只是接口示例，不是本次 CSV 的实测结果。主机、采集和分类结果应共用同一会话单调时钟基准；记录 epoch 覆盖区间和结果产生时间，结果不能先于数据可用时刻生效。

连续 Arousal 的更新节奏仍需真实接口验证。如果每 30 秒才有一个有效 A，20 秒均值窗不可能创造中间的新测量；窗口暂空时保持上一个有效估计并标为 `held_arousal`，保留其真实来源时间，到输入超时/SAFE 即清除。新的有效结果明确不提供 A 时，回到阶段端点。参考 CSV 始终使用阶段端点，不进入这个保持分支。

## 8. 复验与待接续步骤

```bash
python -m unittest discover -s tests -p "test_m7_*.py" -v
python max/validate_patch.py
node max/test_receiver_node.js
python tools/probe_m7_udp.py
```

最后一条会真实等待 45 秒并在本机临时 UDP 端口收包，不需要 Max，不测声学延迟。Node 仅用于 JavaScript 模拟测试，Max 使用自身 legacy `js`，运行 Patch 不依赖 Node。

如需同时复验旧 M6：

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

具体通过数量、两份完整 CSV 时窗回放结果、实测耗时见 `reports/m7_phase4/PHASE4_COMPLETION_CN.md`。输入相对原始记录的起点并非 0，本次不证明原始整夜记录完整覆盖。接下来的顺序已经登记在 `reports/m7_phase4/acceptance_checklist.json`：

1. 在本机 Max 打开 Patch，验证对象加载、收包、音符释放、N2/REM 和断流淡出。
2. 接入最终认可音源，实听连续片段、兜底切换、Pad 衔接，再校准 DSP 范围。
3. 接入 Phase O / OpenBCI 的真实采集心跳与分类输出，核对导联、采样率、时间戳、信号质量、confidence、Arousal 的定义和校准。
4. 测量 EEG 数据可用→控制决策→Python 派发→声卡音频起音的分段延迟及端到端延迟，完成真实设备断流/恢复测试。
5. 在最终播放设备上做输出音量和声学标定，保存本机验收记录后再冻结部署版。

当前包没有把这些待执行步骤标记为完成。它也不评估促眠疗效。

## Phase 5 增补：Phase O shadow adapter

当前 Phase 5 已新增 `backEnd/sleep_protocol/m7_phaseO.py`，并在 `ProtocolConfig` 中增加默认关闭的 `m7_shadow_routing_enabled`。启用后，Phase O 新完成的分类记录会进入 M7 Controller；使用 upstream `stable_stage` 与该阶段对应概率，保留质量门控和 raw EEG packet freshness。新增 `/api/sleep-protocol/m7/phrase-boundary`，按 9 秒窗口返回 shadow 控制计划。

**此接入仍为 shadow-only**：Phase O 输出标记为 provisional，M7 adapter 固定 `audio_authorized=false`，不调用 generator、不提交 MIDI Event Queue、不发送 Max OSC。当前 Phase O 也没有标定好的连续 Arousal，因此只使用 W/N1 阶段端点。完整限制和启用方式见工程根目录 `README_M7_PHASE5_CN.md`。
