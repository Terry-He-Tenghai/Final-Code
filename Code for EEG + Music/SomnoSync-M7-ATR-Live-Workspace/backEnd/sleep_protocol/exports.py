"""Lossless raw CSV exports and single-session archives; no resampling."""
import csv
import json
from pathlib import Path
import tempfile
import zipfile


def export_recording(directory, kind, *, column=None, start=None):
    directory = Path(directory)
    meta = json.loads((directory/'session.json').read_text(encoding='utf8'))
    if meta.get('running'):
        raise ValueError('Stop and save before exporting')
    if kind.startswith('delta'):
        from .delta import export_delta
        return export_delta(directory,kind,column=column,start=start)
    if kind not in ('eeg.csv', 'eog.csv', 'classifications.csv', 'controls.csv', 'session.zip',
                    'features-2s.csv', 'staging-30s.csv', 'baseline.json', 'endpoints.json', 'events-audit.jsonl'):
        raise ValueError('Unsupported export')
    handle = tempfile.NamedTemporaryFile(prefix='sleep-export-', suffix=Path(kind).suffix, delete=False)
    path = Path(handle.name)
    handle.close()
    try:
        if kind == 'session.zip':
            with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
                for name in ('m7_n1.csv', 'raw.jsonl', 'session.json', 'events.jsonl', 'classifications.jsonl', 'board_clock.jsonl',
                             'features_2s.jsonl', 'staging_30s.jsonl', 'events_audit.jsonl', 'baseline.json', 'endpoints.json',
                             'm7_atr_features.jsonl','monitor_2s.csv','rhythm_30s.csv'):
                    source = directory/name
                    if source.is_file():
                        z.write(source, directory.name+'/'+name)
                for item in ('max_mix.wav','audio_sync.json','max_anchors.csv','eeg_audio_index.csv','monitor_audio_index.csv','saturation.jsonl'):
                    source=directory/item
                    if source.is_file() and not source.is_symlink():
                        z.write(source,directory.name+'/'+item,compress_type=zipfile.ZIP_STORED if item.endswith('.wav') else zipfile.ZIP_DEFLATED)
                if meta.get('channel_map'):
                    import io
                    buf=io.StringIO()
                    fields=['stored_column','port','electrode','source','index_zero','number','lsl_label']
                    w=csv.DictWriter(buf,fieldnames=fields)
                    w.writeheader()
                    for row in meta['channel_map']:
                        safe=dict(row)
                        if str(safe.get('lsl_label','')).lstrip().startswith(('=','-','+','@')):
                            safe['lsl_label']="'"+safe['lsl_label']
                        w.writerow(safe)
                    z.writestr(directory.name+'/channel_map.csv',buf.getvalue().encode('utf-8-sig'))
                controller=directory.parent.parent/'m7_playback'/directory.name/'controller_live.jsonl'
                if controller.is_file() and not controller.is_symlink():
                    z.write(controller, directory.name+'/controller_live.jsonl')
                for logname in ('osc_sent.jsonl','audio_runs.jsonl','note_events.jsonl','phrases.jsonl','summary.json','controls.jsonl'):
                    source=controller.parent/logname
                    if source.is_file() and not source.is_symlink():
                        z.write(source,directory.name+'/music/'+logname)
                for mid in controller.parent.glob('replay_*.mid'):
                    if mid.is_file() and not mid.is_symlink() and mid.stem[7:].isdigit():
                        z.write(mid,directory.name+'/music/'+mid.name)
                if meta.get('music_mapping')=='baseline80_floor225':
                    try:
                        from .trial_report import attach
                        attach(z,directory,meta,controller)
                    except Exception as exc:
                        z.writestr(directory.name+'/report_warning.txt', ('Summary unavailable. Original logs retained. '+type(exc).__name__).encode())
        elif kind in ('baseline.json', 'endpoints.json', 'events-audit.jsonl'):
            name = 'events_audit.jsonl' if kind == 'events-audit.jsonl' else kind
            source = directory/name
            if not source.is_file(): raise ValueError('This session has no SomnoSync '+name)
            path.write_bytes(source.read_bytes())
        elif kind in ('features-2s.csv', 'staging-30s.csv'):
            source = directory/('features_2s.jsonl' if kind == 'features-2s.csv' else 'staging_30s.jsonl')
            if not source.is_file(): raise ValueError('This session has no SomnoSync feature/stage log')
            rows = [json.loads(line) for line in source.read_text(encoding='utf8').splitlines()]
            fields = list(dict.fromkeys(k for row in rows for k in row))
            with path.open('w', encoding='utf-8-sig', newline='') as f:
                w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
                w.writerows({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k,v in row.items()} for row in rows)
        elif kind == 'controls.csv':
            fields=['elapsed_s','stage','classification_valid','classification_epoch_end_s',
                    'sound_protocol','modulation_raw_stage','modulation_eligible','modulation_active',
                    'cutoff_hz','target_cutoff_hz','filter_bypass','master_gain','target_master_gain',
                    'envelope','delta_uv','delta_valid','delta_source_time_s',
                    'delta_configured_playout_s','delta_effective_delay_s','delta_latest_sample_age_s',
                    'delta_sampling_mode','delta_buffer_limited','control_interval_s','control_tick_dt_s',
                    'control_source','phase_locked','music']
            with path.open('w',encoding='utf-8-sig',newline='') as out,(directory/'events.jsonl').open(encoding='utf8') as source:
                writer=csv.DictWriter(out,fieldnames=fields);writer.writeheader()
                for line in source:
                    event=json.loads(line);row={**event,**event.get('control',{})}
                    if 'music' in row: row['music'] = json.dumps(row['music'])
                    writer.writerow({k:row.get(k) for k in fields})
        elif kind == 'classifications.csv':
            source = directory/'classifications.jsonl'
            if not source.is_file():
                raise ValueError('This older/rules session has no five-stage model log. Download the session ZIP for offline classification.')
            with path.open('w', encoding='utf-8-sig', newline='') as out, source.open(encoding='utf8') as stream:
                fields = ['start_s', 'end_s', 'stage', 'raw_stage', 'stable_stage', 'stable_is_held',
                          'stable_source_end_s', 'stability_reason', 'pending_stage', 'pending_epochs',
                          'engine','model_version','channels','channel_qc','confidence_source',
                          'available_s','stage5_support','preview_only','sp_candidates','k_candidates','line50_uv','line50_alert','n1_score','n1_cut','before_boundary','boundary_gate','boundary_changed','decision','elapsed_s','error',
                          'confidence', 'quality_passed', 'reason', 'context_s', 'processing_s',
                          'amplitude_gate_enabled', 'model_input_accepted',
                          'audio_control',
                          'inference_method','normalization_epochs','planned_duration_s','time_hour','time_norm',
                          'review_required', 'review_reasons', 'provisional',
                          *['p_'+s for s in ('W', 'N1', 'N2', 'N3', 'REM')]]
                writer = csv.DictWriter(out, fieldnames=fields)
                writer.writeheader()
                for line in stream:
                    r = json.loads(line)
                    row = {k: r.get(k) for k in fields}
                    row.update(model_input_accepted=(r.get('quality') or {}).get('accepted_for_model',r.get('model_input_accepted')),
                               quality_passed=(r.get('quality') or {}).get('passed'),
                               review_reasons=';'.join(r.get('review_reasons', [])))
                    row.update({'p_'+s: (r.get('probabilities') or {}).get(s) for s in ('W', 'N1', 'N2', 'N3', 'REM')})
                    writer.writerow(row)
        else:
            modality = kind.split('.')[0]
            source = directory/'raw.jsonl'
            indices = meta.get('lsl_inputs', {}).get('board', {}).get(modality+'_indices')
            base = meta.get('lsl_inputs', {}).get('board', {}).get('index_base', 0)
            found, shape = False, None
            with path.open('w', encoding='utf-8-sig', newline='') as out, source.open(encoding='utf8') as stream:
                writer = csv.writer(out)
                for line in stream:
                    packet = json.loads(line)
                    if packet.get('modality') != modality:
                        continue
                    x, t = packet['samples'], packet['timestamps_s']
                    if packet.get('unit') != 'uV' or len(x) != len(t) or not x:
                        raise ValueError('Invalid raw voltage packet')
                    n = len(x[0])
                    if not found:
                        if indices is not None and len(indices) != n:
                            raise ValueError('Saved channel map does not match raw data')
                        names = [f'CH{i-base+1}' for i in indices] if indices is not None else [f'{modality.upper()}_{c+1}' for c in range(n)]
                        if modality=='eeg' and meta.get('channel_map'):
                            names=[r['port'] for r in meta['channel_map']]
                            if len(names)!=n:raise ValueError('Invalid selected channel count')
                        writer.writerow(['receiver_session_s', *names])
                        shape, found = n, True
                    if n != shape or any(len(row) != shape for row in x):
                        raise ValueError('Channel count changed')
                    writer.writerows([stamp, *values] for stamp, values in zip(t, x))
                if not found:
                    raise ValueError('No saved '+modality.upper()+' packets in this session')
        return path
    except BaseException:
        path.unlink(missing_ok=True)
        raise
