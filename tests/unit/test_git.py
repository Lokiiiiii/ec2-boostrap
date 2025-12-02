"""Tests for git configuration management."""

from unittest.mock import Mock, patch

from ec2_bootstrap.repos.git import copy_git_config


class TestGitConfig:
    """Test git configuration copying."""

    @patch("ec2_bootstrap.repos.git.subprocess.run")
    @patch("ec2_bootstrap.repos.git.os.path.exists")
    def test_copy_git_config_success(self, mock_exists, mock_run):
        """Test successful git config copying."""
        mock_exists.return_value = True
        mock_run.return_value = Mock(returncode=0)

        git_config = {
            "copy_config": True,
            "config_files": [".gitconfig"],
            "user": "ubuntu",
        }

        results = copy_git_config("test-host", git_config)

        assert len(results) == 1
        assert results[0] == ("Copy .gitconfig", True)
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.repos.git.subprocess.run")
    @patch("ec2_bootstrap.repos.git.os.path.exists")
    def test_copy_git_config_multiple_files(self, mock_exists, mock_run):
        """Test copying multiple git config files."""
        mock_exists.return_value = True
        mock_run.return_value = Mock(returncode=0)

        git_config = {
            "copy_config": True,
            "config_files": [".gitconfig", ".gitignore_global"],
            "user": "ubuntu",
        }

        results = copy_git_config("test-host", git_config)

        assert len(results) == 2
        assert results[0] == ("Copy .gitconfig", True)
        assert results[1] == ("Copy .gitignore_global", True)
        assert mock_run.call_count == 2

    @patch("ec2_bootstrap.repos.git.os.path.exists")
    def test_copy_git_config_file_not_found(self, mock_exists):
        """Test handling of missing local git config file."""
        mock_exists.return_value = False

        git_config = {
            "copy_config": True,
            "config_files": [".gitconfig"],
            "user": "ubuntu",
        }

        results = copy_git_config("test-host", git_config)

        assert results == []

    @patch("ec2_bootstrap.repos.git.subprocess.run")
    @patch("ec2_bootstrap.repos.git.os.path.exists")
    def test_copy_git_config_failure(self, mock_exists, mock_run):
        """Test failed git config copying."""
        mock_exists.return_value = True
        mock_run.return_value = Mock(returncode=1, stderr="scp failed")

        git_config = {
            "copy_config": True,
            "config_files": [".gitconfig"],
            "user": "ubuntu",
        }

        results = copy_git_config("test-host", git_config)

        assert len(results) == 1
        assert results[0] == ("Copy .gitconfig", False)

    def test_copy_git_config_disabled(self):
        """Test git config copying when disabled."""
        git_config = {"copy_config": False}

        results = copy_git_config("test-host", git_config)

        assert results == []

    @patch("ec2_bootstrap.repos.git.subprocess.run")
    @patch("ec2_bootstrap.repos.git.os.path.exists")
    def test_copy_git_config_default_files(self, mock_exists, mock_run):
        """Test git config copying with default config files."""
        mock_exists.return_value = True
        mock_run.return_value = Mock(returncode=0)

        git_config = {"copy_config": True, "user": "ubuntu"}

        results = copy_git_config("test-host", git_config)

        assert len(results) == 1
        assert results[0] == ("Copy .gitconfig", True)

    @patch("ec2_bootstrap.repos.git.subprocess.run")
    @patch("ec2_bootstrap.repos.git.os.path.exists")
    def test_copy_git_config_partial_success(self, mock_exists, mock_run):
        """Test git config copying with partial success."""

        def exists_side_effect(path):
            return ".gitconfig" in path

        mock_exists.side_effect = exists_side_effect
        mock_run.return_value = Mock(returncode=0)

        git_config = {
            "copy_config": True,
            "config_files": [".gitconfig", ".gitignore_global"],
            "user": "ubuntu",
        }

        results = copy_git_config("test-host", git_config)

        assert len(results) == 1
        assert results[0] == ("Copy .gitconfig", True)
        assert mock_run.call_count == 1
