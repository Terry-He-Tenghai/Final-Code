"""Deterministic engineering replay; synthetic labels are never clinical evidence."""
import numpy as np
from .config import Packet
from .audio import Template


def synthetic_packets(seconds=180, seed=42, modalities=('eeg', 'eog', 'imu', 'emg')):
    rng = np.random.default_rng(seed)
    for second in range(seconds):
        stage = 'W' if second < 45 else 'N1' if second < 90 else 'N2' if second < 135 else 'N3'
        for modality, rate in [('eeg', 250), ('eog', 100), ('imu', 50), ('emg', 250)]:
            t = second + np.arange(rate) / rate
            if modality == 'eeg':
                y = {'W': 30 * np.sin(2*np.pi*10*t), 'N1': 20 * np.sin(2*np.pi*6*t),
                     'N2': 12 * np.sin(2*np.pi*6*t) + 18 * np.sin(2*np.pi*13*t) * ((t % 4) < 1),
                     'N3': 65 * np.sin(2*np.pi*t)}[stage]
                x = np.column_stack([y, y * .9]) + rng.normal(0, 1, (rate, 2))
            elif modality == 'eog':
                y = 15 * np.sin(2*np.pi*.25*t) if stage == 'N1' else np.zeros(rate)
                x = np.column_stack([y, -y]) + rng.normal(0, .5, (rate, 2))
            elif modality == 'imu':
                x = np.column_stack([np.zeros(rate), np.zeros(rate), np.ones(rate)])
                if second == 100:
                    x[:, 0] = 1.5
            else:
                x = (2 * np.sin(2*np.pi*35*t) + rng.normal(0, .5, rate))[:, None]
            if modality in modalities:
                yield Packet(modality=modality, unit='g' if modality == 'imu' else 'uV',
                             sample_rate_hz=rate, timestamps_s=t.tolist(), samples=x.tolist())


def demo_template():
    return Template(.6 + .4 * np.sin(2*np.pi*np.arange(600)/20),
                    {'synthetic': True, 'mechanism': 'synthetic_demo_only'})


def run_demo(service, seconds=180):
    if service.config.classification_engine in ('yasa_rolling','boundary4'):
        raise ValueError('The 180-second rule demo is not an online classifier validation. Use saved packet replay or live EEG.')
    if service.config.mode != 'replay':
        raise ValueError('Demo cannot run in a live session')
    if service.buffer.streams:
        raise ValueError('Start a fresh replay session before running the synthetic demo')
    if service.controller.template is None:
        service.controller.template = demo_template()
        service.state['template'] = service.controller.template.metadata
    for packet in synthetic_packets(min(seconds, service.config.duration_s), modalities=service.config.required_modalities):
        if not service.running:
            break
        service.ingest(packet)
        if packet.modality == service.config.required_modalities[-1]:
            service.tick()
    return service.status()
