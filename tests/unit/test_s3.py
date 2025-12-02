"""Tests for S3 operations."""

import threading
from unittest.mock import Mock, patch

from ec2_bootstrap.s3.sync import setup_s3_backups, sync_s3_paths


class TestS3Sync:
    """Test S3 sync operations."""

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_sync_s3_paths_success(self, mock_run):
        """Test successful S3 sync."""
        mock_run.return_value = Mock(returncode=0)

        s3_config = {
            "sync_mappings": [
                {"s3_uri": "s3://my-bucket/models/*", "local_path": "/opt/dlami/nvme/models"}
            ]
        }

        results = sync_s3_paths("test-host", s3_config)

        assert len(results) == 1
        assert results[0][1] is True
        assert "Sync s3://my-bucket/models/*" in results[0][0]

        # Verify mkdir and s5cmd sync commands (always creates dir)
        assert mock_run.call_count == 2  # mkdir + sync

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_sync_s3_paths_multiple(self, mock_run):
        """Test syncing multiple S3 paths."""
        mock_run.return_value = Mock(returncode=0)

        s3_config = {
            "sync_mappings": [
                {"s3_uri": "s3://bucket1/data/*", "local_path": "/data1"},
                {"s3_uri": "s3://bucket2/models/*", "local_path": "/data2"},
            ]
        }

        results = sync_s3_paths("test-host", s3_config)

        assert len(results) == 2
        assert all(success for _, success in results)
        assert mock_run.call_count == 4  # 2 * (mkdir + sync)

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_sync_s3_paths_mkdir_failure(self, mock_run):
        """Test handling of mkdir failure."""

        def run_side_effect(*args, **kwargs):
            cmd = args[0] if args else kwargs.get("args", [])
            cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)

            if "mkdir" in cmd_str:
                return Mock(returncode=1, stderr="permission denied")
            else:
                return Mock(returncode=0)

        mock_run.side_effect = run_side_effect

        s3_config = {
            "sync_mappings": [
                {
                    "s3_uri": "s3://my-bucket/data/*",
                    "local_path": "/restricted/path",
                    "create_directory": True,
                }
            ]
        }

        results = sync_s3_paths("test-host", s3_config)

        assert len(results) == 1
        assert results[0][1] is False  # Failed due to mkdir error

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_sync_s3_paths_sync_failure(self, mock_run):
        """Test handling of s5cmd sync failure."""

        def run_side_effect(*args, **kwargs):
            cmd = args[0] if args else kwargs.get("args", [])
            cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)

            if "s5cmd" in cmd_str:
                return Mock(returncode=1, stderr="access denied")
            else:
                return Mock(returncode=0)

        mock_run.side_effect = run_side_effect

        s3_config = {
            "sync_mappings": [{"s3_uri": "s3://restricted-bucket/data/*", "local_path": "/data"}]
        }

        results = sync_s3_paths("test-host", s3_config)

        assert len(results) == 1
        assert results[0][1] is False  # Failed due to sync error

    def test_sync_s3_paths_empty_config(self):
        """Test S3 sync with empty configuration."""
        s3_config = {"sync_mappings": []}

        results = sync_s3_paths("test-host", s3_config)

        assert results == []

    def test_sync_s3_paths_invalid_mapping(self):
        """Test S3 sync with invalid mapping (missing required fields)."""
        s3_config = {
            "sync_mappings": [
                {"s3_uri": "s3://bucket/data/*"},  # Missing local_path
                {"local_path": "/data"},  # Missing s3_uri
            ]
        }

        results = sync_s3_paths("test-host", s3_config)

        assert results == []

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_sync_s3_paths_with_lock(self, mock_run):
        """Test S3 sync with threading lock."""
        mock_run.return_value = Mock(returncode=0)
        lock = threading.Lock()

        s3_config = {"sync_mappings": [{"s3_uri": "s3://my-bucket/data/*", "local_path": "/data"}]}

        results = sync_s3_paths("test-host", s3_config, lock=lock)

        assert len(results) == 1
        assert results[0][1] is True

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_sync_s3_paths_partial_success(self, mock_run):
        """Test S3 sync with partial success."""

        call_count = [0]

        def run_side_effect(*args, **kwargs):
            cmd = args[0] if args else kwargs.get("args", [])
            cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)

            # First mapping succeeds, second fails
            if "s5cmd" in cmd_str:
                call_count[0] += 1
                if call_count[0] == 1:
                    return Mock(returncode=0)
                else:
                    return Mock(returncode=1, stderr="error")
            else:
                return Mock(returncode=0)

        mock_run.side_effect = run_side_effect

        s3_config = {
            "sync_mappings": [
                {"s3_uri": "s3://bucket1/data/*", "local_path": "/data1"},
                {"s3_uri": "s3://bucket2/data/*", "local_path": "/data2"},
            ]
        }

        results = sync_s3_paths("test-host", s3_config)

        assert len(results) == 2
        assert results[0][1] is True  # First succeeded
        assert results[1][1] is False  # Second failed


