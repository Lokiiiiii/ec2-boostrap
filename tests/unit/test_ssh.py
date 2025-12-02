"""Tests for SSH key management."""

from unittest.mock import Mock, patch

from ec2_bootstrap.ssh.keys import copy_ssh_keys


class TestSSHKeyManagement:
    """Test SSH key copying and configuration."""

    @patch("ec2_bootstrap.ssh.keys.subprocess.run")
    @patch("ec2_bootstrap.ssh.keys.Path.exists")
    def test_copy_ssh_keys_success(self, mock_exists, mock_run):
        """Test successful SSH key copying."""
        mock_exists.return_value = True
        mock_run.return_value = Mock(returncode=0)

        ssh_config = {
            "keys_to_copy": ["id_rsa", "id_ed25519"],
            "github_config": {
                "hostname": "github.com",
                "user": "git",
                "strict_host_key_checking": False,
            },
        }

        result = copy_ssh_keys("test-host", ssh_config)

        assert result is True
        # Should have calls for mkdir, scp (2 keys x 2 files), chmod, and ssh config
        assert mock_run.call_count >= 4

    @patch("ec2_bootstrap.ssh.keys.subprocess.run")
    @patch("ec2_bootstrap.ssh.keys.Path.exists")
    def test_copy_ssh_keys_no_keys_found(self, mock_exists, mock_run):
        """Test when no SSH keys are found."""
        mock_exists.return_value = False

        ssh_config = {
            "keys_to_copy": ["id_rsa", "id_ed25519"],
            "github_config": {"hostname": "github.com"},
        }

        result = copy_ssh_keys("test-host", ssh_config)

        assert result is False

    @patch("ec2_bootstrap.ssh.keys.subprocess.run")
    @patch("ec2_bootstrap.ssh.keys.Path.exists")
    def test_copy_ssh_keys_custom_github_config(self, mock_exists, mock_run):
        """Test SSH key copying with custom GitHub config."""
        mock_exists.return_value = True
        mock_run.return_value = Mock(returncode=0)

        ssh_config = {
            "keys_to_copy": ["id_rsa"],
            "github_config": {
                "hostname": "github.enterprise.com",
                "user": "git",
                "strict_host_key_checking": True,
            },
        }

        result = copy_ssh_keys("test-host", ssh_config)

        assert result is True

        # Check that custom hostname is used in SSH config
        calls = mock_run.call_args_list
        ssh_config_call = [c for c in calls if "cat >> ~/.ssh/config" in str(c)]
        assert len(ssh_config_call) > 0
        assert "github.enterprise.com" in str(ssh_config_call[0])

    @patch("ec2_bootstrap.ssh.keys.subprocess.run")
    @patch("ec2_bootstrap.ssh.keys.Path.exists")
    def test_copy_ssh_keys_partial_failure(self, mock_exists, mock_run):
        """Test when some key copies fail."""
        mock_exists.return_value = True
        mock_run.side_effect = [
            Mock(returncode=0),  # mkdir
            Mock(returncode=1),  # first scp fails
            Mock(returncode=0),  # second scp succeeds
            Mock(returncode=0),  # chmod
            Mock(returncode=0),  # ssh config
        ]

        ssh_config = {
            "keys_to_copy": ["id_rsa"],
            "github_config": {"hostname": "github.com", "user": "git"},
        }

        result = copy_ssh_keys("test-host", ssh_config)

        # Should still return True as long as SSH config is set up
        assert result is True
