"""
Git configuration management for EC2 instances.
"""

import os
import subprocess


def copy_git_config(hostname, git_config):
    """
    Copy git configuration files from local machine to remote instance.

    Args:
        hostname: SSH hostname of the remote instance
        git_config: Git configuration dict from instance config

    Returns:
        List of (description, success) tuples
    """
    if not git_config.get("copy_config", False):
        return []

    config_files = git_config.get("config_files", [".gitconfig"])
    ssh_user = git_config.get("user", "ubuntu")
    results = []

    print(f"\nCopying git configuration files...")

    for config_file in config_files:
        # Expand local path
        local_path = os.path.expanduser(f"~/{config_file}")

        # Check if file exists locally
        if not os.path.exists(local_path):
            print(f"  Skipping {config_file}: not found locally")
            continue

        # Copy file to remote
        remote_path = f"{ssh_user}@{hostname}:~/{config_file}"
        result = subprocess.run(["scp", local_path, remote_path], capture_output=True, text=True)

        success = result.returncode == 0
        if success:
            print(f"✓ Copied {config_file}")
        else:
            print(f"✗ Failed to copy {config_file}")
            if result.stderr:
                print(f"  Error: {result.stderr[:200]}")

        results.append((f"Copy {config_file}", success))

    return results
