import unittest

from socketlab.framing import (
    FrameDecoder, FrameProtocolError, FrameTooLarge, TruncatedFrame, encode_frame,
)


class FrameDecoderTests(unittest.TestCase):
    def test_header_split_across_four_reads(self):
        decoder = FrameDecoder()
        frame = encode_frame(b"hello")
        self.assertEqual(decoder.feed(frame[:1]), [])
        self.assertEqual(decoder.feed(frame[1:2]), [])
        self.assertEqual(decoder.feed(frame[2:3]), [])
        self.assertEqual(decoder.feed(frame[3:4]), [])
        self.assertEqual(decoder.feed(frame[4:]), [b"hello"])
        decoder.finish()

    def test_payload_fragmentation(self):
        decoder = FrameDecoder()
        self.assertEqual(decoder.feed(b"\x00\x00\x00\x05he"), [])
        self.assertEqual(decoder.feed(b"l"), [])
        self.assertEqual(decoder.feed(b"lo"), [b"hello"])

    def test_multiple_frames_in_one_chunk_and_zero_length_frame(self):
        decoder = FrameDecoder()
        data = encode_frame(b"one") + encode_frame(b"") + encode_frame(b"two")
        self.assertEqual(decoder.feed(data), [b"one", b"", b"two"])
        decoder.finish()

    def test_eof_distinguishes_partial_header_and_payload(self):
        header = FrameDecoder()
        header.feed(b"\x00\x00")
        with self.assertRaises(TruncatedFrame) as caught:
            header.finish()
        self.assertEqual(caught.exception.phase, "header")

        payload = FrameDecoder()
        payload.feed(b"\x00\x00\x00\x04ab")
        with self.assertRaises(TruncatedFrame) as caught:
            payload.finish()
        self.assertEqual(caught.exception.phase, "payload")
        self.assertEqual((caught.exception.received, caught.exception.expected), (2, 4))

    def test_clean_eof_is_terminal_and_finish_is_idempotent(self):
        decoder = FrameDecoder()
        self.assertEqual(decoder.feed(encode_frame(b"done")), [b"done"])
        decoder.finish()
        decoder.finish()
        with self.assertRaises(FrameProtocolError):
            decoder.feed(encode_frame(b"after-eof"))

    def test_oversized_length_is_rejected_before_payload(self):
        decoder = FrameDecoder(max_frame_size=8)
        with self.assertRaises(FrameTooLarge):
            decoder.feed((9).to_bytes(4, "big"))
        self.assertEqual(decoder.buffered_bytes, 0)
        with self.assertRaises(ValueError):
            decoder.feed(b"")

    def test_encoder_enforces_limit(self):
        with self.assertRaises(FrameTooLarge):
            encode_frame(b"123", max_frame_size=2)



    def test_accepts_non_contiguous_memoryview(self):
        encoded = encode_frame(b"strided")
        interleaved = bytearray()
        for value in encoded:
            interleaved.extend((value, 0))
        view = memoryview(interleaved)[::2]
        decoder = FrameDecoder()
        self.assertEqual(decoder.feed(view), [b"strided"])
        decoder.finish()

    def test_rejects_invalid_frame_limits_and_non_bytes_input(self):
        for limit in (True, -1):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                FrameDecoder(max_frame_size=limit)
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                encode_frame(b"x", max_frame_size=limit)

        decoder = FrameDecoder()
        with self.assertRaises(TypeError):
            decoder.feed("not bytes")

if __name__ == "__main__":
    unittest.main()
