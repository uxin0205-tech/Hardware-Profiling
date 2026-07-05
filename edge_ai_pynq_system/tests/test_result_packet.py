import unittest

from protocol.result_packet import ResultPacket, decode_binary, decode_json, encode_binary, encode_json
from benchmarks.fake_result_stream.receiver import active_duration, received_fps


class ResultPacketTest(unittest.TestCase):
    def test_json_round_trip_preserves_fields(self):
        packet = ResultPacket.fake(frame_id=7, object_count=2, include_keypoints=True, include_feature=True)

        decoded = decode_json(encode_json(packet))

        self.assertEqual(decoded.camera_id, packet.camera_id)
        self.assertEqual(decoded.frame_id, 7)
        self.assertEqual(len(decoded.bboxes), 2)
        self.assertEqual(len(decoded.keypoints), 2)
        self.assertEqual(len(decoded.feature), len(packet.feature))

    def test_binary_round_trip_preserves_compact_detection_payload(self):
        packet = ResultPacket.fake(frame_id=9, object_count=3)

        decoded = decode_binary(encode_binary(packet))

        self.assertEqual(decoded.frame_id, 9)
        self.assertEqual(decoded.object_count, 3)
        self.assertEqual(len(decoded.bboxes), 3)
        self.assertEqual(decoded.bboxes[0]["class_id"], packet.bboxes[0]["class_id"])

    def test_received_fps_uses_arrival_span_not_full_listen_window(self):
        self.assertAlmostEqual(received_fps(received=60, first_arrival=10.0, last_arrival=11.0, elapsed=2.0), 60.0)
        self.assertAlmostEqual(active_duration(received=60, first_arrival=10.0, last_arrival=11.0, elapsed=2.0), 1.0)


if __name__ == "__main__":
    unittest.main()
