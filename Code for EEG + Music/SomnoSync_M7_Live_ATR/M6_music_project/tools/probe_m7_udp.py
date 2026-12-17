"""45 s local UDP timing probe. Requires no Max; does not measure audio latency."""
from collections import Counter
import json
import hashlib
from pathlib import Path
import socket
import struct
import sys
import threading
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_m7 import ROOT, ReplaySession, demo_frames
from m7.m7_config import load_m7_config
from m7.m7_max_bridge import MaxOSCBridge


def decode(packet):
    def string(offset):
        end = packet.index(b'\0', offset)
        return packet[offset:end].decode('utf-8'), (end+4)//4*4
    address, index = string(0)
    tags, index = string(index)
    values = []
    for tag in tags[1:]:
        if tag == 's':
            value, index = string(index)
        elif tag in ('i','f'):
            value = struct.unpack_from('>i' if tag=='i' else '>f', packet, index)[0]
            index += 4
        else:
            raise ValueError(tag)
        values.append(value)
    return address, values


def main():
    receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    receiver.bind(('127.0.0.1', 0))
    receiver.settimeout(0.05)
    records, finished = [], threading.Event()
    def collect():
        while not finished.is_set():
            try:
                packet, _ = receiver.recvfrom(65535)
                address, args = decode(packet)
                records.append((time.perf_counter(), address, args))
            except socket.timeout:
                continue
    thread = threading.Thread(target=collect, daemon=True)
    thread.start()
    config = load_m7_config(ROOT/'config/m7_adaptive_bounds.json')
    with MaxOSCBridge('127.0.0.1', receiver.getsockname()[1]) as bridge:
        session = ReplaySession(config, demo_frames(duration_s=45), duration_s=45,
                                realtime=True, bridge=bridge,
                                output_dir=ROOT/'outputs/m7_phase4/local_udp_probe')
        summary = session.run()
    # Allow the receiver to drain the local socket; this is not an audio wait.
    time.sleep(0.1)
    finished.set()
    thread.join(timeout=1)
    receiver.close()
    arrivals = [(t-session.started, a) for t, address, a in records if address=='/somnosync/midi/note']
    lateness = sorted((t-session._now_seconds(a[4]))*1000 for t,a in arrivals if a[1]>0)
    counts = Counter(address for _, address, _ in records)
    expected = summary['encoded_osc_messages']
    report = {'kind': 'actual wall-clock Python sender to local UDP receiver; no Max/no audio',
              'source_sha256': {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
                                for name in ('run_m7.py','m7/m7_controller.py','m7/m7_max_bridge.py','m7/m7_event_queue.py')},
              'duration_s': 45, 'packet_count_sent': sum(expected.values()),
              'packet_count_received': len(records), 'message_counts_match': dict(counts)==expected,
              'note_on_packets_received': len(lateness), 'note_off_packets_received': sum(a[1]==0 for _,a in arrivals),
              'note_on_arrival_lateness_ms': {'min': min(lateness) if lateness else None,
                 'median': lateness[len(lateness)//2] if lateness else None,
                 'p95': lateness[min(len(lateness)-1,int(0.95*len(lateness)))] if lateness else None,
                 'max': max(lateness) if lateness else None},
              'sender_summary': summary,
              'interpretation': 'One local run, including OS/MIDI-tick scheduling and UDP receipt. Not an audio-onset, physiological-response or hard-realtime guarantee.'}
    path = ROOT/'reports/m7_phase4/local_udp_timing.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='sender_summary'},ensure_ascii=False,indent=2))
    if not report['message_counts_match'] or not lateness or summary['unpaired_note_ids']:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
