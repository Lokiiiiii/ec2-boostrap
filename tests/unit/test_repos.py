"""Tests for repository operations."""

from unittest.mock import Mock, patch

from ec2_bootstrap.repos.clone import add_git_remote, clone_repositories, pull_git_lfs


class TestRepositoryCloning:
    """Test repository cloning operations."""

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_https(self, mock_run):
        """Test cloning repositories with HTTPS URLs."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "repositories": ["vllm-project/vllm", "deepjavalibrary/djl-serving"],
            "workspace_path": "~/workspace",
            "github": {
                "ssh_url_template": "git@github.com:{repo}.git",
                "https_url_template": "https://github.com/{repo}.git",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=False)

        # Each repo: clone + lfs = 2 results per repo
        assert len(results) == 4
        assert all(success for _, success in results)

        # Check that git clone commands were called with HTTPS URLs
        calls = mock_run.call_args_list
        clone_calls = [c for c in calls if "git clone" in str(c)]
        assert len(clone_calls) == 2
        assert "https://github.com/vllm-project/vllm.git" in str(clone_calls[0])
        assert "https://github.com/deepjavalibrary/djl-serving.git" in str(clone_calls[1])

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_ssh(self, mock_run):
        """Test cloning repositories with SSH URLs."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "repositories": ["vllm-project/vllm"],
            "workspace_path": "~/workspace",
            "github": {
                "ssh_url_template": "git@github.com:{repo}.git",
                "https_url_template": "https://github.com/{repo}.git",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=True)

        # Clone + lfs = 2 results
        assert len(results) == 2
        assert results[0][1] is True

        # Check that git clone command was called with SSH URL
        calls = mock_run.call_args_list
        clone_calls = [c for c in calls if "git clone" in str(c)]
        assert "git@github.com:vllm-project/vllm.git" in str(clone_calls[0])

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_custom_workspace(self, mock_run):
        """Test cloning repositories to custom workspace path."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "repositories": ["test/repo"],
            "workspace_path": "/custom/path",
            "github": {
                "https_url_template": "https://github.com/{repo}.git",
            },
        }

        clone_repositories("test-host", repos_config, use_ssh=False)

        # Check workspace creation
        calls = mock_run.call_args_list
        mkdir_call = calls[0]
        assert "mkdir -p /custom/path" in str(mkdir_call)

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_empty_list(self, mock_run):
        """Test cloning with empty repository list."""
        repos_config = {
            "repositories": [],
            "workspace_path": "~/workspace",
            "github": {},
        }

        results = clone_repositories("test-host", repos_config)

        assert results == []
        mock_run.assert_not_called()

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_failure(self, mock_run):
        """Test handling of clone failures."""
        mock_run.side_effect = [
            Mock(returncode=0),  # mkdir succeeds
            Mock(returncode=1, stderr="error"),  # clone fails
        ]

        repos_config = {
            "repositories": ["test/repo"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com/{repo}.git",
            },
        }

        results = clone_repositories("test-host", repos_config)

        assert len(results) == 1
        assert results[0][1] is False

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_with_lock(self, mock_run):
        """Test cloning repositories with threading lock."""
        import threading

        mock_run.return_value = Mock(returncode=0)
        lock = threading.Lock()

        repos_config = {
            "repositories": ["test/repo"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com/{repo}.git",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=False, lock=lock)

        # Clone + lfs = 2 results
        assert len(results) == 2
        assert results[0][1] is True

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_repositories_multiple(self, mock_run):
        """Test cloning multiple repositories."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "repositories": ["repo1/test", "repo2/test", "repo3/test"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com/{repo}.git",
            },
        }

        results = clone_repositories("test-host", repos_config)

        # 3 repos * 2 (clone + lfs) = 6 results
        assert len(results) == 6
        assert all(success for _, success in results)


