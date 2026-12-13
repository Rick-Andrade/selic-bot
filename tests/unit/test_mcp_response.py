
"""Unit tests for MCP response validation."""

import unittest

from selicbot.mcp.protocol import (
    ResponseValidationError,
    RemoteRPCError,
    create_response,
    create_error,
    create_request,
    create_notification,
    is_response,
    validate_response,
    validate_response_id,
    extract_response_result,
)


class TestMCPResponse(unittest.TestCase):

    def test_valid_response(self):
        response = create_response(
            1,
            {"tools": []},
        )

        validate_response(response)

    def test_valid_empty_result(self):
        response = create_response(1, {})

        validate_response(response)

    def test_valid_error_response(self):
        response = create_error(
            1,
            -32601,
            "Method not found",
        )

        validate_response(response)

    def test_is_response(self):
        response = create_response(1, {})

        self.assertTrue(is_response(response))

    def test_request_is_not_response(self):
        request = create_request(1, "ping")

        self.assertFalse(is_response(request))

    def test_notification_is_not_response(self):
        notification = create_notification(
            "notifications/initialized"
        )

        self.assertFalse(is_response(notification))

    def test_invalid_response_type(self):
        with self.assertRaises(ResponseValidationError):
            validate_response([])

    def test_invalid_protocol_version(self):
        response = {
            "jsonrpc": "1.0",
            "id": 1,
            "result": {},
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_missing_response_id(self):
        response = {
            "jsonrpc": "2.0",
            "result": {},
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_invalid_response_id(self):
        for invalid_id in (None, True, [], 1.5):
            with self.subTest(request_id=invalid_id):
                response = create_response(
                    invalid_id,
                    {},
                )

                with self.assertRaises(
                    ResponseValidationError
                ):
                    validate_response(response)

    def test_string_response_id(self):
        response = create_response(
            "request-001",
            {},
        )

        validate_response(response)

    def test_result_and_error(self):
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": {},
            "error": {
                "code": -32603,
                "message": "Internal error",
            },
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_missing_result_and_error(self):
        response = {
            "jsonrpc": "2.0",
            "id": 1,
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_invalid_result_type(self):
        for result in (None, 10, "text", []):
            with self.subTest(result=result):
                response = create_response(1, result)

                with self.assertRaises(
                    ResponseValidationError
                ):
                    validate_response(response)

    def test_invalid_error_type(self):
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "error": "Internal error",
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_invalid_error_code(self):
        for code in ("-32601", True, None, 1.5):
            with self.subTest(code=code):
                response = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "error": {
                        "code": code,
                        "message": "Error",
                    },
                }

                with self.assertRaises(
                    ResponseValidationError
                ):
                    validate_response(response)

    def test_invalid_error_message(self):
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "error": {
                "code": -32603,
                "message": 123,
            },
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_matching_response_id(self):
        response = create_response(10, {})

        validate_response_id(
            response,
            expected_id=10,
        )

    def test_mismatched_response_id(self):
        response = create_response(10, {})

        with self.assertRaises(ResponseValidationError):
            validate_response_id(
                response,
                expected_id=11,
            )

    def test_response_id_type_mismatch(self):
        response = create_response("10", {})

        with self.assertRaises(ResponseValidationError):
            validate_response_id(
                response,
                expected_id=10,
            )

    def test_extract_result(self):
        expected = {
            "rate": 12.5,
            "unit": "% per year",
        }

        response = create_response(
            1,
            expected,
        )

        result = extract_response_result(
            response,
            expected_id=1,
        )

        self.assertEqual(result, expected)

    def test_extract_remote_error(self):
        response = create_error(
            1,
            -32601,
            "Method not found",
        )

        with self.assertRaises(RemoteRPCError) as context:
            extract_response_result(
                response,
                expected_id=1,
            )

        error = context.exception

        self.assertEqual(error.code, -32601)
        self.assertEqual(
            error.message,
            "Method not found",
        )
        self.assertEqual(error.request_id, 1)

    def test_remote_error_with_data(self):
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "error": {
                "code": -32000,
                "message": "Server error",
                "data": {
                    "reason": "Unavailable",
                },
            },
        }

        with self.assertRaises(RemoteRPCError) as context:
            extract_response_result(
                response,
                expected_id=1,
            )

        self.assertEqual(
            context.exception.data,
            {"reason": "Unavailable"},
        )

    def test_uncorrelated_error(self):
        response = create_error(
            None,
            -32700,
            "Parse error",
        )

        validate_response(response)

        with self.assertRaises(ResponseValidationError):
            extract_response_result(
                response,
                expected_id=1,
            )

    def test_response_with_request_fields(self):
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "ping",
            "result": {},
        }

        with self.assertRaises(ResponseValidationError):
            validate_response(response)

    def test_tool_execution_error_is_preserved(self):
        result = {
            "content": [
                {
                    "type": "text",
                    "text": "Tool execution failed",
                }
            ],
            "isError": True,
        }

        response = create_response(1, result)

        extracted = extract_response_result(
            response,
            expected_id=1,
        )

        self.assertEqual(extracted, result)
        self.assertTrue(extracted["isError"])

    def test_error_without_id(self):
        response = {
            "jsonrpc": "2.0",
            "error": {
                "code": -32700,
                "message": "Parse error",
            },
        }

        validate_response(response)

        with self.assertRaises(ResponseValidationError):
            extract_response_result(
                response,
                expected_id=1,
            )


if __name__ == "__main__":
    unittest.main()
