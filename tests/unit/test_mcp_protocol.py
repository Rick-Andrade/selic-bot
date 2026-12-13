
import unittest

from selicbot.mcp.protocol import (
    ErrorCode,
    ProtocolError,
    create_request,
    create_notification,
    create_response,
    create_error,
    is_notification,
    encode_message,
    decode_message,
    validate_request,
)


class TestMCPProtocol(unittest.TestCase):

    def test_create_request(self):
        request = create_request(
            request_id=1,
            method="tools/list",
            params={},
        )

        self.assertEqual(request["jsonrpc"], "2.0")
        self.assertEqual(request["id"], 1)
        self.assertEqual(request["method"], "tools/list")
        self.assertEqual(request["params"], {})

    def test_create_notification(self):
        notification = create_notification(
            "notifications/initialized"
        )

        self.assertNotIn("id", notification)
        self.assertTrue(is_notification(notification))

    def test_request_is_not_notification(self):
        request = create_request(1, "tools/list")

        self.assertFalse(is_notification(request))

    def test_create_response(self):
        response = create_response(
            request_id=1,
            result={"tools": []},
        )

        self.assertEqual(response["id"], 1)
        self.assertEqual(response["result"], {"tools": []})
        self.assertNotIn("error", response)

    def test_create_error(self):
        response = create_error(
            request_id=1,
            code=ErrorCode.METHOD_NOT_FOUND,
            message="Method not found",
        )

        self.assertEqual(response["id"], 1)
        self.assertEqual(
            response["error"]["code"],
            -32601,
        )
        self.assertNotIn("result", response)

    def test_encode_decode_round_trip(self):
        original = create_request(1, "tools/list")

        encoded = encode_message(original)
        decoded = decode_message(encoded)

        self.assertEqual(original, decoded)

    def test_invalid_json(self):
        with self.assertRaises(ProtocolError) as context:
            decode_message("invalid json")

        self.assertEqual(
            context.exception.code,
            ErrorCode.PARSE_ERROR,
        )

    def test_invalid_jsonrpc_version(self):
        with self.assertRaises(ProtocolError) as context:
            decode_message('{"jsonrpc": "1.0"}')

        self.assertEqual(
            context.exception.code,
            ErrorCode.INVALID_REQUEST,
        )

    def test_invalid_message_type(self):
        with self.assertRaises(ProtocolError):
            decode_message("[]")

    def test_valid_request(self):
        request = create_request(1, "tools/list")

        validate_request(request)

    def test_missing_method(self):
        request = {
            "jsonrpc": "2.0",
            "id": 1,
        }

        with self.assertRaises(ProtocolError):
            validate_request(request)

    def test_invalid_request_id(self):
        for invalid_id in (True, None, [], 1.5):
            with self.subTest(request_id=invalid_id):
                request = create_request(
                    invalid_id,
                    "tools/list",
                )

                with self.assertRaises(ProtocolError):
                    validate_request(request)

    def test_invalid_params(self):
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": "invalid",
        }

        with self.assertRaises(ProtocolError) as context:
            validate_request(request)

        self.assertEqual(
            context.exception.code,
            ErrorCode.INVALID_PARAMS,
        )


if __name__ == "__main__":
    unittest.main()