class TestGitRemotes:
    """Test git remote operations."""

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_add_git_remote_success(self, mock_run):
        """Test adding git remote successfully."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "github": {
                "ssh_url_template": "git@github.com:{repo}.git",
                "https_url_template": "https://github.com:{repo}.git",
            },
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "fork",
                "repos_with_forks": ["vllm-project/vllm"],
            },
        }

        results = add_git_remote(
            "test-host", "vllm-project/vllm", "vllm", "~/workspace", repos_config, False, None
        )

        assert len(results) == 1
        assert results[0][1] is True
        assert "Add remote 'fork'" in results[0][0]

        # Verify git remote add command
        mock_run.assert_called_once()
        call_args = str(mock_run.call_args)
        assert "git remote add fork" in call_args
        assert "Lokiiiiii/vllm" in call_args

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_add_git_remote_disabled(self, mock_run):
        """Test git remote when disabled."""
        repos_config = {
            "additional_remotes": {"enabled": False},
        }

        results = add_git_remote(
            "test-host", "vllm-project/vllm", "vllm", "~/workspace", repos_config, False, None
        )

        assert results == []
        mock_run.assert_not_called()

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_add_git_remote_all_repos(self, mock_run):
        """Test git remote attempts to add for all repos."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "github": {"https_url_template": "https://github.com:{repo}.git"},
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "fork",
            },
        }

        # Should attempt to add remote even if not in explicit list
        results = add_git_remote(
            "test-host", "vllm-project/vllm", "vllm", "~/workspace", repos_config, False, None
        )

        assert len(results) == 1
        assert results[0][1] is True
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_add_git_remote_no_handle(self, mock_run):
        """Test git remote when github handle is missing."""
        repos_config = {
            "additional_remotes": {
                "enabled": True,
                "repos_with_forks": ["vllm-project/vllm"],
            },
        }

        results = add_git_remote(
            "test-host", "vllm-project/vllm", "vllm", "~/workspace", repos_config, False, None
        )

        assert results == []
        mock_run.assert_not_called()

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_add_git_remote_ssh(self, mock_run):
        """Test adding git remote with SSH URL."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "github": {
                "ssh_url_template": "git@github.com:{repo}.git",
                "https_url_template": "https://github.com:{repo}.git",
            },
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "fork",
                "repos_with_forks": ["deepjavalibrary/djl"],
            },
        }

        results = add_git_remote(
            "test-host", "deepjavalibrary/djl", "djl", "~/workspace", repos_config, True, None
        )

        assert len(results) == 1
        assert results[0][1] is True

        # Verify SSH URL used
        call_args = str(mock_run.call_args)
        assert "git@github.com:Lokiiiiii/djl.git" in call_args

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_add_git_remote_failure_graceful(self, mock_run):
        """Test graceful handling of git remote add failure (fork doesn't exist)."""
        mock_run.return_value = Mock(returncode=1, stderr="repository not found")

        repos_config = {
            "github": {"https_url_template": "https://github.com:{repo}.git"},
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "fork",
            },
        }

        results = add_git_remote(
            "test-host", "vllm-project/vllm", "vllm", "~/workspace", repos_config, False, None
        )

        assert len(results) == 1
        assert results[0][1] is False  # Failed but handled gracefully

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_with_remote_integration(self, mock_run):
        """Test cloning repositories with automatic remote addition for all repos."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "repositories": ["vllm-project/vllm"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com:{repo}.git",
            },
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "fork",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=False)

        # Should have: clone + remote + lfs = 3 results
        assert len(results) == 3
        assert "Clone vllm-project/vllm" in results[0][0]
        assert "Add remote 'fork'" in results[1][0]
        assert "Pull Git LFS files" in results[2][0]
        assert all(success for _, success in results)

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_with_remote_partial_failure(self, mock_run):
        """Test cloning with remote addition where fork doesn't exist."""

        def run_side_effect(*args, **kwargs):
            cmd = args[0] if args else kwargs.get("args", [])
            cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)

            # Clone succeeds, remote add fails (fork doesn't exist)
            if "git clone" in cmd_str:
                return Mock(returncode=0)
            elif "git remote add" in cmd_str:
                return Mock(returncode=1, stderr="repository not found")
            else:
                return Mock(returncode=0)

        mock_run.side_effect = run_side_effect

        repos_config = {
            "repositories": ["aws/sagemaker-model-hub"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com:{repo}.git",
            },
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "fork",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=False)

        # Clone succeeds, remote fails gracefully, lfs succeeds
        assert len(results) == 3
        assert results[0][1] is True  # Clone succeeded
        assert results[1][1] is False  # Remote failed (fork doesn't exist)
        assert results[2][1] is True  # LFS succeeded


