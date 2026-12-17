"""Optional acquisition adapters, mapping clocks before interpolation.

Hardware channel assignment is explicit. No new proprietary serial/BLE protocol
is inferred from a device name. Adapter failure stops the session with evidence.
"""
import threading
import time
import json
import numpy as np
from .config import Packet
from .input_checks import stream_header, validate_header, validate_units
from .timing import ACQUISITION_POLL_S, LSL_PULL_TIMEOUT_S


def launch(service, target, name, context=None):
    identifier = service.identifier
    def run():
        try:
            target()
        except Exception as exc:
            with service.lock:
                if identifier == service.identifier:
                    detail = {'adapter': name, 'type': type(exc).__name__, 'message': str(exc)}
                    if context:
                        detail['input'] = dict(context)
                    if service.running:
                        service.state['adapter_error'] = detail
                        service.stop('adapter_error:' + name)
                    else:
                        # Stopping the board destroys its outlets. Inlets still unwinding
                        # can report LostError; preserve the failure which stopped us.
                        service.state.setdefault('adapter_cleanup_errors', []).append(detail)
                        save = getattr(service, '_save', None)
                        if callable(save):
                            save()
    thread = threading.Thread(target=run, daemon=True, name='protocol-' + name)
    service.adapters.append(thread)
    thread.start()
    return thread


def lsl_stream(service, modality, stream_name, source_id=None, *, from_board=False):
    identifier, stopped = service.identifier, service.stop_event
    origin_s = service.lsl_origin_s
    context = {'modality': modality, 'requested_name': stream_name, 'requested_source_id': source_id}
    def run():
        import pylsl
        matches = pylsl.resolve_byprop('source_id' if source_id else 'name', source_id or stream_name, minimum=1, timeout=15)
        context['matched_count'] = len(matches)
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one LSL stream with configured name: '
                             f'{modality.upper()} name={stream_name!r}, source_id={source_id!r}, found={len(matches)}')
        info = matches[0]
        context['observed'] = stream_header(info)
        if info.name() != stream_name:
            raise ValueError(f'Resolved source ID has an unexpected stream name: '
                             f'expected {stream_name!r}, received {info.name()!r}')
        rate = info.nominal_srate()
        validate_header(info, modality)
        # Retain original sender timestamps for audit; apply correction exactly once.
        # Do not smooth across losses or change clock domains using the wall clock.
        inlet = pylsl.StreamInlet(info, max_buflen=5, recover=False, processing_flags=pylsl.proc_none)
        try:
            full_info = inlet.info(timeout=5)
            validate_header(full_info, modality)
            context['observed']['units'] = validate_units(full_info, modality)
            columns=None
            engine=service.config.classification_engine
            if modality=='eeg' and engine in ('boundary4','channel_test'):
                from .selected import select_columns
                columns,labels=select_columns(full_info,service.config.eeg_indices,from_board,engine=='boundary4')
                context['observed']['channels_in_order']=labels
                with service.lock:
                    if service.identifier!=identifier or not service.running:return
                    for row,label in zip(service.state['channel_map'],labels):
                        row['lsl_label']=label
                    service._save()
            correction = inlet.time_correction(timeout=5)
            next_correction = pylsl.local_clock() + 1
            while service.running and not stopped.is_set() and identifier == service.identifier:
                if pylsl.local_clock() >= next_correction:
                    correction = inlet.time_correction(timeout=.25)
                    next_correction = pylsl.local_clock() + 1
                if inlet.was_clock_reset():
                    raise ValueError('LSL sender clock reset: start a new session after checking the source')
                samples, stamps = inlet.pull_chunk(timeout=LSL_PULL_TIMEOUT_S, max_samples=round(rate))
                if not stamps:
                    continue
                t = np.asarray(stamps) + correction - origin_s
                keep = t >= 0
                if keep.any():
                    x=np.asarray(samples)[keep]
                    if columns is not None:x=x[:,columns]
                    service.ingest(Packet(modality=modality, unit='g' if modality == 'imu' else 'uV',
                        sample_rate_hz=rate, timestamps_s=t[keep].tolist(),
                        samples=x.tolist(), lsl_evidence={
                            'source_id': info.source_id(), 'stream_name': stream_name, 'stream_uid': info.uid(),
                            'sender_timestamps_s': np.asarray(stamps)[keep].tolist(),
                            'correction_s': correction, 'received_lsl_s': pylsl.local_clock(),
                            'receiver_origin_s': origin_s, 'postprocessing': 'manual_clock_correction_once'}),
                        session_id=identifier)
        finally:
            inlet.close_stream()
    return launch(service, run, 'lsl-' + modality, context)


