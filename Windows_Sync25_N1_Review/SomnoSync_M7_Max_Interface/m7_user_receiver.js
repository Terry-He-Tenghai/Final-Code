/* SomnoSync M7 Lite, Max 8/9 legacy js (ECMAScript 5).
 * Python owns musical decisions and timing. This file owns only reception,
 * voices, DSP targets and the independent audio fail-safe.
 * 0=poly voice, 1=cutoff ramp, 2=output gate ramp, 3=pad voice,
 * 4=noise ramp, 5=UI/audit, 6=noise cutoff, 7=pad gain.
 * No network message can arm output.
 */
autowatch = 0;
inlets = 1;
outlets = 8;

var VOICE_COUNT = 32;
var PAD_COUNT = 16;
var RELEASE_MS = 250;
var CUTOFF_RAMP_MS = 1500;
var WATCHDOG_MS = 3000;
var NOTE_HOLD_LIMIT_MS = 60000;
var CHORD_SETTLE_MS = 20;
var HOUSEKEEPING_MS = 50;
var PAD_VOICE_LEVEL = 0.050;
var NOISE_LEVEL = 0.021;
var voices = [];
var byKey = {};
var armed = false;
var mode = "IDLE";
var stage = "UNKNOWN";
var remoteAuthorized = false;
var melodyAllowed = false;
var heartbeatSeen = false;
var lastHeartbeatMs = -1;
var lastHeartbeatSequence = -1;
var connectionFault = false;
var safeDeadlineMs = null;
var safeHolding = false;
var safeFadeMs = 15000;
var fading = false;
var notesReceived = 0;
var notesPlayed = 0;
var notesBlocked = 0;
var chordTick = -1;
var chordPending = [];
var chordSettleAtMs = null;
var chordSnapshot = [];
var chordSnapshotTick = -1;
var bedStarted = false;
var deepRequested = false;
var bedGain = 0;
var lastPadTick = -1;
var initialPad = false;
var localTestReleaseMs = null;
var localTestStopMs = null;
var monitorTask = null;
var lastGateTarget = 0;

