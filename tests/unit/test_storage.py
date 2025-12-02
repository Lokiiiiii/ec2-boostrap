"""Tests for storage configuration."""

from unittest.mock import Mock, patch

from ec2_bootstrap.ec2.storage import setup_nvme_storage


class TestStorageSetup:
    """Test NVMe storage configuration."""

    @patch("ec2_bootstrap.ec2.storage.subprocess.run")
    def test_setup_nvme_storage_success(self, mock_run):
        """Test successful NVMe storage setup."""
        mock_run.return_value = Mock(returncode=0)

        instance_config = {
            "storage": {
                "docker_root": "/opt/dlami/nvme/docker",
                "huggingface_cache": "/opt/dlami/nvme/huggingface",
                "docker_daemon_config_path": "/etc/docker/daemon.json",
                "environment_variables": {
                    "HF_HOME": "/opt/dlami/nvme/huggingface",
                    "HUGGINGFACE_HUB_CACHE": "/opt/dlami/nvme/huggingface",
                },
            },
            "ssh": {"user": "ubuntu"},
        }

        result = setup_nvme_storage("test-host", instance_config)

        assert result is True
        mock_run.assert_called_once()

        # Check that the script contains expected paths
        call_args = mock_run.call_args
        # subprocess.run is called with ['ssh', hostname, script]
        script = call_args[0][0][2] if isinstance(call_args[0][0], list) else call_args[0][2]
        assert "/opt/dlami/nvme/docker" in script
        assert "/opt/dlami/nvme/huggingface" in script
        assert "HF_HOME" in script
        assert "ubuntu:ubuntu" in script

    @patch("ec2_bootstrap.ec2.storage.subprocess.run")
    def test_setup_nvme_storage_custom_paths(self, mock_run):
        """Test NVMe storage setup with custom paths."""
        mock_run.return_value = Mock(returncode=0)

        instance_config = {
            "storage": {
                "docker_root": "/custom/docker",
                "huggingface_cache": "/custom/hf",
                "docker_daemon_config_path": "/custom/daemon.json",
                "environment_variables": {
                    "HF_HOME": "/custom/hf",
                },
            },
            "ssh": {"user": "ec2-user"},
        }

        result = setup_nvme_storage("test-host", instance_config)

        assert result is True

        # Check that custom paths are used
        call_args = mock_run.call_args
        script = call_args[0][0][2] if isinstance(call_args[0][0], list) else call_args[0][2]
        assert "/custom/docker" in script
        assert "/custom/hf" in script
        assert "/custom/daemon.json" in script
        assert "ec2-user:ec2-user" in script

    @patch("ec2_bootstrap.ec2.storage.subprocess.run")
    def test_setup_nvme_storage_failure(self, mock_run):
        """Test handling of storage setup failure."""
        mock_run.return_value = Mock(returncode=1, stderr="error message")

        instance_config = {
            "storage": {
                "docker_root": "/opt/dlami/nvme/docker",
                "huggingface_cache": "/opt/dlami/nvme/huggingface",
            },
            "ssh": {"user": "ubuntu"},
        }

        result = setup_nvme_storage("test-host", instance_config)

        assert result is False

    @patch("ec2_bootstrap.ec2.storage.subprocess.run")
    def test_setup_nvme_storage_with_defaults(self, mock_run):
        """Test storage setup uses defaults when config missing."""
        mock_run.return_value = Mock(returncode=0)

        instance_config = {"storage": {}, "ssh": {}}

        result = setup_nvme_storage("test-host", instance_config)

        assert result is True

        # Check that defaults are used
        call_args = mock_run.call_args
        script = call_args[0][0][2] if isinstance(call_args[0][0], list) else call_args[0][2]
        assert "/opt/dlami/nvme/docker" in script
        assert "/opt/dlami/nvme/huggingface" in script
