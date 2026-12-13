
"""Tests for MCP subprocess management."""

import subprocess
import sys
import unittest

from unittest.mock import patch

from selicbot.mcp.process_manager import ProcessManager

from selicbot.mcp.exceptions import (
    ProcessStartError,
    ProcessNotRunningError,
    ProcessAlreadyRunningError,
)

from selicbot.mcp.transport import StdioTransport


ECHO_CODE = (
    "import sys\n"
    "for line in sys.stdin:\n"
    "    print(line.rstrip('\\n'), flush=True)\n"
)


class TestProcessManager(unittest.TestCase):

    def setUp(self):
        self.manager = ProcessManager(
            command=[
                sys.executable,
                "-u",
                "-c",
                ECHO_CODE,
            ],
            shutdown_timeout=1.0,
        )

        self.addCleanup(self.manager.stop)

    def test_initial_state(self):
        self.assertFalse(
            self.manager.is_running()
        )

        self.assertIsNone(self.manager.pid)

        self.assertIsNone(
            self.manager.returncode
        )

    def test_start_process(self):
        self.manager.start()

        self.assertTrue(
            self.manager.is_running()
        )

        self.assertIsInstance(
            self.manager.pid,
            int,
        )

    def test_stop_process(self):
        self.manager.start()
        self.manager.stop()

        self.assertFalse(
            self.manager.is_running()
        )

        self.assertIsNone(self.manager.pid)

    def test_graceful_shutdown_returncode(self):
        self.manager.start()
        self.manager.stop()

        self.assertEqual(
            self.manager.returncode,
            0,
        )

    def test_stop_without_start(self):
        self.manager.stop()

        self.assertFalse(
            self.manager.is_running()
        )

    def test_stop_twice(self):
        self.manager.start()

        self.manager.stop()
        self.manager.stop()

        self.assertFalse(
            self.manager.is_running()
        )

    def test_start_twice(self):
        self.manager.start()

        with self.assertRaises(
            ProcessAlreadyRunningError
        ):
            self.manager.start()

    def test_transport_before_start(self):
        with self.assertRaises(
            ProcessNotRunningError
        ):
            self.manager.get_transport()

    def test_transport_after_start(self):
        self.manager.start()

        transport = self.manager.get_transport()

        self.assertIsInstance(
            transport,
            StdioTransport,
        )

    def test_transport_after_stop(self):
        self.manager.start()
        self.manager.stop()

        with self.assertRaises(
            ProcessNotRunningError
        ):
            self.manager.get_transport()

    def test_context_manager(self):
        with self.manager as manager:
            self.assertTrue(
                manager.is_running()
            )

        self.assertFalse(
            self.manager.is_running()
        )

    def test_context_manager_exception(self):
        with self.assertRaises(RuntimeError):

            with self.manager:
                raise RuntimeError(
                    "Simulated client failure"
                )

        self.assertFalse(
            self.manager.is_running()
        )

    def test_restart_process(self):
        self.manager.start()
        self.manager.stop()

        self.manager.start()

        self.assertTrue(
            self.manager.is_running()
        )

    def test_invalid_command(self):
        for command in ([], None, "", [123]):
            with self.subTest(command=command):
                with self.assertRaises(ValueError):
                    ProcessManager(command)

    def test_invalid_shutdown_timeout(self):
        with self.assertRaises(ValueError):
            ProcessManager(
                [sys.executable],
                shutdown_timeout=0,
            )

    def test_process_start_failure(self):
        with patch("subprocess.Popen") as mock_popen:

            mock_popen.side_effect = (
                FileNotFoundError("Invalid executable")
            )

            with self.assertRaises(ProcessStartError):
                self.manager.start()

            self.assertFalse(
                self.manager.is_running()
            )

    def test_command_is_copied(self):
        command = [sys.executable, "--version"]

        manager = ProcessManager(command)

        command.clear()

        self.assertEqual(
            manager._command,
            [sys.executable, "--version"],
        )

    def test_unexpected_process_exit(self):
        manager = ProcessManager([
            sys.executable,
            "-c",
            "raise SystemExit(7)",
        ])

        self.addCleanup(manager.stop)

        manager.start()

        manager._process.wait(timeout=3)

        self.assertFalse(
            manager.is_running()
        )

        self.assertEqual(
            manager.returncode,
            7,
        )

    def test_transport_pipe_configuration(self):
        self.manager.start()

        process = self.manager._process
        transport = self.manager.get_transport()

        self.assertIs(
            transport._input,
            process.stdout,
        )

        self.assertIs(
            transport._output,
            process.stdin,
        )

    def test_terminate_after_timeout(self):
        with patch("subprocess.Popen") as mock_popen:

            process = mock_popen.return_value

            process.poll.return_value = None
            process.returncode = None

            process.stdin.closed = False
            process.stdout.closed = False

            def simulate_wait(timeout=None):
                if process.terminate.called:
                    process.returncode = -15
                    process.poll.return_value = -15
                    return -15

                raise subprocess.TimeoutExpired(
                    cmd="test",
                    timeout=timeout,
                )

            process.wait.side_effect = simulate_wait

            self.manager.start()
            self.manager.stop()

            process.terminate.assert_called_once()
            process.kill.assert_not_called()

            self.assertFalse(
                self.manager.is_running()
            )

            self.assertIsNone(
                self.manager.pid
            )

            self.assertEqual(
                self.manager.returncode,
                -15,
            )

            self.assertEqual(
                process.wait.call_count,
                2,
            )

    def test_kill_after_terminate_timeout(self):
        with patch("subprocess.Popen") as mock_popen:

            process = mock_popen.return_value

            process.poll.return_value = None
            process.returncode = None

            process.stdin.closed = False
            process.stdout.closed = False

            def simulate_wait(timeout=None):
                if process.kill.called:
                    process.returncode = -9
                    process.poll.return_value = -9
                    return -9

                raise subprocess.TimeoutExpired(
                    cmd="test",
                    timeout=timeout,
                )

            process.wait.side_effect = simulate_wait

            self.manager.start()
            self.manager.stop()

            process.terminate.assert_called_once()
            process.kill.assert_called_once()

            self.assertFalse(
                self.manager.is_running()
            )

            self.assertIsNone(
                self.manager.pid
            )

            self.assertEqual(
                self.manager.returncode,
                -9,
            )

            self.assertEqual(
                process.wait.call_count,
                3,
            )


if __name__ == "__main__":
    unittest.main()
