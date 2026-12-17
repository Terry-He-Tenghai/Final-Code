"""Additive OSC note protocol for a compatible Max receiver; not the legacy 16-field frame."""
from math import pow


class OscClient:
    def __init__(self, host="127.0.0.1", port=9000, client=None):
        if host not in ("127.0.0.1", "localhost", "::1") or not 1024 <= port <= 65535:
            raise ValueError("Use a local OSC receiver and a nonprivileged port")
        if client is None:
            from pythonosc.udp_client import SimpleUDPClient
            client = SimpleUDPClient(host, port)
        self.client = client

    def send(self, event, sequence):
        kind = event["kind"]
        values = event["values"]
        if kind == "note":
            midi, velocity, attack = values
            if not 48 <= midi <= 84 or not 0 <= velocity <= .7 or not .01 <= attack <= 2:
                raise ValueError("Note outside bounded range")
            self.client.send_message("/somno/music/note", [sequence, int(midi), velocity, round(attack * 1000)])
        elif kind in ("gain", "pad"):
            value, = values
            limit = .1 if kind == "gain" else 1.
            if not 0 <= value <= limit:
                raise ValueError("Level outside bounded range")
            self.client.send_message("/somno/music/" + kind, [sequence, value])
        elif kind == "stop":
            self.client.send_message("/somno/emergency", 1)
        else:
            raise ValueError("Unknown music event")
