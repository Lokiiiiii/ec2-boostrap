"""Tests for SSH utilities with retry logic."""

from unittest.mock import Mock, patch
import subprocess

import pytest

from ec2_bootstrap.ssh_utils import (
    wait_for_ssh,
    run_ssh_with_retry,
    check_ssh_connection,
    SSHConnectionError,
)


class TestWaitForSSH:
    """Test SSH availability waiting."""

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_ssh_available_immediately(self, mock_run):
        """Test when SSH is available on first try."""
        mock_run.return_value = Mock(returncode=0, stdout="SSH_OK")

        result = wait_for_ssh("test-host", timeout=60)

        assert result is True
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    @patch("ec2_bootstrap.ssh_utils.time.sleep")
    def test_ssh_available_after_retry(self, mock_sleep, mock_run):
        """Test when SSH becomes available after retries."""
        # First call fails, second succeeds
        mock_run.side_effect = [
            Mock(returncode=255, stdout=""),
            Mock(returncode=0, stdout="SSH_OK"),
        ]

        result = wait_for_ssh("test-host", timeout=60, check_interval=5)

        assert result is True
        assert mock_run.call_count == 2
        mock_sleep.assert_called_once_with(5)

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    @patch("ec2_bootstrap.ssh_utils.time.sleep")
    def test_ssh_timeout(self, mock_sleep, mock_run):
        """Test timeout when SSH never becomes available."""
        mock_run.return_value = Mock(returncode=255, stdout="")

        with pytest.raises(SSHConnectionError, match="SSH not available"):
            wait_for_ssh("test-host", timeout=10, check_interval=5)

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_ssh_exception_handling(self, mock_run):
        """Test handling of subprocess exceptions."""
        mock_run.side_effect = subprocess.TimeoutExpired("ssh", 10)

        with pytest.raises(SSHConnectionError):
            wait_for_ssh("test-host", timeout=10, check_interval=5)


class TestRunSSHWithRetry:
    """Test SSH command execution with retry."""

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_command_success_first_try(self, mock_run):
        """Test successful command on first attempt."""
        mock_run.return_value = Mock(returncode=0, stdout="output", stderr="")

        returncode, stdout, stderr = run_ssh_with_retry("test-host", "echo test")

        assert returncode == 0
        assert stdout == "output"
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    @patch("ec2_bootstrap.ssh_utils.wait_for_ssh")
    @patch("ec2_bootstrap.ssh_utils.time.sleep")
    def test_command_retry_on_timeout(self, mock_sleep, mock_wait, mock_run):
        """Test retry on command timeout."""
        # First call times out, second succeeds
        mock_run.side_effect = [
            subprocess.TimeoutExpired("ssh", 300),
            Mock(returncode=0, stdout="output", stderr=""),
        ]

        returncode, stdout, stderr = run_ssh_with_retry(
            "test-host", "echo test", max_retries=3, retry_delay=10
        )

        assert returncode == 0
        assert mock_run.call_count == 2
        mock_wait.assert_called_once()
        mock_sleep.assert_called_once_with(10)

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    @patch("ec2_bootstrap.ssh_utils.wait_for_ssh")
    @patch("ec2_bootstrap.ssh_utils.time.sleep")
    def test_command_max_retries_exceeded(self, mock_sleep, mock_wait, mock_run):
        """Test failure after max retries."""
        mock_run.side_effect = subprocess.TimeoutExpired("ssh", 300)

        with pytest.raises(SSHConnectionError, match="failed after 3 attempts"):
            run_ssh_with_retry("test-host", "echo test", max_retries=3, retry_delay=1)

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_command_non_connection_error(self, mock_run):
        """Test that non-connection errors don't retry."""
        mock_run.side_effect = ValueError("Some other error")

        with pytest.raises(ValueError):
            run_ssh_with_retry("test-host", "echo test", max_retries=3)

        # Should not retry on non-connection errors
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_command_returns_error_code(self, mock_run):
        """Test command that returns non-zero exit code."""
        mock_run.return_value = Mock(returncode=1, stdout="", stderr="error")

        returncode, stdout, stderr = run_ssh_with_retry("test-host", "false")

        assert returncode == 1
        assert stderr == "error"


class TestCheckSSHConnection:
    """Test SSH connection checking."""

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_connection_alive(self, mock_run):
        """Test checking alive connection."""
        mock_run.return_value = Mock(returncode=0)

        result = check_ssh_connection("test-host")

        assert result is True

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_connection_dead(self, mock_run):
        """Test checking dead connection."""
        mock_run.return_value = Mock(returncode=255)

        result = check_ssh_connection("test-host")

        assert result is False

    @patch("ec2_bootstrap.ssh_utils.subprocess.run")
    def test_connection_exception(self, mock_run):
        """Test exception handling in connection check."""
        mock_run.side_effect = Exception("Connection error")

        result = check_ssh_connection("test-host")

        assert result is False