def brainflow_eeg(service, ip, port, eeg_indices, eog_indices=None, emg_indices=None,
                  stream_names=None, source_ids=None, *, board_channels=16):
    identifier, stopped = service.identifier, service.stop_event
    session_path = service.path
    def run():
        import pylsl
        from brainflow.board_shim import BoardShim, BoardIds, BrainFlowInputParams
        params = BrainFlowInputParams()
        params.ip_address, params.ip_port, params.timeout = ip, port, 10
        kind = (BoardIds.CYTON_WIFI_BOARD if board_channels == 8 else BoardIds.CYTON_DAISY_WIFI_BOARD).value
        board = BoardShim(kind, params)
        diagnostics = None
        prepared = streaming = False
        try:
            board.prepare_session()
            prepared = True
            board.config_board('~6')  # 250 Hz; match existing LK-Mini adapter.
            # Shared SRB2 reference, 24x gain for EEG and the two periocular leads.
            # The configured reference electrode and BIAS are additional contacts.
            board.config_board(''.join(f'x{str(i+1) if i < 8 else "QWERTYUI"[i-8]}060110X' for i in range(board_channels)))
            board.start_stream()
            streaming = True
            channels = BoardShim.get_eeg_channels(kind)
            if len(channels) != board_channels:
                raise ValueError('BrainFlow board channel count differs from configured hardware')
            counter_channel = BoardShim.get_package_num_channel(kind)
            timestamp_channel = BoardShim.get_timestamp_channel(kind)
            from .bridge_clock import CounterLslClock
            clock = CounterLslClock(250)
            diagnostics = (session_path / 'board_clock.jsonl').open('w', encoding='utf8')
            # Publish host-acquisition timestamps in the producer LSL clock domain.
            # Receipt-based timestamping does not measure ADC/transport latency.
            from .lsl_outlet import RegularLslOutlet
            outlets = {m: RegularLslOutlet(stream_names[m], m, 250,
                       ['EOG_L', 'EOG_R'] if m == 'eog' else ['CH'+str(i+1) for i in ix],
                       'uV', source_ids[m], metadata={
                           'board_channels': board_channels, 'board_indices_zero_based': ','.join(map(str, ix)),
                           'reference_mode': 'shared_SRB2',
                           **({'montage': service.config.eog_montage, 'reference': service.config.eog_reference,
                               'correlation_mode': service.config.eog_correlation_mode} if m == 'eog' else {})})
                       for m, ix in [('eeg', eeg_indices), ('eog', eog_indices),
                       ('emg', emg_indices)] if ix}
            last_received = time.monotonic()
            while service.running and not stopped.wait(ACQUISITION_POLL_S) and identifier == service.identifier:
                data = board.get_board_data()
                if not data.shape[1]:
                    if time.monotonic() - last_received > 10:
                        raise RuntimeError('No EEG received for 10 seconds')
                    continue
                last_received = time.monotonic()
                receipt = pylsl.local_clock()
                stamps = clock.timestamps(data[counter_channel], receipt, data[timestamp_channel])
                diagnostics.write(json.dumps({'package_ids': data[counter_channel].tolist(),
                    'hardware_timestamps_s': data[timestamp_channel].tolist(),
                    'producer_lsl_timestamps_s': stamps.tolist(), 'receipt_lsl_s': receipt, 'clock_warning': clock.last_clock_warning,
                    'scope': 'host-anchored bridge; fixed ADC/transport delay uncalibrated'}, allow_nan=False) + '\n')
                diagnostics.flush()
                for modality, indices in [('eeg', eeg_indices), ('eog', eog_indices), ('emg', emg_indices)]:
                    if indices:
                        values = data[np.asarray(channels)[indices]].T
                        outlets[modality].push(values, timestamps_lsl_s=stamps)
        finally:
            if diagnostics:
                diagnostics.close()
            try:
                if streaming:
                    board.stop_stream()
            finally:
                if prepared:
                    board.release_session()
    return launch(service, run, 'brainflow')
