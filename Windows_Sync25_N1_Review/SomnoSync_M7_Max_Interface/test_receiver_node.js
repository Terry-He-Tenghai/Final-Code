/* Logic-only tests. Node mocks Max's js outlet/Task APIs; it does NOT run MSP. */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");
const source = fs.readFileSync(path.join(__dirname, "m7_user_receiver.js"), "utf8");

function fixture() {
    let time = 0;
    const events = [];
    const tasks = [];
    function MockDate() { this.getTime = () => time; }
    function Task(callback, context) {
        this.callback = callback.bind(context);
        this.cancel = () => { this.cancelled = true; };
        this.freepeer = () => { this.freed = true; };
        this.repeat = () => { this.cancelled = false; };
        tasks.push(this);
    }
    const c = vm.createContext({
        Date: MockDate, Task,
        arrayfromargs: args => Array.prototype.slice.call(args),
        outlet: function (port) {
            let args = Array.prototype.slice.call(arguments, 1);
            if (args.length === 1 && Array.isArray(args[0])) args = args[0];
            events.push({port, args: JSON.parse(JSON.stringify(args)), at: time});
        }
    });
    new vm.Script(source, {filename: "m7_user_receiver.js"}).runInContext(c);
    c.loadbang();
    const api = {
        c, events, tasks,
        send: (address, args) => { c.messagename = address; c.anything.apply(c, args); },
        clear: () => { events.length = 0; },
        advance: (ms, keepHeartbeat = false) => {
            const end = time + ms;
            let next = time + 1000;
            while (time < end) {
                time = Math.min(time + 50, end);
                if (keepHeartbeat && time >= next) {
                    api.send("/somnosync/control/heartbeat", [Math.floor(time / 1000)]);
                    next += 1000;
                }
                c.housekeeping();
            }
        },
        eventsAt: port => events.filter(e => e.port === port),
        messages: (port, selector) => events.filter(e => e.port === port && e.args[0] === selector),
        start: (stage = "N1", scale = 0.82) => {
            api.send("/somnosync/control/heartbeat", [0]);
            api.send("/somnosync/control/profile", [stage, 3000, scale]);
            c.arm(1);
        },
        note: (pitch = 60, velocity = 80, channel = 0, track = 0, tick = 0) => api.send("/somnosync/midi/note", [pitch, velocity, channel, track, tick]),
    };
    return api;
}

const results = [];
function test(name, fn) {
    fn();
    results.push({name, passed: true});
}

test("Startup is muted; a profile without heartbeat cannot play remotely", () => {
    const f = fixture();
    assert.strictEqual(f.c.armed, false);
    f.send("/somnosync/control/profile", ["W", 5000, 1]);
    f.note();
    assert.strictEqual(f.messages(0, "play").length, 0);
    assert.strictEqual(f.eventsAt(2).filter(e => e.args[0] === 1).length, 0);
    f.send("/somnosync/control/heartbeat", [0]);
    f.note();
    assert.strictEqual(f.messages(0, "play").length, 1);
    assert.strictEqual(f.eventsAt(2).filter(e => e.args[0] === 1).length, 0, "remote cannot arm output");
});

test("Velocity scale is audit-only; note velocity is normalized exactly once", () => {
    const f = fixture(); f.start("N1", 0.5); f.clear(); f.note(64, 96);
    const play = f.messages(0, "play")[0].args;
    assert(Math.abs(play[2] - 96 / 127 * 0.025) < 1e-12);
    assert.strictEqual(play[3], 20);
});

test("Same-pitch overlaps use separate voices and FIFO note-offs including release tails", () => {
    const f = fixture(); f.start(); f.clear();
    f.note(60, 80); f.note(60, 70);
    const targets = f.messages(0, "target").map(e => e.args[1]);
    assert.deepStrictEqual(targets, [1, 2]);
    f.note(60, 0); f.note(60, 0); f.note(60, 0);
    assert.strictEqual(f.messages(0, "release").length, 2);
    assert(f.c.voices[0] && f.c.voices[1], "tails must occupy their voice until release completes");
    f.advance(250);
    assert.strictEqual(f.c.voices[0], null);
    assert.strictEqual(f.c.voices[1], null);
});

