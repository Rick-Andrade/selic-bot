
"""Portable subprocess manager for MCP servers."""

import logging
import subprocess

from selicbot.mcp.transport import StdioTransport

from selicbot.mcp.exceptions import (
    ProcessStartError,
    ProcessStopError,
    ProcessNotRunningError,
    ProcessAlreadyRunningError,
)


logger = logging.getLogger(__name__)


class ProcessManager:
    """Manage an MCP server subprocess."""

    def __init__(
        self,
        command: list[str],
        shutdown_timeout: float = 3.0,
    ):
        if (
            not isinstance(command, list)
            or not command
            or not all(
                isinstance(arg, str) and arg
                for arg in command
            )
        ):
            raise ValueError("Invalid process command")

        if not shutdown_timeout > 0:
            raise ValueError(
                "Shutdown timeout must be positive"
            )

        self._command = list(command)
        self._shutdown_timeout = shutdown_timeout

        self._process: subprocess.Popen | None = None
        self._transport: StdioTransport | None = None
        self._returncode: int | None = None

    @property
    def pid(self) -> int | None:
        """Return the subprocess PID."""

        if self._process is None:
            return None

        return self._process.pid

    @property
    def returncode(self) -> int | None:
        """Return the subprocess exit code."""

        if self._process is not None:
            return self._process.poll()

        return self._returncode

    def is_running(self) -> bool:
        """Check whether the subprocess is running."""

        return (
            self._process is not None
            and self._process.poll() is None
        )

    def start(self) -> None:
        """Start the MCP server subprocess."""

        if self.is_running():
            raise ProcessAlreadyRunningError(
                "Process is already running"
            )

        if self._process is not None:
            self.stop()

        self._returncode = None

        try:
            self._process = subprocess.Popen(
                self._command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=None,
                bufsize=-1,
                shell=False,
            )

        except OSError as error:
            raise ProcessStartError(
                f"Unable to start process: {error}"
            ) from error

        try:
            self._transport = StdioTransport(
                input_stream=self._process.stdout,
                output_stream=self._process.stdin,
            )

        except Exception:
            self.stop()
            raise

        logger.debug(
            "Process started with PID %s",
            self.pid,
        )

    def get_transport(self) -> StdioTransport:
        """Return the subprocess communication transport."""

        if (
            not self.is_running()
            or self._transport is None
        ):
            raise ProcessNotRunningError(
                "Process is not running"
            )

        return self._transport

    def stop(self) -> None:
        """Stop the subprocess and release its resources."""

        process = self._process

        if process is None:
            return

        try:
            # Closing stdin signals EOF to the server.
            if (
                process.stdin is not None
                and not process.stdin.closed
            ):
                try:
                    process.stdin.close()
                except OSError:
                    pass

            try:
                process.wait(
                    timeout=self._shutdown_timeout
                )

            except subprocess.TimeoutExpired:
                logger.warning(
                    "Graceful shutdown timed out"
                )

                process.terminate()

                try:
                    process.wait(
                        timeout=self._shutdown_timeout
                    )

                except subprocess.TimeoutExpired:
                    logger.warning(
                        "Forcing process termination"
                    )

                    process.kill()

                    process.wait(
                        timeout=self._shutdown_timeout
                    )

        except (
            OSError,
            subprocess.TimeoutExpired,
        ) as error:
            raise ProcessStopError(
                "Unable to stop subprocess"
            ) from error

        finally:
            if process.poll() is not None:
                self._returncode = process.returncode

                for stream in (
                    process.stdin,
                    process.stdout,
                ):
                    if stream is not None:
                        try:
                            stream.close()
                        except OSError:
                            pass

                self._transport = None
                self._process = None

                logger.debug(
                    "Process stopped with code %s",
                    self._returncode,
                )

    def __enter__(self):
        self.start()
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.stop()
        return False
