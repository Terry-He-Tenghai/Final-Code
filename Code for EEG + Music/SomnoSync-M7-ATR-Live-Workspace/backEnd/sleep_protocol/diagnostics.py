"""EEG/EOG transport checks, isolated from participant protocol sessions.

No scoring, templates, decision gates or audio controller are instantiated here.
The existing board and LSL adapters are exercised without requiring a wrist device.
"""
import argparse
from collections import deque
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import time
from types import SimpleNamespace
import uuid

import numpy as np

from . import adapters


class DiagnosticRecorder:
    def __init__(self, output, origin_s, settings):
        self.path = Path(output)
        self.path.mkdir(parents=True, exist_ok=False)
        self.identifier = uuid.uuid4().hex
        self.lsl_origin_s = origin_s
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.adapters = []
        self.running = True
        self.config = SimpleNamespace(eog_montage='Bilateral periocular skin below outer canthi',
            eog_reference=settings['eog_reference'], eog_correlation_mode='either')
        self.settings = settings
        self.state = {'scope': 'eeg_eog_hardware_diagnostics_only', 'id': self.identifier,
            'started_utc': datetime.now(timezone.utc).isoformat(), 'running': True,
            'usable_for_sleep_endpoints': False, 'physiological_quality_verified': False,
            'receiver_lsl_origin_s': origin_s, 'settings': settings, 'streams': {},
            'raw_complete': False, 'transport_checks_complete': False}
        self.last_arrivals = {}
        self.raw = (self.path / 'raw.jsonl').open('w', encoding='utf8')
        self._save()

    def _save(self):
        temporary = self.path / 'diagnostic.tmp'
        temporary.write_text(json.dumps(self.state, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf8')
        temporary.replace(self.path / 'diagnostic.json')

    def ingest(self, packet, session_id):
        with self.lock:
            if not self.running or session_id != self.identifier:
                return
            evidence = packet.lsl_evidence
            if packet.modality not in ('eeg', 'eog') or evidence is None:
                raise ValueError('Diagnostics require EEG/EOG with LSL evidence')
            if evidence.receiver_origin_s != self.lsl_origin_s:
                raise ValueError('Receiver LSL origin differs')
            expected = np.asarray(evidence.sender_timestamps_s) + evidence.correction_s - self.lsl_origin_s
            if not np.allclose(packet.timestamps_s, expected, atol=1e-7, rtol=0):
                raise ValueError('LSL correction must be applied exactly once')
            t = np.asarray(packet.timestamps_s)
            old = self.state['streams'].get(packet.modality)
            if old and (old['source_id'] != evidence.source_id or old['stream_uid'] != evidence.stream_uid
                        or old['sample_rate_hz'] != packet.sample_rate_hz
                        or old['channels'] != len(packet.samples[0])):
                raise ValueError('Stream identity, rate or channel count changed')
            if old and t[0] <= old['last_sample_s']:
                raise ValueError('Timestamps overlap or run backwards')
            intervals = np.diff(np.r_[old['last_sample_s'], t] if old else t)
            gaps = int(np.count_nonzero(intervals > 1.5 / packet.sample_rate_hz))
            try:
                self.raw.write(packet.model_dump_json() + '\n')
                self.raw.flush()
            except OSError as exc:
                self.state['write_error'] = str(exc)
                raise
            self.state['streams'][packet.modality] = {
                'samples': (old['samples'] if old else 0) + len(t),
                'sample_rate_hz': packet.sample_rate_hz, 'channels': len(packet.samples[0]),
                'first_sample_s': old['first_sample_s'] if old else float(t[0]),
                'last_sample_s': float(t[-1]), 'gap_count': (old['gap_count'] if old else 0) + gaps,
                'largest_interval_s': max(old['largest_interval_s'] if old else 0,
                    float(intervals.max()) if len(intervals) else 0),
                'source_id': evidence.source_id, 'stream_uid': evidence.stream_uid,
                'last_correction_s': evidence.correction_s}
            self.last_arrivals[packet.modality] = time.monotonic()

    def stop(self, reason='operator_stop'):
        with self.lock:
            self.running = False
            self.stop_event.set()
            self.state.update(running=False)
            self.state.setdefault('stop_reason', reason)

    def finish(self):
        self.stop()
        deadline = time.monotonic() + 20
        for worker in self.adapters:
            worker.join(timeout=max(0, deadline - time.monotonic()))
        with self.lock:
            alive = [worker.name for worker in self.adapters if worker.is_alive()]
            if alive:
                self.state['unfinished_workers'] = alive
            try:
                self.raw.flush()
                self.raw.close()
                self.state['raw_complete'] = not alive and 'write_error' not in self.state
            except OSError as exc:
                self.state['write_error'] = str(exc)
            streams = self.state['streams']
            self.state['transport_checks_complete'] = (
                self.state['raw_complete'] and self.state['stop_reason'] == 'duration_complete'
                and 'adapter_error' not in self.state and set(streams) == {'eeg', 'eog'}
                and all(s['gap_count'] == 0 and s['last_sample_s'] - s['first_sample_s']
                        >= self.settings['seconds'] - 1 for s in streams.values()))
            self._save()
        try:
            export_waveforms(self.path, self.settings)
        except Exception as exc:
            self.state['export_error'] = {'type': type(exc).__name__, 'message': str(exc)}
            self._save()
        return self.state


def export_waveforms(path, settings):
    """Export every sample to CSV, plus the last 60 s to an unfiltered plot."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from contextlib import ExitStack
    path = Path(path)
    tails = {}
    with ExitStack() as stack:
        writers = {}
        with (path / 'raw.jsonl').open(encoding='utf8') as raw:
            for line in raw:
                packet = json.loads(line)
                modality, rate = packet['modality'], packet['sample_rate_hz']
                if modality not in writers:
                    labels = ['CH' + str(i + 1) for i in settings['eeg_indices']] if modality == 'eeg' else ['EOG_L', 'EOG_R']
                    stream = stack.enter_context((path / (modality + '.csv')).open('w', encoding='utf8', newline=''))
                    writers[modality] = csv.writer(stream)
                    writers[modality].writerow(['receiver_session_s'] + [x + '_uV' for x in labels])
                    tails[modality] = (deque(maxlen=round(rate * 60)), labels, rate)
                for t, values in zip(packet['timestamps_s'], packet['samples']):
                    row = [t] + values
                    writers[modality].writerow(row)
                    tails[modality][0].append(row)
    if not tails:
        return
    fig = Figure(figsize=(13, 2.2 * sum(len(v[1]) for v in tails.values())), layout='constrained')
    FigureCanvasAgg(fig)
    axes = iter(fig.subplots(sum(len(v[1]) for v in tails.values()), 1, squeeze=False).ravel())
    for modality, (rows, labels, rate) in tails.items():
        data = np.asarray(rows)
        gaps = np.r_[False, np.diff(data[:, 0]) > 1.5 / rate]
        for column, label in enumerate(labels, 1):
            ax = next(axes)
            values = data[:, column].copy()
            values[gaps] = np.nan
            ax.plot(data[:, 0], values, linewidth=.65, color='#185b7c' if modality == 'eeg' else '#a45125')
            ax.set_ylabel(label + ' (uV)')
            ax.set_xlabel('Receiver session time (s)')
            ax.grid(alpha=.2)
    fig.suptitle('Hardware diagnostics | raw, unfiltered | last 60 seconds | no sleep scoring')
    fig.savefig(path / 'waveforms.png', dpi=140)


def indices(value):
    try:
        return [int(x.strip()) for x in value.split(',')]
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use comma-separated zero-based indices') from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description='Real-board EEG/EOG transport check; no wrist device or sleep scoring')
    parser.add_argument('--board-channels', type=int, choices=[8, 16], required=True)
    parser.add_argument('--ip', default='192.168.4.1')
    parser.add_argument('--port', type=int, default=12345)
    parser.add_argument('--eeg-indices', type=indices, default=[0, 2])
    parser.add_argument('--eog-indices', type=indices, default=[6, 7])
    parser.add_argument('--eog-reference', required=True)
    parser.add_argument('--wiring-verified', action='store_true')
    parser.add_argument('--seconds', type=int, default=60)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    assigned = args.eeg_indices + args.eog_indices
    if (not args.wiring_verified or not args.eog_reference.strip() or not 10 <= args.seconds <= 600
            or not 1024 <= args.port <= 65535 or not args.eeg_indices or len(args.eog_indices) != 2
            or len(set(assigned)) != len(assigned) or any(i < 0 or i >= args.board_channels for i in assigned)):
        parser.error('Verify wiring/reference; duration 10–600 s; distinct valid EEG/EOG indices; EOG exactly 2')
    import pylsl
    service = DiagnosticRecorder(args.output, pylsl.local_clock(), {
        **vars(args), 'output': str(args.output), 'reference_mode': 'shared_SRB2',
        'sample_rate_hz': 250, 'gain': 24, 'index_base': 0})
    names = {'eeg': 'SleepDiagEEG', 'eog': 'SleepDiagEOG'}
    ids = {m: 'hardware-diagnostic-' + service.identifier + '-' + m for m in names}
    print('Hardware diagnostics only. Close the other board application. Output:', service.path, flush=True)
    try:
        adapters.brainflow_eeg(service, args.ip, args.port, args.eeg_indices, args.eog_indices,
            stream_names=names, source_ids=ids, board_channels=args.board_channels)
        for modality, name in names.items():
            adapters.lsl_stream(service, modality, name, ids[modality])
        ready_deadline, stop_at, next_progress = time.monotonic() + 30, None, 0
        while service.running:
            now = time.monotonic()
            with service.lock:
                ready = set(service.last_arrivals) == {'eeg', 'eog'}
                if ready and stop_at is None:
                    stop_at = now + args.seconds
                    print('Both streams received. Perform the documented eye-movement check now.', flush=True)
                stale = ready and any(now - t > 3 for t in service.last_arrivals.values())
                counts = {m: s['samples'] for m, s in service.state['streams'].items()}
            if stale:
                service.stop('stream_stale_over_3_seconds')
            elif stop_at is not None and now >= stop_at:
                service.stop('duration_complete')
            elif not ready and now >= ready_deadline:
                service.stop('streams_not_ready')
            if now >= next_progress:
                print('Received samples:', counts, flush=True)
                next_progress = now + 5
            service.stop_event.wait(.1)
    except KeyboardInterrupt:
        service.stop('operator_interrupt')
    except Exception as exc:
        service.state['adapter_error'] = {'type': type(exc).__name__, 'message': str(exc)}
        service.stop('diagnostic_error')
    finally:
        result = service.finish()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print('Human waveform and electrode review is still required. No physiological quality pass is inferred.')
    return 0 if result['transport_checks_complete'] and 'export_error' not in result else 1


if __name__ == '__main__':
    raise SystemExit(main())
