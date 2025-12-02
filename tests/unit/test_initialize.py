"""Tests for initialization orchestration."""

import threading
from unittest.mock import Mock, patch

from ec2_bootstrap.initialize import (
    init_existing_instance,
    initialize_containers,
    initialize_models,
    initialize_repos,
    install_packages,
    run_ssh_command,
)


class TestSSHCommand:
    """Test SSH command execution."""

    @patch("ec2_bootstrap.initialize.subprocess.run")
    def test_run_ssh_command_success(self, mock_run):
        """Test successful SSH command execution."""
        mock_run.return_value = Mock(returncode=0)
        lock = threading.Lock()

        result = run_ssh_command("test-host", "echo test", "Test command", lock)

        assert result == ("Test command", True)
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.initialize.subprocess.run")
    def test_run_ssh_command_failure(self, mock_run):
        """Test failed SSH command execution."""
        mock_run.return_value = Mock(returncode=1, stderr="error message")
        lock = threading.Lock()

        result = run_ssh_command("test-host", "bad command", "Bad command", lock)

        assert result == ("Bad command", False)


class TestInitializeContainers:
    """Test container initialization."""

    @patch("ec2_bootstrap.initialize.concurrent.futures.as_completed")
    @patch("ec2_bootstrap.initialize.get_container_tags")
    @patch("ec2_bootstrap.initialize.load_containers_config")
    @patch("ec2_bootstrap.initialize.concurrent.futures.ThreadPoolExecutor")
    def test_initialize_containers_success(
        self, mock_executor, mock_load, mock_get_tags, mock_as_completed
    ):
        """Test successful container initialization."""
        mock_load.return_value = {
            "containers": [
                {
                    "repository": "test/repo",
                    "tag_regex": "^v\\d+",
                    "registry": "docker.io",
                    "count": 1,
                }
            ],
            "registries": {},
        }
        mock_get_tags.return_value = ["v1.0.0"]

        # Mock executor and futures
        mock_future = Mock()
        mock_future.result.return_value = ("Pull test/repo:v1.0.0", True)
        mock_executor.return_value.__enter__.return_value.submit.return_value = mock_future
        mock_as_completed.return_value = [mock_future]

        lock = threading.Lock()
        results = initialize_containers("test-host", "containers.json", lock, max_workers=10)

        assert len(results) == 1
        assert results[0] == ("Pull test/repo:v1.0.0", True)

    @patch("ec2_bootstrap.initialize.load_containers_config")
    def test_initialize_containers_empty(self, mock_load):
        """Test container initialization with no containers."""
        mock_load.return_value = {"containers": [], "registries": {}}

        lock = threading.Lock()
        results = initialize_containers("test-host", "containers.json", lock)

        assert results == []


class TestInitializeRepos:
    """Test repository initialization."""

    @patch("ec2_bootstrap.initialize.clone_repositories")
    @patch("ec2_bootstrap.initialize.load_repos_config")
    def test_initialize_repos_success(self, mock_load, mock_clone):
        """Test successful repository initialization."""
        mock_load.return_value = {
            "repositories": ["test/repo"],
            "workspace_path": "~/workspace",
        }
        mock_clone.return_value = [("Clone test/repo", True)]

        lock = threading.Lock()
        results = initialize_repos("test-host", "repos.json", False, lock)

        assert len(results) == 1
        assert results[0][1] is True

    @patch("ec2_bootstrap.initialize.load_repos_config")
    def test_initialize_repos_empty(self, mock_load):
        """Test repository initialization with no repos."""
        mock_load.return_value = {"repositories": []}

        lock = threading.Lock()
        results = initialize_repos("test-host", "repos.json", False, lock)

        assert results == []


