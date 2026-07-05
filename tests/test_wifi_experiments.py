import json
import unittest

from pynq_wifi_experiments.fake_stream_common import (
    PacketStats,
    build_fake_result,
    decode_packet,
    encode_packet,
)
from pynq_wifi_experiments.wifi_metrics import summarize_iperf_json


class IperfSummaryTests(unittest.TestCase):
    def test_summarizes_tcp_sender_bits_per_second(self):
        sample = {
            "start": {"test_start": {"protocol": "TCP", "reverse": 0}},
            "end": {
                "sum_sent": {"bits_per_second": 12_500_000},
                "sum_received": {"bits_per_second": 12_000_000},
            },
        }

        summary = summarize_iperf_json(sample)

        self.assertEqual(summary["protocol"], "TCP")
        self.assertEqual(summary["direction"], "pynq_to_host")
        self.assertEqual(summary["tcp_throughput_mbps"], 12.5)

    def test_summarizes_udp_loss_and_jitter(self):
        sample = {
            "start": {"test_start": {"protocol": "UDP", "reverse": 1}},
            "end": {
                "sum": {
                    "bits_per_second": 49_000_000,
                    "lost_packets": 4,
                    "packets": 1000,
                    "lost_percent": 0.4,
                    "jitter_ms": 2.75,
                }
            },
        }

        summary = summarize_iperf_json(sample)

        self.assertEqual(summary["protocol"], "UDP")
        self.assertEqual(summary["direction"], "host_to_pynq")
        self.assertEqual(summary["udp_throughput_mbps"], 49.0)
        self.assertEqual(summary["udp_lost_packets"], 4)
        self.assertEqual(summary["udp_packets"], 1000)
        self.assertEqual(summary["udp_loss_percent"], 0.4)
        self.assertEqual(summary["jitter_ms"], 2.75)


class FakeStreamTests(unittest.TestCase):
    def test_packet_round_trip_contains_expected_result_fields(self):
        packet = build_fake_result(frame_id=7, timestamp_ns=123456789, feature_len=8)
        payload = encode_packet(packet)

        decoded = decode_packet(payload)

        self.assertEqual(decoded["frame_id"], 7)
        self.assertEqual(decoded["timestamp_ns"], 123456789)
        self.assertIn("bbox", decoded)
        self.assertIn("class_id", decoded)
        self.assertIn("confidence", decoded)
        self.assertIn("keypoints", decoded)
        self.assertEqual(len(decoded["feature"]), 8)

    def test_packet_stats_compute_fps_loss_latency_and_throughput(self):
        stats = PacketStats()
        stats.add_packet(frame_id=0, sent_ns=1_000_000_000, received_ns=1_010_000_000, byte_count=100)
        stats.add_packet(frame_id=1, sent_ns=1_010_000_000, received_ns=1_020_000_000, byte_count=100)
        stats.add_packet(frame_id=3, sent_ns=1_020_000_000, received_ns=1_030_000_000, byte_count=100)

        summary = stats.summary()

        self.assertEqual(summary["received_packets"], 3)
        self.assertEqual(summary["lost_packets"], 1)
        self.assertEqual(summary["loss_percent"], 25.0)
        self.assertEqual(summary["avg_latency_ms"], 10.0)
        self.assertEqual(summary["received_fps"], 150.0)
        self.assertEqual(summary["throughput_kbps"], 120.0)


if __name__ == "__main__":
    unittest.main()
