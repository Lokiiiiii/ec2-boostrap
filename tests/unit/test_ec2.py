"""Tests for EC2 operations."""

from unittest.mock import Mock, mock_open, patch

import pytest

from ec2_bootstrap.ec2.instance import get_latest_ami, update_ssh_config


class TestAMIDiscovery:
    """Test AMI discovery operations."""

    def test_get_latest_ami_success(self):
        """Test successful AMI discovery."""
        mock_client = Mock()
        mock_client.describe_images.return_value = {
            "Images": [
                {
                    "ImageId": "ami-old",
                    "Name": "Old AMI",
                    "CreationDate": "2023-01-01T00:00:00.000Z",
                },
                {
                    "ImageId": "ami-new",
                    "Name": "New AMI",
                    "CreationDate": "2024-01-01T00:00:00.000Z",
                },
            ]
        }

        ami_config = {
            "name_filter": "Deep Learning*",
            "owner": "amazon",
            "architecture": "x86_64",
        }

        ami_id = get_latest_ami(mock_client, ami_config)

        assert ami_id == "ami-new"
        mock_client.describe_images.assert_called_once()


class TestSSHConfig:
    """Test SSH configuration management."""

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch("builtins.open", new_callable=mock_open, read_data="")
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_new_entry(self, mock_chmod, mock_file, mock_exists):
        """Test adding new SSH config entry."""
        mock_exists.return_value = False

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ubuntu",
        }

        update_ssh_config("test-host", "1.2.3.4", "test-key", ssh_config)

        mock_file.assert_called()
        written_content = "".join(call.args[0] for call in mock_file().write.call_args_list)
        assert "Host test-host" in written_content
        assert "HostName 1.2.3.4" in written_content
        assert "User ubuntu" in written_content

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch(
        "builtins.open", new_callable=mock_open, read_data="Host old-host\n    HostName 5.6.7.8\n"
    )
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_existing_file(self, mock_chmod, mock_file, mock_exists):
        """Test updating SSH config with existing entries."""
        mock_exists.return_value = True

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ec2-user",
        }

        update_ssh_config("new-host", "1.2.3.4", "new-key", ssh_config)

        mock_file.assert_called()
        written_content = "".join(call.args[0] for call in mock_file().write.call_args_list)
        assert "Host new-host" in written_content
        assert "User ec2-user" in written_content

    def test_get_latest_ami_no_images(self):
        """Test AMI discovery when no images found."""
        import sys

        mock_client = Mock()
        mock_client.describe_images.return_value = {"Images": []}

        ami_config = {
            "name_filter": "Deep Learning*",
            "owner": "amazon",
            "architecture": "x86_64",
        }

        with pytest.raises(SystemExit):
            get_latest_ami(mock_client, ami_config)

    def test_get_latest_ami_multiple_images(self):
        """Test AMI discovery with multiple images."""
        mock_client = Mock()
        mock_client.describe_images.return_value = {
            "Images": [
                {
                    "ImageId": "ami-old1",
                    "Name": "Old AMI 1",
                    "CreationDate": "2023-01-01T00:00:00.000Z",
                },
                {
                    "ImageId": "ami-old2",
                    "Name": "Old AMI 2",
                    "CreationDate": "2023-06-01T00:00:00.000Z",
                },
                {
                    "ImageId": "ami-new",
                    "Name": "New AMI",
                    "CreationDate": "2024-01-01T00:00:00.000Z",
                },
            ]
        }

        ami_config = {
            "name_filter": "Deep Learning*",
            "owner": "amazon",
            "architecture": "x86_64",
        }

        ami_id = get_latest_ami(mock_client, ami_config)

        assert ami_id == "ami-new"


class TestSSHConfigAdvanced:
    """Test advanced SSH configuration scenarios."""

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch("builtins.open", new_callable=mock_open)
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_replace_existing(self, mock_chmod, mock_file, mock_exists):
        """Test updating SSH config when host already exists."""
        mock_exists.return_value = True
        existing_config = """Host test-host
    HostName 1.2.3.4
    User ubuntu

Host other-host
    HostName 5.6.7.8
"""
        mock_file.return_value.read.return_value = existing_config

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ubuntu",
        }

        update_ssh_config("test-host", "9.10.11.12", "new-key", ssh_config)

        # Should have been called to write
        assert mock_file().write.called

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch("builtins.open", new_callable=mock_open, read_data="")
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_custom_user(self, mock_chmod, mock_file, mock_exists):
        """Test SSH config with custom user."""
        mock_exists.return_value = False

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ec2-user",
        }

        update_ssh_config("test-host", "1.2.3.4", "test-key", ssh_config)

        written_content = "".join(call.args[0] for call in mock_file().write.call_args_list)
        assert "User ec2-user" in written_content
