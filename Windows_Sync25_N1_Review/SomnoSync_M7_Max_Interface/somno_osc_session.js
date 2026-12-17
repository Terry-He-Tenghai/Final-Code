/* Receiver for the supplied SomnoSync_Receiver.maxpat (Max legacy js).
 * Python schedules music; this script only validates OSC and controls the
 * supplied Audio Engine's note, gate, bed, cutoff and status inputs.
 */
autowatch = 0;
inlets = 1;
outlets = 1;

var armed = false;
var authorized = false;
var connected = false;
var stage = "UNKNOWN";
var mode = "IDLE";
var lastHeartbeat = 0;
var safeDeadline = 0;
var safeFade = 15000;
var fading = false;
var bedGain = 0;
var noteCount = 0;
var recoverProfileRequired = false;
var task = null;

function now() { return new Date().getTime(); }
function validNumber(x, lo, hi) { return typeof x === "number" && isFinite(x) && x >= lo && x <= hi; }
function validInt(x, lo, hi) { return validNumber(x, lo, hi) && Math.floor(x) === x; }
function validText(x) { return typeof x === "string" && x.length > 0 && x.length <= 256; }
function send(kind, value) { outlet(0, kind, value); }
function status(value) { send("status", value); }
function online() { return connected && now() - lastHeartbeat <= 3000; }
function gate(value, ms) { outlet(0, "gate", value, ms); }
function mute(ms, reason) {
    fading = true;
    authorized = false;
    recoverProfileRequired = true;
    mode = "FADE";
    safeDeadline = 0;
    bedGain = 0;
    send("bed", 0);
    gate(0, ms);
    status("FADE_" + reason);
}
function syncGate() { gate(armed && authorized && online() && !fading ? 1 : 0, 1000); }
function tick() {
    if (typeof messnamed === "function") {
        messnamed("ss25state", "ssstate", +armed,+online(),+authorized,+fading,mode,stage,+(!!safeDeadline));
    }
    if (connected && !online()) {
        connected = false;
        send("connection", "TIMEOUT_REQUIRES_PROFILE");
        mute(1500, "HEARTBEAT_TIMEOUT");
    }
    if (safeDeadline && now() >= safeDeadline) { mute(safeFade, "SAFE_TIMEOUT"); }
}
function loadbang() {
    armed = false;
    authorized = false;
    connected = false;
    fading = false;
    stage = "UNKNOWN";
    bedGain = 0;
    noteCount = 0;
    recoverProfileRequired = false;
    gate(0, 0);
    send("bed", 0);
    send("stage", stage);
    send("connection", "NO_HEARTBEAT");
    send("arm", 0);
    send("notes", 0);
    status("MUTED_WAITING_FOR_USER");
    if (task) { task.cancel(); }
    task = new Task(tick, this);
    task.interval = 100;
    task.repeat();
}
function notifydeleted() { if (task) { task.cancel(); task.freepeer(); } }

