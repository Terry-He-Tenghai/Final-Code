from __future__ import annotations

import os
for variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(variable, '2')

import argparse
from datetime import datetime
import json
from pathlib import Path
import shlex
import sys

from .io import read_recording
from .pipeline import check_environment, classify, export_results


def parser():
    p = argparse.ArgumentParser(description='Offline five-stage sleep classifier. EEG required, real EOG optional.')
    p.add_argument('--input', help='One saved session ZIP/folder/raw.jsonl, or numeric CSV')
    p.add_argument('--output', help='A NEW output folder (existing folders are never overwritten)')
    p.add_argument('--eeg-channel', help='Saved channel name, e.g. CH1 or CH3; not a zero-based index')
    p.add_argument('--eeg-position', default='unknown', help='Actual electrode position, e.g. Fp1, Fp2, C3')
    p.add_argument('--reference', default='unknown', help='Actual reference position/name; metadata only, no re-referencing')
    p.add_argument('--eog-channel', help='Optional saved real EOG channel; omit for EEG-only')
    p.add_argument('--real-eog', action='store_true', help='Confirm the optional channel is an actual eye electrode')
    p.add_argument('--full-scale-uv', type=float, help='ADC input full scale, uV; default from session, required for CSV')
    p.add_argument('--confidence-threshold', type=float, default=.6, help='Below this probability, flag review; does not change predicted class')
    p.add_argument('--sample-rate', type=float, help='CSV only: nominal sample rate in Hz')
    p.add_argument('--unit', choices=['uV', 'V'], help='CSV only: explicit voltage unit')
    p.add_argument('--time-column', default='receiver_session_s', help='CSV timestamp header, default receiver_session_s')
    p.add_argument('--inspect', action='store_true', help='Show available saved EEG channels; no prediction')
    p.add_argument('--check', action='store_true', help='Check installed dependencies and bundled model hashes')
    p.add_argument('--wizard', action='store_true', help='Interactive terminal prompts, EEG-only by default')
    return p


def clean_path(text):
    text = text.strip()
    if sys.platform != 'win32':
        parts = shlex.split(text)
        if len(parts) != 1:
            raise ValueError('Drag ONE file/folder into the terminal')
        return parts[0]
    return text.strip('"')


def run(argv=None):
    args = parser().parse_args(argv)
    if args.check:
        print(json.dumps(check_environment(), ensure_ascii=False, indent=2))
        return 0
    if args.wizard and not args.input:
        print('Offline five-stage classification. Stop and save the web session first. No device connection is needed.', flush=True)
        args.input = clean_path(input('Drag one session ZIP/folder or CSV here, then press Enter:\n> '))
    if not args.input:
        parser().error('--input is required (or use --wizard)')
    if args.wizard and Path(args.input).suffix.lower() == '.csv':
        args.sample_rate = args.sample_rate or float(input('CSV sample rate in Hz (e.g. 250): '))
        args.unit = args.unit or (input('CSV voltage unit (uV or V, default uV): ').strip() or 'uV')
        args.time_column = input('Time column (default receiver_session_s): ').strip() or 'receiver_session_s'
        args.full_scale_uv = args.full_scale_uv or float(input('ADC input full scale in uV (187500 for the configured gain-24 board): '))
    recording = read_recording(args.input, include_eog=bool(args.eog_channel), rate=args.sample_rate,
                               unit=args.unit, time_column=args.time_column)
    channels = [{'name': s.name, 'kind': s.kind, 'sample_rate_hz': s.rate, 'samples': len(s.times),
                 'duration_s': float(s.times[-1] - s.times[0] + 1 / s.rate)} for s in recording.signals.values()]
    print(json.dumps({'available_channels': channels, 'source': recording.provenance}, ensure_ascii=False, indent=2), flush=True)
    if args.inspect:
        return 0
    if args.wizard:
        available = [s.name for s in recording.signals.values() if s.kind != 'eog']
        if not args.eeg_channel:
            args.eeg_channel = input(f'Select one EEG channel ({", ".join(available)}, default {available[0]}): ').strip() or available[0]
        if args.eeg_position == 'unknown':
            args.eeg_position = input('Actual electrode position (Fp1/Fp2/C3; leave blank if unknown): ').strip() or 'unknown'
        if args.reference == 'unknown':
            args.reference = input('Actual reference location/name (REF/M1/M2; leave blank if unknown): ').strip() or 'unknown'
    if not args.eeg_channel:
        parser().error('--eeg-channel is required; use --inspect to see available channels')
    if args.output and Path(args.output).expanduser().exists():
        raise FileExistsError('Output folder already exists; select a NEW folder')
    environment = check_environment()
    rows, features, processed, summary = classify(recording, eeg_channel=args.eeg_channel,
        eog_channel=args.eog_channel, real_eog=args.real_eog, eeg_position=args.eeg_position,
        reference=args.reference, full_scale_uv=args.full_scale_uv, confidence_threshold=args.confidence_threshold)
    summary['environment'] = environment
    target = args.output or str(Path.cwd() / 'offline_results' / datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    output = export_results(target, rows, features, processed, summary)
    print('\nDONE: ' + str(output), flush=True)
    print('RESULT: ' + str(output / 'report.html'), flush=True)
    print(json.dumps(summary['stage_counts'], ensure_ascii=False), flush=True)
    if args.wizard:
        import webbrowser
        webbrowser.open((output / 'report.html').as_uri())
    return 0


def main():
    try:
        return run()
    except KeyboardInterrupt:
        print('\nCancelled. Original recording files retained.', file=sys.stderr)
        return 130
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        if 'libomp' in str(exc).lower():
            print('macOS LightGBM needs OpenMP: brew install libomp', file=sys.stderr)
        print('Keep the full error message and check the input/environment before changing settings.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