test("Channel and musical track form distinct note identities", () => {
    const f = fixture(); f.start(); f.clear();
    f.note(60, 80, 0, 0); f.note(60, 80, 0, 1); f.note(60, 80, 1, 0);
    f.note(60, 0, 0, 1);
    assert.strictEqual(f.c.voices[0].releaseAtMs, null);
    assert.notStrictEqual(f.c.voices[1].releaseAtMs, null);
    assert.strictEqual(f.c.voices[2].releaseAtMs, null);
});

test("Stop melody preserves current tails and still accepts their due note-offs", () => {
    const f = fixture(); f.start(); f.note(); f.clear();
    f.send("/somnosync/control/stop_melody", ["N2"]);
    assert.strictEqual(f.messages(0, "release").length, 0);
    f.note(62, 80);
    assert.strictEqual(f.messages(0, "play").length, 0);
    f.note(60, 0);
    assert.strictEqual(f.messages(0, "release").length, 1);
});

test("Pad groups all same-tick chord notes; note-offs do not erase the saved harmony", () => {
    const f = fixture(); f.start(); f.clear();
    [48, 52, 55].forEach(p => f.note(p, 50, 1, 1, 480));
    f.send("/somnosync/control/stop_melody", ["N2"]);
    f.send("/somnosync/control/deep_sleep", ["N2"]);
    assert.strictEqual(f.messages(3, "play").length, 0, "wait until the chord group settles");
    f.advance(50);
    const pad = f.messages(3, "play");
    assert.strictEqual(pad.length, 3);
    assert.deepStrictEqual(Array.from(f.c.chordSnapshot), [48, 52, 55]);
    [48, 52, 55].forEach(p => f.note(p, 0, 1, 1, 960));
    assert.deepStrictEqual(Array.from(f.c.chordSnapshot), [48, 52, 55]);
    assert.strictEqual(f.messages(0, "release").length, 3);
    f.send("/somnosync/control/deep_sleep", ["N2"]);
    assert.strictEqual(f.messages(3, "play").length, 3, "repeated policy must not retrigger the pad");
});

test("Deep sleep without a preceding chord starts only pink noise", () => {
    const f = fixture(); f.start(); f.clear();
    f.send("/somnosync/control/stop_melody", ["REM"]);
    f.send("/somnosync/control/deep_sleep", ["REM"]);
    assert.strictEqual(f.messages(3, "play").length, 0);
    assert(f.eventsAt(4).some(e => e.args[0] === 0.007));
    f.note();
    assert.strictEqual(f.messages(0, "play").length, 0);
});

test("SAFE blocks all three tracks; repeated hold and deep-bed commands do not postpone its deadline", () => {
    const f = fixture(); f.start(); f.note();
    f.send("/somnosync/control/safe_hold", ["UNKNOWN", 30, 15]);
    const deadline = f.c.safeDeadlineMs;
    f.clear(); f.note(62, 80); f.note(48, 60, 1, 1); f.note(36, 60, 2, 2);
    assert.strictEqual(f.messages(0, "play").length, 0);
    f.advance(10000, true);
    f.send("/somnosync/control/safe_hold", ["UNKNOWN_AGAIN", 30, 15]);
    f.send("/somnosync/control/deep_sleep", ["HOLD_LAST_DEEP_BED"]);
    assert.strictEqual(f.c.safeDeadlineMs, deadline);
    f.advance(20000, true);
    assert.strictEqual(f.c.fading, true);
    assert(f.eventsAt(2).some(e => e.args[0] === 0 && e.args[1] === 15000));
    f.send("/somnosync/control/deep_sleep", ["STILL_UNKNOWN"]);
    assert.strictEqual(f.c.fading, true);
});

test("Fallback is status-only and cannot promote N1/deep sleep to W", () => {
    const f = fixture(); f.start(); f.clear();
    f.send("/somnosync/fallback/play_preset", ["N1"]);
    f.send("/somnosync/fallback/play_preset", ["W"]);
    assert.strictEqual(f.messages(0, "play").length, 0);
    assert.strictEqual(f.c.stage, "N1");
    assert(f.eventsAt(5).some(e => e.args[1] === "REJECT_UPWARD_OR_DEEP_PRESET"));
});

