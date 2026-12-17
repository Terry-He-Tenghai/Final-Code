import math
import time

STAGES = {'UNKNOWN': -1, 'W': 0, 'N1': 1, 'N2': 2, 'N3': 3, 'REM': 4}


def stage_cutoffs(config):
    return {'W': config.cutoff_w_hz, 'N1': config.cutoff_n1_hz, 'N2': config.cutoff_n2_hz,
            'N3': config.cutoff_n3_hz, 'REM': config.cutoff_rem_hz}


class Controller:
    def __init__(self, config, template=None):
        self.config, self.template = config, template
        self.cutoff = config.cutoff_w_hz
        self.gain = self.mix = 0.
        self.last_time = None

    def step(self, elapsed_s, stage, valid, veto=False, *, audible=None):
        c = self.config
        # A valid class can keep updating timbre while another sound input is
        # buffering. Audibility and the classification target are independent.
        audible = valid if audible is None else bool(valid and audible)
        dt = 0 if self.last_time is None else min(max(elapsed_s - self.last_time, 0), 1)
        self.last_time = elapsed_s
        target_cutoff, target_gain, target_mix = self.cutoff, 0., self.mix
        if c.condition == 'baseline':
            target_gain = 0.
        elif c.condition == 'sham':
            # Open-loop trajectory independent of current subject physiology.
            fraction = min(elapsed_s / c.sham_decay_s, 1)
            target_cutoff = math.exp(math.log(c.cutoff_w_hz) * (1 - fraction) + math.log(c.cutoff_n3_hz) * fraction)
            target_gain, target_mix = c.master_gain, fraction if self.template else 0.
        elif valid:
            target_cutoff = stage_cutoffs(c).get(stage, self.cutoff)
            target_gain = c.master_gain if audible else 0.
            target_mix = {'W': 0., 'N1': .2, 'N2': .8, 'N3': 1.}.get(stage, 0.) if self.template else 0.
        if veto and c.condition == 'active':
            # Freeze the current sound rather than switching abruptly to W timbre.
            target_cutoff, target_gain, target_mix = self.cutoff, self.gain, self.mix
        alpha = 1 - math.exp(-dt / c.ramp_s)
        self.cutoff = math.exp(math.log(self.cutoff) + alpha * (math.log(target_cutoff) - math.log(self.cutoff)))
        gain_alpha = (1 - math.exp(-dt / c.invalid_fade_s)
                      if (c.input_profile == 'eeg_eog' or c.online_audio_enabled) and c.condition == 'active' and not audible else alpha)
        self.gain += gain_alpha * (target_gain - self.gain)
        self.mix += alpha * (target_mix - self.mix)
        envelope = 1 - self.mix + self.mix * (self.template.value(elapsed_s) if self.template else 1)
        return {'stage': stage, 'stage_code': STAGES[stage], 'veto': veto,
                'cutoff_hz': self.cutoff, 'master_gain': min(c.master_gain, max(0., self.gain)),
                'n3_env_mix': self.mix, 'envelope': envelope,
                'target_cutoff_hz': target_cutoff, 'target_master_gain': target_gain,
                'control_source': 'open_loop_clock' if c.condition == 'sham' else c.condition,
                'phase_locked': False}


class OscOutput:
    def __init__(self, config):
        self.config = config
        # A shadow output remains silent for its entire lifetime, including
        # shutdown. Do not rely on a mutable config or a zero-gain frame alone.
        self._shadow_locked = bool(config.m7_shadow_routing_enabled)
        self.client = None
        self.sequence = 0
        if config.osc_enabled and not self._shadow_locked:
            from pythonosc.udp_client import SimpleUDPClient
            self.client = SimpleUDPClient(config.osc_host, config.osc_port)

    def _can_send(self):
        return (self.client is not None and not self._shadow_locked
                and not self.config.m7_shadow_routing_enabled and self.config.osc_enabled)

    def send(self, control):
        self.sequence += 1
        if self._can_send():
            if 'music' in control:
                m = control['music']
                values = [self.sequence, control['stage_code'], control['cutoff_hz'], control['master_gain'],
                          m['a_audio'], m['pad_mode'], m['pad_envelope'], m['melody_level'],
                          m['pad_level'], m['noise_level'], m['bass_level'], m['elapsed_s'],
                          m['condition_code'], m['phase_code'], m['lfo_hz'], m['melody_octave']]
                self.client.send_message('/somno/control', values)
                return
            # One datagram prevents half-updated control frames. Max unpacks atomically.
            values = [self.sequence, control['cutoff_hz'], control['master_gain'], control['envelope'],
                      control['stage_code'], int(control['veto'])]
            # Preserve the original six-field contract; new online patches display
            # Delta in physical units, validity, and an optional full-band bypass.
            if 'delta_uv' in control:
                values.extend([control['delta_uv'], int(control['delta_valid'])])
                if 'filter_bypass' in control:
                    values.append(int(control['filter_bypass']))
            self.client.send_message('/sleep/control', values)

    def stop(self):
        if self.client is not None:
            try:
                if self._can_send():
                    self.client.send_message('/somno/stop', 1)
                    self.client.send_message('/sleep/stop', 1)
            finally:
                self.client._sock.close()
                self.client = None

    def emergency_stop(self):
        if self._can_send():
            self.client.send_message('/somno/emergency', 1)
            self.client.send_message('/sleep/stop', 1)