function nowMs() { return new Date().getTime(); }
function finiteNumber(x) { return typeof x === "number" && isFinite(x); }
function integerIn(x, lo, hi) { return finiteNumber(x) && Math.floor(x) === x && x >= lo && x <= hi; }
function numberIn(x, lo, hi) { return finiteNumber(x) && x >= lo && x <= hi; }
function textArg(x) { return typeof x === "string" && x.length > 0 && x.length <= 256; }
function ui(kind, value) { outlet(5, kind, value); }
function report(value) { ui("status", value); }
function freq(pitch) { return 440 * Math.pow(2, (pitch - 69) / 12); }
function keyFor(p, c, t) { return t + ":" + c + ":" + p; }
function targeted(port, slot, data) {
    outlet(port, "target", slot);
    outlet(port, data);
}
function isConnected() {
    return heartbeatSeen && nowMs() - lastHeartbeatMs <= WATCHDOG_MS && !connectionFault;
}
function gate(target, milliseconds) {
    if (target === lastGateTarget) { return; }
    lastGateTarget = target;
    outlet(2, [target, milliseconds]);
    ui("gate", target);
}
function syncGate() {
    var audible = armed && remoteAuthorized && isConnected() && !fading;
    gate(audible ? 1 : 0, audible ? 1000 : 250);
}
function clearSafetyTimer() {
    safeDeadlineMs = null;
    safeHolding = false;
    fading = false;
}
function releaseVoice(index, milliseconds) {
    var v = voices[index];
    if (!v || v.releaseAtMs !== null) { return; }
    targeted(0, index + 1, ["release", milliseconds]);
    v.releaseAtMs = nowMs() + milliseconds;
}
function stopPad(milliseconds) {
    targeted(3, 0, ["release", milliseconds]);
    outlet(7, [0, milliseconds]);
    bedStarted = false;
    lastPadTick = -1;
    initialPad = false;
}
function stopBed(milliseconds) {
    stopPad(milliseconds);
    outlet(4, [0, milliseconds]);
    bedGain = 0;
}
function releaseAll(milliseconds) {
    var n;
    targeted(0, 0, ["release", milliseconds]);
    for (n = 0; n < VOICE_COUNT; n++) {
        if (voices[n]) { voices[n].releaseAtMs = nowMs() + milliseconds; }
    }
    byKey = {};
    localTestReleaseMs = null;
    localTestStopMs = null;
    stopBed(milliseconds);
}
function beginSilence(milliseconds, reason) {
    safeDeadlineMs = null;
    fading = true;
    remoteAuthorized = false;
    melodyAllowed = false;
    deepRequested = false;
    mode = "FADE";
    // Every voice receives release even if its note-off was lost.
    releaseAll(milliseconds);
    gate(0, milliseconds);
    report("FADE_" + reason);
}
function allocate(pitch, velocity, channel, track, localOnly) {
    var n, slot = -1, key = keyFor(pitch, channel, track);
    housekeepingVoices();
    for (n = 0; n < VOICE_COUNT; n++) {
        if (!voices[n]) { slot = n; break; }
    }
    if (slot < 0) {
        beginSilence(1000, "VOICE_CAPACITY");
        return false;
    }
    voices[slot] = {key: key, pitch: pitch, track: track,
        bornMs: nowMs(), releaseAtMs: null, localOnly: !!localOnly};
    if (!byKey[key]) { byKey[key] = []; }
    byKey[key].push(slot);
    // Velocity is already scaled in Python. Only normal MIDI 0..127 conversion.
    targeted(0, slot + 1, ["play", freq(pitch), (velocity / 127) * 0.025, 20]);
    return true;
}
function off(pitch, channel, track) {
    var key = keyFor(pitch, channel, track), queue = byKey[key], slot;
    if (!queue || !queue.length) { return; }
    // Same-key overlaps are matched FIFO. Late/duplicate UDP packets are not
    // identifiable without a note ID; watchdog/hold cap protect final silence.
    slot = queue.shift();
    releaseVoice(slot, RELEASE_MS);
    if (!queue.length) { delete byKey[key]; }
}
function collectChord(pitch, tick) {
    var n;
    if (tick < chordTick) { return; }
    if (tick !== chordTick) {
        settleChord(true);
        chordTick = tick;
        chordPending = [];
    }
    for (n = 0; n < chordPending.length; n++) {
        if (chordPending[n] === pitch) { return; }
    }
    chordPending.push(pitch);
    // Never replace the chord with the last note. Allow same-tick UDP notes
    // to arrive as one group; note-offs never delete the stored harmony.
    chordSettleAtMs = nowMs() + CHORD_SETTLE_MS;
}
function settleChord(force) {
    if (chordSettleAtMs === null || (!force && nowMs() < chordSettleAtMs)) { return; }
    chordSnapshot = chordPending.slice(0).sort(function (a, b) { return a - b; });
    chordSnapshotTick = chordTick;
    chordSettleAtMs = null;
    ui("pad_notes", chordSnapshot.join(" ") || "none");
    startBed();
}
function startBed() {
    var n;
    if (bedGain <= 0 || !remoteAuthorized || !isConnected() || fading || safeHolding ||
        (stage !== "W" && stage !== "N1" && stage !== "N2" && stage !== "N3")) { return; }
    if (chordSettleAtMs !== null) { return; }
    if (stage === "N3" && (lastPadTick !== -1 || initialPad)) { stopPad(1000); }
    if (stage !== "N3" && chordSnapshot.length && chordSnapshotTick !== lastPadTick) {
        if (chordSnapshot.length > PAD_COUNT) {
            report("PAD_CAPACITY_NO_PAD");
        } else {
            targeted(3, 0, ["release", 1000]);
            for (n = 0; n < chordSnapshot.length; n++) {
                targeted(3, n + 1, ["play", freq(chordSnapshot[n]), PAD_VOICE_LEVEL, 2000]);
            }
            lastPadTick = chordSnapshotTick;
            initialPad = false;
        }
    } else if (stage !== "N3" && !chordSnapshot.length && !initialPad) {
        targeted(3, 1, ["play", freq(45), PAD_VOICE_LEVEL, 2000]);
        initialPad = true;
    }
    outlet(7, [stage === "N3" ? 0 : bedGain, 1000]);
    outlet(4, [NOISE_LEVEL * bedGain, 1000]);
    bedStarted = true;
}
function housekeepingVoices() {
    var n, v, active = 0, time = nowMs();
    for (n = 0; n < VOICE_COUNT; n++) {
        v = voices[n];
        if (!v) { continue; }
        if (v.releaseAtMs !== null && time >= v.releaseAtMs) {
            voices[n] = null;
        } else {
            if (v.releaseAtMs === null && time - v.bornMs >= NOTE_HOLD_LIMIT_MS) {
                releaseVoice(n, RELEASE_MS);
                var q = byKey[v.key] || [], keep = [], k;
                for (k = 0; k < q.length; k++) { if (q[k] !== n) { keep.push(q[k]); } }
                if (keep.length) { byKey[v.key] = keep; } else { delete byKey[v.key]; }
                report("NOTE_OFF_MISSING_RELEASED");
            }
            active++;
        }
    }
    ui("voices", active);
}
function housekeeping() {
    var time = nowMs();
    housekeepingVoices();
    settleChord(false);
    if (heartbeatSeen && !connectionFault && time - lastHeartbeatMs > WATCHDOG_MS) {
        connectionFault = true;
        ui("connection", "TIMEOUT_REQUIRES_PROFILE");
        beginSilence(1500, "HEARTBEAT_TIMEOUT");
    }
    if (safeDeadlineMs !== null && time >= safeDeadlineMs) {
        beginSilence(safeFadeMs, "SAFE_TIMEOUT");
    }
    if (localTestReleaseMs !== null && time >= localTestReleaseMs) {
        off(60, 15, 0);
        localTestReleaseMs = null;
    }
    if (localTestStopMs !== null && time >= localTestStopMs) {
        localTestStopMs = null;
        syncGate();
        report("LOCAL_TEST_COMPLETE");
    }
}
function loadbang() {
    if (monitorTask) { monitorTask.cancel(); }
    for (var n = 0; n < VOICE_COUNT; n++) { voices[n] = null; }
    targeted(0, 0, ["release", 0]);
    stopBed(0);
    outlet(1, [5000, 0]);
    outlet(6, [2500, 0]);
    outlet(2, [0, 0]);
    lastGateTarget = 0;
    ui("arm", 0);
    ui("stage", stage);
    ui("connection", "NO_HEARTBEAT_LOCAL_TEST_ONLY");
    ui("cutoff", 5000);
    ui("velocity_scale", 1);
    ui("notes", 0);
    ui("played", 0);
    ui("blocked", 0);
    ui("gate", 0);
    ui("voices", 0);
    ui("pad_notes", "none");
    report("MUTED_WAITING_FOR_USER");
    monitorTask = new Task(housekeeping, this);
    monitorTask.interval = HOUSEKEEPING_MS;
    monitorTask.repeat();
}
function notifydeleted() {
    if (monitorTask) { monitorTask.cancel(); monitorTask.freepeer(); }
}
// These two functions are wired only to local UI controls. OSC uses '/' names.
function arm(value) {
    armed = Number(value) === 1;
    ui("arm", armed ? 1 : 0);
    if (!armed) {
        releaseAll(250);
        gate(0, 250);
        report("MUTED_BY_USER");
    } else {
        syncGate();
        startBed();
        report(isConnected() ? "ARMED" : "ARMED_NO_CONNECTION_LOCAL_TEST_ONLY");
    }
}
function localtest() {
    if (!armed) { report("ARM_OUTPUT_BEFORE_LOCAL_TEST"); return; }
    if (isConnected()) { report("LOCAL_TEST_DISABLED_DURING_STREAM"); return; }
    releaseAll(100);
    // Manual diagnostic C4 only; never invoked by any OSC message.
    if (allocate(60, 40, 15, 0, true)) {
        gate(1, 100);
        localTestReleaseMs = nowMs() + 600;
        localTestStopMs = nowMs() + 1000;
        report("LOCAL_C4_TEST_NOT_A_GENERATED_MELODY");
    }
}
function stop() {
    armed = false;
    ui("arm", 0);
    beginSilence(500, "LOCAL_STOP");
}
function applyCutoff(cutoff, velocityScale) {
    // Hardware-domain protection only, not a new EEG-to-music mapping.
    var safeCutoff = Math.max(20, Math.min(10000, cutoff));
    outlet(1, [safeCutoff, CUTOFF_RAMP_MS]);
    ui("cutoff", safeCutoff);
    ui("velocity_scale", velocityScale);
}
function handle(address, a) {
    var pitch, velocity, channel, track, tick, deadline;
    if (address === "/somnosync/midi/note") {
        if (a.length !== 5 || !integerIn(a[0], 0, 127) || !integerIn(a[1], 0, 127) ||
            !integerIn(a[2], 0, 15) || !integerIn(a[3], 0, 2) || !integerIn(a[4], 0, 2147483647)) {
            report("REJECT_INVALID_NOTE"); return;
        }
        pitch = a[0]; velocity = a[1]; channel = a[2]; track = a[3]; tick = a[4];
        notesReceived++;
        ui("notes", notesReceived);
        if (velocity === 0) { off(pitch, channel, track); return; }
        if (!isConnected() || !remoteAuthorized || fading || safeHolding || mode === "DEEP" ||
            (track === 0 && !melodyAllowed)) {
            notesBlocked++;
            ui("blocked", notesBlocked);
            return;
        }
        if (allocate(pitch, velocity, channel, track, false)) {
            notesPlayed++;
            ui("played", notesPlayed);
            if (track === 1) { collectChord(pitch, tick); }
        }
    } else if (address === "/somnosync/control/heartbeat") {
        if (a.length !== 1 || !integerIn(a[0], 0, 2147483647)) { report("REJECT_INVALID_HEARTBEAT"); return; }
        heartbeatSeen = true;
        lastHeartbeatMs = nowMs();
        lastHeartbeatSequence = a[0];
        ui("connection", connectionFault ? "HEARTBEAT_RECOVERED_WAIT_PROFILE" : "CONNECTED");
        syncGate();
    } else if (address === "/somnosync/control/profile") {
        if (a.length !== 3 || (a[0] !== "W" && a[0] !== "N1") ||
            !numberIn(a[1], 20, 20000) || !numberIn(a[2], 0, 2)) { report("REJECT_INVALID_PROFILE"); return; }
        stage = a[0]; mode = "ADAPTIVE"; melodyAllowed = true; remoteAuthorized = true;
        connectionFault = false;
        clearSafetyTimer();
        applyCutoff(a[1], a[2]);
        ui("stage", stage);
        syncGate();
        startBed();
        report("PROFILE_" + stage);
    } else if (address === "/somnosync/phrase/commit") {
        if (a.length !== 3 || !integerIn(a[0], 0, 2147483647) ||
            !numberIn(a[1], 0, 20000) || !numberIn(a[2], 0, 2)) { report("REJECT_INVALID_COMMIT"); return; }
        ui("phrase", a[0]);
        // Audit only. Empty STOP/SAFE windows legitimately carry cutoff=0.
        // Only control/profile drives DSP; a commit never reopens a voice gate.
    } else if (address === "/somnosync/control/stop_melody") {
        if (a.length !== 1 || (a[0] !== "N2" && a[0] !== "N3" && a[0] !== "REM")) { report("REJECT_INVALID_STOP_STAGE"); return; }
        stage = a[0]; melodyAllowed = false;
        clearSafetyTimer();
        remoteAuthorized = true;
        if (heartbeatSeen && nowMs() - lastHeartbeatMs <= WATCHDOG_MS) { connectionFault = false; }
        ui("stage", stage);
        if (stage === "REM") { stopBed(1000); }
        else { startBed(); }
        // Do NOT release currently sounding notes here: Python still sends their due offs.
        report("NO_NEW_MELODY_" + stage);
    } else if (address === "/somnosync/control/deep_sleep") {
        if (a.length !== 1 || !textArg(a[0])) { report("REJECT_INVALID_DEEP_SLEEP"); return; }
        // A fallback deep_sleep during SAFE is a hold command, not recovery.
        if (fading) { return; }
        mode = "DEEP"; melodyAllowed = false; deepRequested = true;
        remoteAuthorized = true;
        // An explicit deep-sleep command may restore the quiet bed after a valid
        // heartbeat, but does not invent a W profile or a musical pitch.
        if (heartbeatSeen && nowMs() - lastHeartbeatMs <= WATCHDOG_MS) { connectionFault = false; }
        syncGate();
        startBed();
    } else if (address === "/somnosync/control/bed") {
        if (a.length !== 3 || (a[0] !== "W" && a[0] !== "N1" && a[0] !== "N2" && a[0] !== "N3" && a[0] !== "REM") ||
            !numberIn(a[1], 0, 1) || !numberIn(a[2], 20, 10000)) { report("REJECT_INVALID_BED"); return; }
        if (!remoteAuthorized || !isConnected() || fading || safeHolding) { return; }
        if (stage !== a[0]) { return; }
        bedGain = a[1];
        outlet(6, [a[2], 1500]);
        if (stage === "REM") { stopBed(1000); }
        else { startBed(); }
    } else if (address === "/somnosync/control/safe_hold") {
        if (a.length !== 3 || !textArg(a[0]) || !numberIn(a[1], 0, 3600) || !numberIn(a[2], 0, 3600)) {
            report("REJECT_INVALID_SAFE_HOLD"); return;
        }
        if (fading) { return; }
        safeHolding = true;
        melodyAllowed = false;
        deadline = nowMs() + a[1] * 1000;
        // Repeated SAFE messages cannot postpone an already scheduled fade.
        if (safeDeadlineMs === null || deadline < safeDeadlineMs) {
            safeDeadlineMs = deadline; safeFadeMs = a[2] * 1000;
        }
        report("SAFE_HOLD_" + a[0]);
    } else if (address === "/somnosync/control/fade_to_silence") {
        if (a.length !== 2 || !numberIn(a[0], 0, 3600) || !textArg(a[1])) { report("REJECT_INVALID_FADE"); return; }
        if (!fading) { beginSilence(a[0] * 1000, a[1]); }
    } else if (address === "/somnosync/fallback/play_preset") {
        if (a.length !== 1 || (a[0] !== "W" && a[0] !== "N1")) { report("REJECT_INVALID_PRESET"); return; }
        // STATUS ONLY. There is no MIDI file player in this patch.
        if ((stage === "N1" && a[0] === "W") || stage === "N2" || stage === "N3" || stage === "REM") {
            report("REJECT_UPWARD_OR_DEEP_PRESET"); return;
        }
        report("PYTHON_FALLBACK_" + a[0]);
    } else if (address === "/somnosync/transport/stop") {
        if (a.length !== 1 || !textArg(a[0])) { report("REJECT_INVALID_TRANSPORT_STOP"); return; }
        beginSilence(1500, "TRANSPORT_" + a[0]);
        chordTick = -1; chordPending = []; chordSnapshot = [];
        chordSettleAtMs = null; chordSnapshotTick = -1;
        ui("pad_notes", "none");
    } else {
        report("REJECT_UNKNOWN_OSC_ADDRESS");
    }
}
function anything() { handle(messagename, arrayfromargs(arguments)); }