class TestS3Backups:
    """Test S3 backup setup with systemd timers."""

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_setup_s3_backups_success(self, mock_run):
        """Test successful S3 backup setup."""
        mock_run.return_value = Mock(returncode=0)

        s3_config = {
            "backup_mappings": [
                {
                    "local_path": "/opt/dlami/nvme/checkpoints",
                    "s3_uri": "s3://my-bucket/backups/checkpoints/",
                    "schedule": "hourly",
                    "enabled": True,
                }
            ]
        }

        results = setup_s3_backups("test-host", s3_config)

        assert len(results) == 1
        assert results[0][1] is True
        assert "Setup backup" in results[0][0]

        # Verify service file, timer file, and systemctl commands
        assert mock_run.call_count == 3

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_setup_s3_backups_multiple(self, mock_run):
        """Test setting up multiple S3 backups."""
        mock_run.return_value = Mock(returncode=0)

        s3_config = {
            "backup_mappings": [
                {
                    "local_path": "/data1",
                    "s3_uri": "s3://bucket/backup1/",
                    "schedule": "hourly",
                    "enabled": True,
                },
                {
                    "local_path": "/data2",
                    "s3_uri": "s3://bucket/backup2/",
                    "schedule": "daily",
                    "enabled": True,
                },
            ]
        }

        results = setup_s3_backups("test-host", s3_config)

        assert len(results) == 2
        assert all(success for _, success in results)
        assert mock_run.call_count == 6  # 2 * (service + timer + systemctl)

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_setup_s3_backups_disabled(self, mock_run):
        """Test skipping disabled backups."""
        s3_config = {
            "backup_mappings": [
                {
                    "local_path": "/data",
                    "s3_uri": "s3://bucket/backup/",
                    "schedule": "daily",
                    "enabled": False,
                }
            ]
        }

        results = setup_s3_backups("test-host", s3_config)

        assert results == []
        mock_run.assert_not_called()

    def test_setup_s3_backups_empty_config(self):
        """Test S3 backup setup with empty configuration."""
        s3_config = {"backup_mappings": []}

        results = setup_s3_backups("test-host", s3_config)

        assert results == []

    def test_setup_s3_backups_invalid_mapping(self):
        """Test S3 backup setup with invalid mapping."""
        s3_config = {
            "backup_mappings": [
                {"local_path": "/data"},  # Missing s3_uri
                {"s3_uri": "s3://bucket/backup/"},  # Missing local_path
            ]
        }

        results = setup_s3_backups("test-host", s3_config)

        assert results == []

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_setup_s3_backups_service_file_failure(self, mock_run):
        """Test handling of service file creation failure."""
        mock_run.return_value = Mock(returncode=1, stderr="permission denied")

        s3_config = {
            "backup_mappings": [
                {
                    "local_path": "/data",
                    "s3_uri": "s3://bucket/backup/",
                    "schedule": "daily",
                    "enabled": True,
                }
            ]
        }

        results = setup_s3_backups("test-host", s3_config)

        assert len(results) == 1
        assert results[0][1] is False

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_setup_s3_backups_with_lock(self, mock_run):
        """Test S3 backup setup with threading lock."""
        mock_run.return_value = Mock(returncode=0)
        lock = threading.Lock()

        s3_config = {
            "backup_mappings": [
                {
                    "local_path": "/data",
                    "s3_uri": "s3://bucket/backup/",
                    "schedule": "daily",
                    "enabled": True,
                }
            ]
        }

        results = setup_s3_backups("test-host", s3_config, lock=lock)

        assert len(results) == 1
        assert results[0][1] is True

    @patch("ec2_bootstrap.s3.sync.subprocess.run")
    def test_setup_s3_backups_weekly_schedule(self, mock_run):
        """Test S3 backup with weekly schedule."""
        mock_run.return_value = Mock(returncode=0)

        s3_config = {
            "backup_mappings": [
                {
                    "local_path": "/data",
                    "s3_uri": "s3://bucket/backup/",
                    "schedule": "weekly",
                    "enabled": True,
                }
            ]
        }

        results = setup_s3_backups("test-host", s3_config)

        assert len(results) == 1
        assert results[0][1] is True

        # Verify weekly schedule in timer file
        calls = [str(call) for call in mock_run.call_args_list]
        assert any("OnCalendar=weekly" in call for call in calls)
