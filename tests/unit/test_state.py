"""Tests for state management."""

from unittest.mock import Mock, patch, call
import json

from ec2_bootstrap.state import InitializationState


class TestInitializationState:
    """Test state management functionality."""

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_load_existing_state(self, mock_run):
        """Test loading existing state from remote instance."""
        state_data = {
            "version": "1.0",
            "status": "in_progress",
            "completed_tasks": ["task1", "task2"],
            "failed_tasks": [],
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(state_data))

        state = InitializationState("test-host")
        loaded = state.load()

        assert loaded["status"] == "in_progress"
        assert len(loaded["completed_tasks"]) == 2
        mock_run.assert_called_once()

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_load_nonexistent_state(self, mock_run):
        """Test loading state when file doesn't exist."""
        mock_run.return_value = Mock(returncode=1, stdout="")

        state = InitializationState("test-host")
        loaded = state.load()

        assert loaded["status"] == "not_started"
        assert loaded["completed_tasks"] == []

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_mark_started(self, mock_run):
        """Test marking initialization as started."""
        # Mock load to return default state
        mock_run.return_value = Mock(returncode=1, stdout="")
        
        state = InitializationState("test-host")
        
        # Mock save operations
        mock_run.return_value = Mock(returncode=0)
        state.mark_started("all")
        
        # Should have called mkdir and cat commands
        assert mock_run.call_count >= 2

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_save_state(self, mock_run):
        """Test saving state to remote instance."""
        mock_run.return_value = Mock(returncode=0)

        state = InitializationState("test-host")
        state_data = {
            "version": "1.0",
            "status": "in_progress",
            "completed_tasks": ["task1"],
        }
        result = state.save(state_data)

        assert result is True
        assert mock_run.call_count == 2  # mkdir + write

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_mark_task_complete(self, mock_run):
        """Test marking a task as completed."""
        # Mock load
        initial_state = {
            "version": "1.0",
            "status": "in_progress",
            "completed_tasks": [],
            "failed_tasks": [],
            "pending_tasks": ["task1"],
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(initial_state))

        state = InitializationState("test-host")
        state.mark_task_complete("task1")

        # Should have called: load (cat), mkdir, write
        assert mock_run.call_count >= 2

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_mark_task_failed(self, mock_run):
        """Test marking a task as failed."""
        initial_state = {
            "version": "1.0",
            "status": "in_progress",
            "completed_tasks": [],
            "failed_tasks": [],
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(initial_state))

        state = InitializationState("test-host")
        state.mark_task_failed("task1", "Error message")

        assert mock_run.call_count >= 2

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_is_task_complete(self, mock_run):
        """Test checking if task is complete."""
        state_data = {
            "version": "1.0",
            "completed_tasks": ["task1", "task2"],
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(state_data))

        state = InitializationState("test-host")
        assert state.is_task_complete("task1") is True
        assert state.is_task_complete("task3") is False

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_get_completed_tasks(self, mock_run):
        """Test getting set of completed tasks."""
        state_data = {
            "version": "1.0",
            "completed_tasks": ["task1", "task2", "task3"],
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(state_data))

        state = InitializationState("test-host")
        completed = state.get_completed_tasks()

        assert isinstance(completed, set)
        assert len(completed) == 3
        assert "task1" in completed

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_mark_complete(self, mock_run):
        """Test marking entire initialization as complete."""
        initial_state = {
            "version": "1.0",
            "status": "in_progress",
            "completed_tasks": ["task1", "task2"],
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(initial_state))

        state = InitializationState("test-host")
        state.mark_complete()

        # Should save with status=complete
        assert mock_run.call_count >= 2

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_is_complete(self, mock_run):
        """Test checking if initialization is complete."""
        state_data = {"version": "1.0", "status": "complete"}
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(state_data))

        state = InitializationState("test-host")
        assert state.is_complete() is True

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_is_not_complete(self, mock_run):
        """Test checking incomplete initialization."""
        state_data = {"version": "1.0", "status": "in_progress"}
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(state_data))

        state = InitializationState("test-host")
        assert state.is_complete() is False

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_get_summary(self, mock_run):
        """Test getting initialization summary."""
        state_data = {
            "version": "1.0",
            "status": "in_progress",
            "completed_tasks": ["task1", "task2"],
            "failed_tasks": [{"task": "task3", "error": "Failed"}],
            "started_at": "2025-12-01T10:00:00Z",
        }
        mock_run.return_value = Mock(returncode=0, stdout=json.dumps(state_data))

        state = InitializationState("test-host")
        summary = state.get_summary()

        assert summary["status"] == "in_progress"
        assert summary["completed"] == 2
        assert summary["failed"] == 1
        assert summary["started_at"] == "2025-12-01T10:00:00Z"

    @patch("ec2_bootstrap.state.subprocess.run")
    def test_custom_state_dir(self, mock_run):
        """Test using custom state directory."""
        mock_run.return_value = Mock(returncode=0, stdout="{}")

        state = InitializationState("test-host", state_dir="/custom/path")
        assert state.state_dir == "/custom/path"
        assert state.state_file == "/custom/path/state.json"