function anything() {
    var a = arrayfromargs(arguments), address = messagename, pitch, velocity, track, deadline;
    if (address === "arm") {
        if (a.length !== 1 || !validInt(a[0], 0, 1)) { return; }
        armed = a[0] === 1;
        if (!armed) {
            authorized=false; recoverProfileRequired=true;
            bedGain = 0;
            send("bed", 0);
            gate(0, 250);
            status("MUTED_BY_USER");
        } else { syncGate(); status(online() ? "ARMED" : "ARMED_NO_CONNECTION"); }
    } else if (address === "note") {
        if (a.length !== 5 || !validInt(a[0], 0, 127) || !validInt(a[1], 0, 127) ||
            !validInt(a[2], 0, 15) || !validInt(a[3], 0, 2) || !validInt(a[4], 0, 2147483647)) {
            status("REJECT_INVALID_NOTE"); return;
        }
        pitch = a[0]; velocity = a[1]; track = a[3];
        noteCount++;
        send("notes", noteCount);
        // Forward note-off for voices already playing; never initiate a new
        // note without local ARM, a fresh heartbeat and a trusted profile.
        if (velocity === 0 || (armed && authorized && online() && !fading &&
            !safeDeadline && mode === "ADAPTIVE" && (track !== 0 || stage === "W" || stage === "N1"))) {
            outlet(0, "note", pitch, velocity, track);
        }
    } else if (address === "/somnosync/control/heartbeat") {
        if (a.length !== 1 || !validInt(a[0], 0, 2147483647)) { return; }
        connected = true;
        lastHeartbeat = now();
        send("connection", recoverProfileRequired ? "HEARTBEAT_RECOVERED_WAIT_PROFILE" : "CONNECTED");
        syncGate();
    } else if (address === "/somnosync/control/profile") {
        if (a.length !== 3 || (a[0] !== "W" && a[0] !== "N1") ||
            !validNumber(a[1], 20, 20000) || !validNumber(a[2], 0, 2)) { return; }
        if (!online() || !armed) return;
        stage = a[0]; mode = "ADAPTIVE"; authorized = true; fading = false;
        recoverProfileRequired = false;
        safeDeadline = 0;
        send("stage", stage);
        send("cutoff", a[1]);
        send("velocity_scale", a[2]);
        syncGate();
        status("PROFILE_" + stage);
    } else if (address === "/somnosync/control/bed") {
        if (a.length !== 3 || ["W", "N1", "N2", "N3", "REM"].indexOf(a[0]) < 0 ||
            !validNumber(a[1], 0, 1) || !validNumber(a[2], 20, 20000)) { return; }
        if (authorized && online() && !fading && !safeDeadline) {
            bedGain = a[1];
            send("bed", bedGain);
            send("cutoff", a[2]);
        }
    } else if (address === "/somnosync/control/confirm_bed") {
        // Explicit fresh, valid silent-stage boundary. A background packet alone
        // can never re-open the output. DEEP does not accept note-on messages.
        if (a.length !== 1 || ["N2","N3","REM"].indexOf(a[0])<0 || !armed || !online()) return;
        stage=a[0]; mode="DEEP"; authorized=true; fading=false;
        recoverProfileRequired=false; safeDeadline=0;
        syncGate(); status("BED_ONLY_"+stage);
    } else if (address === "/somnosync/control/stop_melody") {
        if (a.length !== 1 || ["N2", "N3", "REM"].indexOf(a[0]) < 0) { return; }
        if (fading || safeDeadline || recoverProfileRequired) { return; }
        stage = a[0]; mode = "DEEP"; authorized = true; fading = false;
        send("stage", stage);
        syncGate();
        status("NO_NEW_MELODY_" + stage);
    } else if (address === "/somnosync/control/deep_sleep") {
        if (a.length !== 1 || !validText(a[0]) || fading || safeDeadline) { return; }
        mode = "DEEP";
        status("DEEP_" + stage);
    } else if (address === "/somnosync/control/safe_hold") {
        if (a.length !== 3 || !validText(a[0]) || !validNumber(a[1], 0, 3600) ||
            !validNumber(a[2], 0, 3600) || fading) { return; }
        deadline = now() + a[1] * 1000;
        if (!safeDeadline || deadline < safeDeadline) {
            safeDeadline = deadline; safeFade = a[2] * 1000;
        }
        status("SAFE_HOLD_" + a[0]);
    } else if (address === "/somnosync/control/fade_to_silence") {
        if (a.length === 2 && validNumber(a[0], 0, 3600) && validText(a[1])) { mute(a[0] * 1000, a[1]); }
    } else if (address === "/somnosync/transport/stop") {
        if (a.length === 1 && validText(a[0])) { mute(1500, "TRANSPORT_" + a[0]); }
    } else if (address === "/somnosync/phrase/commit") {
        if (a.length === 3 && validInt(a[0], 0, 2147483647) &&
            validNumber(a[1], 0, 20000) && validNumber(a[2], 0, 2)) { send("phrase", a[0]); }
    } else if (address === "/somnosync/fallback/play_preset") {
        // Status only: the Python scheduler supplies the actual fallback notes.
        if (a.length === 1 && (a[0] === "W" || a[0] === "N1")) { status("PYTHON_FALLBACK_" + a[0]); }
    }
}
