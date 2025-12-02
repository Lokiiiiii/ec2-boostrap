"""
State management for resilient initialization.

Tracks completed, pending, and failed tasks to enable resumption after interruptions.
"""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set


class InitializationState:
    """Manages initialization state on the remote instance."""

    def __init__(self, hostname: str, state_dir: str = "/var/lib/ec2-bootstrap"):
        self.hostname = hostname
        self.state_dir = state_dir
        self.state_file = f"{state_dir}/state.json"

    def load(self) -> Dict:
        """Load state from remote instance."""
        try:
            result = subprocess.run(
                ["ssh", self.hostname, f"cat {self.state_file}"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                return json.loads(result.stdout)
        except Exception:
            pass

        # Return default state if file doesn't exist or can't be read
        return {
            "version": "1.0",
            "status": "not_started",
            "started_at": None,
            "last_updated": None,
            "completed_tasks": [],
            "failed_tasks": [],
            "pending_tasks": [],
        }

    def save(self, state: Dict) -> bool:
        """Save state to remote instance."""
        try:
            # Update timestamp
            state["last_updated"] = datetime.utcnow().isoformat() + "Z"
            if not state.get("started_at"):
                state["started_at"] = state["last_updated"]

            # Create state directory
            subprocess.run(
                ["ssh", self.hostname, f"mkdir -p {self.state_dir}"],
                capture_output=True,
                timeout=10,
            )

            # Write state file
            state_json = json.dumps(state, indent=2)
            subprocess.run(
                ["ssh", self.hostname, f"cat > {self.state_file}"],
                input=state_json,
                text=True,
                capture_output=True,
                timeout=10,
            )
            return True
        except Exception as e:
            print(f"Warning: Failed to save state: {e}")
            return False

    def mark_started(self, init_type: str) -> None:
        """Mark initialization as started."""
        state = self.load()
        state["status"] = "in_progress"
        state["init_type"] = init_type
        state["started_at"] = datetime.utcnow().isoformat() + "Z"
        self.save(state)

    def mark_task_complete(self, task_id: str) -> None:
        """Mark a task as completed."""
        state = self.load()
        if task_id not in state["completed_tasks"]:
            state["completed_tasks"].append(task_id)
        # Remove from pending and failed
        state["pending_tasks"] = [t for t in state.get("pending_tasks", []) if t != task_id]
        state["failed_tasks"] = [
            t for t in state.get("failed_tasks", []) if t.get("task") != task_id
        ]
        self.save(state)

    def mark_task_failed(self, task_id: str, error: str) -> None:
        """Mark a task as failed."""
        state = self.load()
        # Update or add to failed tasks
        failed_tasks = state.get("failed_tasks", [])
        existing = next((t for t in failed_tasks if t.get("task") == task_id), None)
        if existing:
            existing["error"] = error
            existing["last_attempt"] = datetime.utcnow().isoformat() + "Z"
        else:
            failed_tasks.append(
                {
                    "task": task_id,
                    "error": error,
                    "last_attempt": datetime.utcnow().isoformat() + "Z",
                }
            )
        state["failed_tasks"] = failed_tasks
        self.save(state)

    def is_task_complete(self, task_id: str) -> bool:
        """Check if a task is already completed."""
        state = self.load()
        return task_id in state.get("completed_tasks", [])

    def get_completed_tasks(self) -> Set[str]:
        """Get set of completed task IDs."""
        state = self.load()
        return set(state.get("completed_tasks", []))

    def mark_complete(self) -> None:
        """Mark entire initialization as complete."""
        state = self.load()
        state["status"] = "complete"
        state["completed_at"] = datetime.utcnow().isoformat() + "Z"
        self.save(state)

    def is_complete(self) -> bool:
        """Check if initialization is complete."""
        state = self.load()
        return state.get("status") == "complete"

    def get_summary(self) -> Dict:
        """Get initialization summary."""
        state = self.load()
        return {
            "status": state.get("status", "unknown"),
            "completed": len(state.get("completed_tasks", [])),
            "failed": len(state.get("failed_tasks", [])),
            "started_at": state.get("started_at"),
            "last_updated": state.get("last_updated"),
        }
