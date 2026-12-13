
import io
import unittest

from selicbot.mcp.protocol import (
    ProtocolError,
    create_request,
    create_response,
    create_notification,
    encode_message,
)

from selicbot.mcp.transport import StdioTransport


class TestStdioTransport(unittest.TestCase):

    def setUp(self):
        self.input_stream = io.BytesIO()
        self.output_stream = io.BytesIO()

        self.transport = StdioTransport(
            input_stream=self.input_stream,
            output_stream=self.output_stream,
        )

    def test_send_request(self):
        request = create_request(
            request_id=1,
            method="tools/list",
        )

        self.transport.send(request)

        expected = (
            encode_message(request) + "\n"
        ).encode("utf-8")

        self.assertEqual(
            self.output_stream.getvalue(),
            expected,
        )

    def test_receive_request(self):
        request = create_request(
            request_id=1,
            method="tools/list",
        )

        payload = (
            encode_message(request) + "\n"
        ).encode("utf-8")

        self.input_stream.write(payload)
        self.input_stream.seek(0)

        received = self.transport.receive()

        self.assertEqual(received, request)

    def test_receive_empty_stream(self):
        self.assertIsNone(
            self.transport.receive()
        )

    def test_send_multiple_messages(self):
        first = create_request(1, "tools/list")
        second = create_request(2, "ping")

        self.transport.send(first)
        self.transport.send(second)

        lines = self.output_stream.getvalue().splitlines()

        self.assertEqual(len(lines), 2)

        self.assertEqual(
            lines[0],
            encode_message(first).encode("utf-8"),
        )

        self.assertEqual(
            lines[1],
            encode_message(second).encode("utf-8"),
        )

    def test_receive_multiple_messages(self):
        first = create_request(1, "tools/list")
        second = create_request(2, "ping")

        for message in (first, second):
            self.input_stream.write(
                (encode_message(message) + "\n")
                .encode("utf-8")
            )

        self.input_stream.seek(0)

        self.assertEqual(
            self.transport.receive(),
            first,
        )

        self.assertEqual(
            self.transport.receive(),
            second,
        )

        self.assertIsNone(
            self.transport.receive()
        )

    def test_invalid_json(self):
        self.input_stream.write(b"invalid json\n")
        self.input_stream.seek(0)

        with self.assertRaises(ProtocolError):
            self.transport.receive()

    def test_utf8_message(self):
        response = create_response(
            request_id=1,
            result={
                "text": "Inflação e política monetária"
            },
        )

        self.transport.send(response)

        raw_data = self.output_stream.getvalue()

        self.input_stream.write(raw_data)
        self.input_stream.seek(0)

        received = self.transport.receive()

        self.assertEqual(received, response)

    def test_notification(self):
        notification = create_notification(
            "notifications/initialized"
        )

        self.transport.send(notification)

        self.input_stream.write(
            self.output_stream.getvalue()
        )

        self.input_stream.seek(0)

        self.assertEqual(
            self.transport.receive(),
            notification,
        )

    def test_single_line_framing(self):
        response = create_response(
            request_id=1,
            result={
                "text": "First line\nSecond line"
            },
        )

        self.transport.send(response)

        raw_data = self.output_stream.getvalue()

        self.assertEqual(
            raw_data.count(b"\n"),
            1,
        )

        self.assertTrue(
            raw_data.endswith(b"\n")
        )

    def test_output_is_flushed(self):

        class TrackingStream(io.BytesIO):

            def __init__(self):
                super().__init__()
                self.flushed = False

            def flush(self):
                self.flushed = True
                super().flush()

        output = TrackingStream()

        transport = StdioTransport(
            input_stream=self.input_stream,
            output_stream=output,
        )

        transport.send(
            create_request(1, "ping")
        )

        self.assertTrue(output.flushed)


if __name__ == "__main__":
    unittest.main()