test("Heartbeat loss fades once, releases all voices, and requires an explicit recovery policy", () => {
    const f = fixture(); f.start(); f.note(); f.clear();
    f.advance(3100);
    assert.strictEqual(f.c.connectionFault, true);
    assert.strictEqual(f.c.remoteAuthorized, false);
    assert.strictEqual(f.messages(0, "release").length, 1);
    assert(f.eventsAt(2).some(e => e.args[0] === 0 && e.args[1] === 1500));
    f.send("/somnosync/control/heartbeat", [4]); f.note(62, 80);
    assert.strictEqual(f.messages(0, "play").length, 0);
    f.send("/somnosync/control/profile", ["N1", 3000, 0.82]); f.note(62, 80);
    assert.strictEqual(f.messages(0, "play").length, 1);
});

test("Empty phrase commits are audit-only, including cutoff zero in SAFE/STOP windows", () => {
    const f = fixture(); f.start(); f.clear();
    f.send("/somnosync/phrase/commit", [17, 0, 1]);
    assert.strictEqual(f.eventsAt(1).length, 0);
    assert(f.eventsAt(5).some(e => e.args[0] === "phrase" && e.args[1] === 17));
    f.send("/somnosync/control/stop_melody", ["N3"]);
    f.send("/somnosync/phrase/commit", [18, 5000, 1]);
    assert.strictEqual(f.c.melodyAllowed, false);
    assert.strictEqual(f.eventsAt(1).length, 0);
});

test("Transport stop clears harmony, releases voices and blocks new notes until a new policy", () => {
    const f = fixture(); f.start(); f.note(); f.note(48, 60, 1, 1, 0); f.advance(50); f.clear();
    f.send("/somnosync/transport/stop", ["REPLAY_COMPLETE"]);
    assert.strictEqual(f.c.remoteAuthorized, false);
    assert.deepStrictEqual(Array.from(f.c.chordSnapshot), []);
    assert(f.messages(0, "release").length > 0);
    assert(f.messages(3, "release").length > 0);
    f.send("/somnosync/control/heartbeat", [1]); f.note(64, 80);
    assert.strictEqual(f.messages(0, "play").length, 0);
});

test("Missing note-off is eventually released even when transport heartbeats continue", () => {
    const f = fixture(); f.start(); f.note(); f.clear(); f.advance(60000, true);
    assert(f.messages(0, "release").some(e => e.args[1] === 250));
    assert(f.eventsAt(5).some(e => e.args[1] === "NOTE_OFF_MISSING_RELEASED"));
});

test("Voice capacity failure fades safely rather than stealing a still-sounding voice", () => {
    const f = fixture(); f.start(); f.clear();
    for (let p = 40; p < 73; p++) f.note(p, 50);
    assert.strictEqual(f.messages(0, "play").length, 32);
    assert.strictEqual(f.c.fading, true);
    assert(f.eventsAt(5).some(e => e.args[1] === "FADE_VOICE_CAPACITY"));
});

test("Manual diagnostic requires arming, has a finite release, and is disabled during a stream", () => {
    const f = fixture(); f.clear(); f.c.localtest();
    assert.strictEqual(f.messages(0, "play").length, 0);
    f.c.arm(1); f.c.localtest();
    assert.strictEqual(f.messages(0, "play").length, 1);
    f.advance(1000);
    assert(f.messages(0, "release").some(e => e.args[1] === 250));
    assert(f.eventsAt(2).some(e => e.args[0] === 0));
    f.start(); f.clear(); f.c.localtest();
    assert.strictEqual(f.messages(0, "play").length, 0);
});

test("Invalid OSC arguments and unknown addresses cannot trigger a voice", () => {
    const f = fixture(); f.start(); f.clear();
    [[128, 80, 0, 0, 0], [60, -1, 0, 0, 0], [60, 80, 16, 0, 0],
        [60, 80, 0, 3, 0], [60, 80, 0, 0, -1], [60, 80, 0, 0], [60, "80", 0, 0, 0]]
        .forEach(a => f.send("/somnosync/midi/note", a));
    f.send("/arm", [1]);
    assert.strictEqual(f.messages(0, "play").length, 0);
    assert(f.eventsAt(5).every(e => e.args[0] === "status"));
});

const report = {
    kind: "Node VM with mocked Max js APIs",
    result: "PASS",
    test_count: results.length,
    tests: results,
    limitations: ["No Max runtime was present.", "MSP graph, audio, listening quality and latency were not tested."],
};
fs.writeFileSync(path.join(__dirname, "js_test_report.json"), JSON.stringify(report, null, 2) + "\n");
process.stdout.write(JSON.stringify(report, null, 2) + "\n");