class TestGitLFS:
    """Test Git LFS operations."""

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_pull_git_lfs_success(self, mock_run):
        """Test successful Git LFS pull."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {}

        results = pull_git_lfs(
            "test-host", "deepjavalibrary/djl", "djl", "~/workspace", repos_config, None
        )

        assert len(results) == 1
        assert results[0][1] is True
        assert "Pull Git LFS files" in results[0][0]

        # Verify git lfs pull command
        mock_run.assert_called_once()
        call_args = str(mock_run.call_args)
        assert "git lfs pull" in call_args

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_pull_git_lfs_no_lfs_files(self, mock_run):
        """Test Git LFS pull when repo has no LFS files."""
        mock_run.return_value = Mock(returncode=1, stderr="no LFS files")

        repos_config = {}

        results = pull_git_lfs(
            "test-host",
            "aws/sagemaker-model-hub",
            "sagemaker-model-hub",
            "~/workspace",
            repos_config,
            None,
        )

        assert len(results) == 1
        assert results[0][1] is False  # Failed but handled gracefully

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_pull_git_lfs_with_lock(self, mock_run):
        """Test Git LFS pull with threading lock."""
        import threading

        mock_run.return_value = Mock(returncode=0)
        lock = threading.Lock()

        repos_config = {}

        results = pull_git_lfs(
            "test-host", "vllm-project/vllm", "vllm", "~/workspace", repos_config, lock
        )

        assert len(results) == 1
        assert results[0][1] is True

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_with_lfs_integration(self, mock_run):
        """Test cloning repositories with automatic LFS pull."""
        mock_run.return_value = Mock(returncode=0)

        repos_config = {
            "repositories": ["deepjavalibrary/djl-serving"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com:{repo}.git",
            },
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "loki",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=False)

        # Should have: clone + remote + lfs
        assert len(results) == 3
        assert "Clone deepjavalibrary/djl-serving" in results[0][0]
        assert "Add remote 'loki'" in results[1][0]
        assert "Pull Git LFS files" in results[2][0]
        assert all(success for _, success in results)

    @patch("ec2_bootstrap.repos.clone.subprocess.run")
    def test_clone_with_lfs_partial_failure(self, mock_run):
        """Test cloning with LFS pull failure (no LFS in repo)."""

        def run_side_effect(*args, **kwargs):
            cmd = args[0] if args else kwargs.get("args", [])
            cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)

            # Clone and remote succeed, LFS fails (no LFS files)
            if "git lfs pull" in cmd_str:
                return Mock(returncode=1, stderr="no LFS files")
            else:
                return Mock(returncode=0)

        mock_run.side_effect = run_side_effect

        repos_config = {
            "repositories": ["aws/sagemaker-python-sdk"],
            "workspace_path": "~/workspace",
            "github": {
                "https_url_template": "https://github.com:{repo}.git",
            },
            "additional_remotes": {
                "enabled": True,
                "github_handle": "Lokiiiiii",
                "remote_name": "loki",
            },
        }

        results = clone_repositories("test-host", repos_config, use_ssh=False)

        # Clone and remote succeed, LFS fails gracefully
        assert len(results) == 3
        assert results[0][1] is True  # Clone succeeded
        assert results[1][1] is True  # Remote succeeded
        assert results[2][1] is False  # LFS failed (no LFS files)
