"""
SSH utilities with retry logic for resilient connections.
"""

import subprocess
import time
from typing import Optional, Tuple


class SSHConnectionError(Exception):
    """Raised when SSH connection fails after retries."""

    pass


def wait_for_ssh(hostname: str, timeout: int = 300, check_interval: int = 5) -> bool:
    """
    Wait for SSH to become available on the instance.

    Args:
        hostname: SSH hostname
        timeout: Maximum time to wait in seconds
        check_interval: Time between checks in seconds

    Returns:
        True if SSH is available, False if timeout

    Raises:
        SSHConnectionError: If SSH doesn't become available within timeout
    """
    start_time = time.time()
    attempts = 0

    while time.time() - start_time < timeout:
        attempts += 1
        try:
            result = subprocess.run(
                ["ssh", "-o", "ConnectTimeout=5", hostname, "echo 'SSH_OK'"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0 and "SSH_OK" in result.stdout:
                if attempts > 1:
                    print(f"✓ SSH connection established after {attempts} attempts")
                return True
        except (subprocess.TimeoutExpired, Exception):
            pass

        if attempts == 1:
            print(f"Waiting for SSH to be available on {hostname}...")
        time.sleep(check_interval)

    raise SSHConnectionError(f"SSH not available after {timeout}s")


def run_ssh_with_retry(
    hostname: str,
    command: str,
    max_retries: int = 3,
    retry_delay: int = 30,
    timeout: int = 300,
) -> Tuple[int, str, str]:
    """
    Run SSH command with automatic retry on connection failures.

    Args:
        hostname: SSH hostname
        command: Command to execute
        max_retries: Maximum number of retry attempts
        retry_delay: Delay between retries in seconds
        timeout: Command timeout in seconds

    Returns:
        Tuple of (returncode, stdout, stderr)

    Raises:
        SSHConnectionError: If all retries fail
    """
    last_error = None

    for attempt in range(max_retries):
        try:
            # First ensure SSH is available
            if attempt > 0:
                print(f"  Retry attempt {attempt + 1}/{max_retries}...")
                wait_for_ssh(hostname, timeout=60)

            # Run the command
            result = subprocess.run(
                ["ssh", hostname, command],
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            # Success - return result
            return result.returncode, result.stdout, result.stderr

        except subprocess.TimeoutExpired as e:
            last_error = f"Command timed out after {timeout}s"
            if attempt < max_retries - 1:
                print(f"  Command timeout, retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            continue

        except Exception as e:
            last_error = str(e)
            # Check if it's a connection error
            if "Connection refused" in str(e) or "Connection closed" in str(e):
                if attempt < max_retries - 1:
                    print(f"  Connection lost, retrying in {retry_delay}s...")
                    time.sleep(retry_delay)
                continue
            else:
                # Non-connection error, don't retry
                raise

    # All retries exhausted
    raise SSHConnectionError(f"SSH command failed after {max_retries} attempts: {last_error}")


def check_ssh_connection(hostname: str) -> bool:
    """
    Quick check if SSH connection is alive.

    Args:
        hostname: SSH hostname

    Returns:
        True if connection is alive, False otherwise
    """
    try:
        result = subprocess.run(
            ["ssh", "-o", "ConnectTimeout=5", hostname, "echo 'OK'"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.returncode == 0
    except Exception:
        return False
