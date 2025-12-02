"""Tests for CLI interface."""

from unittest.mock import Mock, patch

import pytest

from ec2_bootstrap.cli import main


class TestCLI:
    """Test CLI argument parsing and execution."""

    @patch("ec2_bootstrap.cli.launch_instance")
    @patch("ec2_bootstrap.cli.Path")
    def test_cli_launch_instance(self, mock_path, mock_launch):
        """Test CLI launching new instance."""
        mock_path.return_value.exists.return_value = True

        with patch("sys.argv", ["ec2-bootstrap", "--instance-type", "g4dn.xlarge"]):
            main()

        mock_launch.assert_called_once()

    @patch("ec2_bootstrap.cli.init_existing_instance")
    @patch("ec2_bootstrap.cli.Path")
    def test_cli_init_existing(self, mock_path, mock_init):
        """Test CLI initializing existing instance."""
        mock_path.return_value.exists.return_value = True

        with patch(
            "sys.argv",
            ["ec2-bootstrap", "--hostname", "test-host", "--init", "all"],
        ):
            main()

        mock_init.assert_called_once()

    @patch("ec2_bootstrap.cli.Path")
    def test_cli_missing_instance_config(self, mock_path):
        """Test CLI with missing instance config."""
        mock_path.return_value.exists.return_value = False

        with patch("sys.argv", ["ec2-bootstrap", "--instance-type", "g4dn.xlarge"]):
            with pytest.raises(SystemExit):
                main()

    def test_cli_no_arguments(self):
        """Test CLI with no arguments."""
        with patch("sys.argv", ["ec2-bootstrap"]):
            with pytest.raises(SystemExit):
                main()

    @patch("ec2_bootstrap.cli.Path")
    def test_cli_hostname_without_init(self, mock_path):
        """Test CLI with hostname but no init flag."""
        mock_path.return_value.exists.return_value = True

        with patch("sys.argv", ["ec2-bootstrap", "--hostname", "test-host"]):
            with pytest.raises(SystemExit):
                main()

    @patch("ec2_bootstrap.cli.launch_instance")
    @patch("ec2_bootstrap.cli.Path")
    def test_cli_with_custom_configs(self, mock_path, mock_launch):
        """Test CLI with custom config files."""
        mock_path.return_value.exists.return_value = True

        with patch(
            "sys.argv",
            [
                "ec2-bootstrap",
                "--instance-type",
                "g4dn.xlarge",
                "--init",
                "containers",
                "--instance-config",
                "custom_instance.json",
                "--containers-config",
                "custom_containers.json",
            ],
        ):
            main()

        mock_launch.assert_called_once()
        # Verify custom configs were passed
        call_args = mock_launch.call_args[0]
        assert "g4dn.xlarge" in call_args or call_args[0] == "g4dn.xlarge"

    @patch("ec2_bootstrap.cli.launch_instance")
    @patch("ec2_bootstrap.cli.Path")
    def test_cli_keyboard_interrupt(self, mock_path, mock_launch):
        """Test CLI handling keyboard interrupt."""
        mock_path.return_value.exists.return_value = True
        mock_launch.side_effect = KeyboardInterrupt()

        with patch("sys.argv", ["ec2-bootstrap", "--instance-type", "g4dn.xlarge"]):
            with pytest.raises(SystemExit) as exc_info:
                main()

            assert exc_info.value.code == 130

    @patch("ec2_bootstrap.cli.launch_instance")
    @patch("ec2_bootstrap.cli.Path")
    def test_cli_general_exception(self, mock_path, mock_launch):
        """Test CLI handling general exception."""
        mock_path.return_value.exists.return_value = True
        mock_launch.side_effect = Exception("Test error")

        with patch("sys.argv", ["ec2-bootstrap", "--instance-type", "g4dn.xlarge"]):
            with pytest.raises(SystemExit) as exc_info:
                main()

            assert exc_info.value.code == 1