class TestInitializeModels:
    """Test model initialization."""

    @patch("ec2_bootstrap.initialize.concurrent.futures.as_completed")
    @patch("ec2_bootstrap.initialize.subprocess.run")
    @patch("ec2_bootstrap.initialize.get_trending_vllm_models")
    @patch("ec2_bootstrap.initialize.load_models_config")
    @patch("ec2_bootstrap.initialize.concurrent.futures.ThreadPoolExecutor")
    def test_initialize_models_success(
        self, mock_executor, mock_load, mock_get_models, mock_run, mock_as_completed
    ):
        """Test successful model initialization."""
        mock_load.return_value = {
            "models": ["model1"],
            "discovery": {"enabled": True, "limit": 10},
        }
        mock_get_models.return_value = ["model2"]
        mock_run.return_value = Mock(returncode=0)

        # Mock executor and futures
        mock_future = Mock()
        mock_future.result.return_value = ("Download model: model1", True)
        mock_executor.return_value.__enter__.return_value.submit.return_value = mock_future
        mock_as_completed.return_value = [mock_future, mock_future]

        instance_config = {"storage": {"huggingface_cache": "/opt/dlami/nvme/huggingface"}}
        lock = threading.Lock()

        results = initialize_models(
            "test-host", "models.json", instance_config, lock, max_workers=10
        )

        # Should have installed huggingface_hub
        assert mock_run.called
        assert len(results) == 2

    @patch("ec2_bootstrap.initialize.get_trending_vllm_models")
    @patch("ec2_bootstrap.initialize.load_models_config")
    def test_initialize_models_empty(self, mock_load, mock_get_models):
        """Test model initialization with no models."""
        mock_load.return_value = {"models": [], "discovery": {}}
        mock_get_models.return_value = []

        instance_config = {"storage": {}}
        lock = threading.Lock()

        results = initialize_models("test-host", "models.json", instance_config, lock)

        assert results == []


class TestInstallPackages:
    """Test package installation."""

    @patch("ec2_bootstrap.initialize.subprocess.run")
    def test_install_packages_success(self, mock_run):
        """Test successful package installation."""
        mock_run.return_value = Mock(returncode=0)
        instance_config = {
            "initialization": {
                "packages": [
                    {
                        "name": "s5cmd",
                        "install_command": "curl -sSL https://example.com/s5cmd | tar -xz",
                        "verify_command": "s5cmd version",
                    }
                ]
            }
        }
        lock = threading.Lock()

        results = install_packages("test-host", instance_config, lock)

        assert len(results) == 1
        assert results[0] == ("Install s5cmd", True)
        assert mock_run.call_count == 2  # install + verify

    @patch("ec2_bootstrap.initialize.subprocess.run")
    def test_install_packages_no_verify(self, mock_run):
        """Test package installation without verification."""
        mock_run.return_value = Mock(returncode=0)
        instance_config = {
            "initialization": {
                "packages": [{"name": "test-pkg", "install_command": "echo install"}]
            }
        }
        lock = threading.Lock()

        results = install_packages("test-host", instance_config, lock)

        assert len(results) == 1
        assert results[0] == ("Install test-pkg", True)
        assert mock_run.call_count == 1  # install only

    @patch("ec2_bootstrap.initialize.subprocess.run")
    def test_install_packages_failure(self, mock_run):
        """Test failed package installation."""
        mock_run.return_value = Mock(returncode=1, stderr="install failed")
        instance_config = {
            "initialization": {"packages": [{"name": "bad-pkg", "install_command": "bad command"}]}
        }
        lock = threading.Lock()

        results = install_packages("test-host", instance_config, lock)

        assert len(results) == 1
        assert results[0] == ("Install bad-pkg", False)

    def test_install_packages_empty(self):
        """Test package installation with no packages."""
        instance_config = {"initialization": {}}
        lock = threading.Lock()

        results = install_packages("test-host", instance_config, lock)

        assert results == []

    def test_install_packages_no_command(self):
        """Test package installation with missing install command."""
        instance_config = {
            "initialization": {"packages": [{"name": "incomplete-pkg"}]}  # no install_command
        }
        lock = threading.Lock()

        results = install_packages("test-host", instance_config, lock)

        assert results == []


class TestInitExistingInstance:
    """Test initializing existing instance."""

    @patch("ec2_bootstrap.initialize.initialize_instance")
    @patch("ec2_bootstrap.config.load_instance_config")
    def test_init_existing_instance(self, mock_load_config, mock_initialize):
        """Test initializing an existing instance."""
        mock_load_config.return_value = {
            "ssh": {"user": "ubuntu"},
            "storage": {},
            "initialization": {},
        }

        init_existing_instance(
            "test-host",
            "all",
            "instance.json",
            "repos.json",
            "models.json",
            "containers.json",
        )

        mock_initialize.assert_called_once()
        assert mock_initialize.call_args[0][0] == "test-host"
        assert mock_initialize.call_args[0][1] == "all"
