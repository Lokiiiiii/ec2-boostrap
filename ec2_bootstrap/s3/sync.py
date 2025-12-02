"""
S3 operations - fast parallel downloads using s5cmd.
"""

import subprocess


def sync_s3_paths(hostname, s3_config, lock=None):
    """
    Sync S3 URIs to local paths on the remote instance using s5cmd.
    Always creates directories if they don't exist.

    Args:
        hostname: SSH hostname of the instance
        s3_config: S3 configuration dict with sync mappings
        lock: Threading lock for synchronized output

    Returns:
        List of (description, success) tuples
    """
    sync_mappings = s3_config.get("sync_mappings", [])

    if not sync_mappings:
        return []

    print(f"\nSyncing {len(sync_mappings)} S3 paths...")

    results = []

    for mapping in sync_mappings:
        s3_uri = mapping.get("s3_uri")
        local_path = mapping.get("local_path")

        if not s3_uri or not local_path:
            print(f"  Skipping invalid mapping: {mapping}")
            continue

        description = f"Sync {s3_uri} to {local_path}"

        if lock:
            with lock:
                print(f"\n[Starting] {description}")
        else:
            print(f"\n[Starting] {description}")

        # Always create directory (idempotent)
        mkdir_result = subprocess.run(
            ["ssh", hostname, f"mkdir -p {local_path}"],
            capture_output=True,
            text=True,
        )
        if mkdir_result.returncode != 0:
            if lock:
                with lock:
                    print(f"✗ [Failed] Create directory {local_path}")
            else:
                print(f"✗ [Failed] Create directory {local_path}")
            results.append((description, False))
            continue

        # Sync using s5cmd
        result = subprocess.run(
            ["ssh", hostname, f"s5cmd sync {s3_uri} {local_path}"],
            capture_output=True,
            text=True,
        )

        success = result.returncode == 0

        if lock:
            with lock:
                if success:
                    print(f"✓ [Complete] {description}")
                else:
                    print(f"✗ [Failed] {description}")
                    if result.stderr:
                        print(f"  Error: {result.stderr[:200]}")
        else:
            if success:
                print(f"✓ [Complete] {description}")
            else:
                print(f"✗ [Failed] {description}")
                if result.stderr:
                    print(f"  Error: {result.stderr[:200]}")

        results.append((description, success))

    return results


def setup_s3_backups(hostname, s3_config, lock=None):
    """
    Setup periodic S3 backups using systemd timers.
    Creates systemd service and timer units for each backup mapping.

    Args:
        hostname: SSH hostname of the instance
        s3_config: S3 configuration dict with backup mappings
        lock: Threading lock for synchronized output

    Returns:
        List of (description, success) tuples
    """
    backup_mappings = s3_config.get("backup_mappings", [])

    if not backup_mappings:
        return []

    print(f"\nSetting up {len(backup_mappings)} S3 backup schedules...")

    results = []

    for idx, mapping in enumerate(backup_mappings):
        local_path = mapping.get("local_path")
        s3_uri = mapping.get("s3_uri")
        schedule = mapping.get("schedule", "daily")
        enabled = mapping.get("enabled", True)

        if not local_path or not s3_uri:
            print(f"  Skipping invalid backup mapping: {mapping}")
            continue

        if not enabled:
            print(f"  Skipping disabled backup: {local_path} -> {s3_uri}")
            continue

        service_name = f"s3-backup-{idx}"
        description = f"Setup backup {local_path} -> {s3_uri} ({schedule})"

        if lock:
            with lock:
                print(f"\n[Starting] {description}")
        else:
            print(f"\n[Starting] {description}")

        # Create systemd service file
        service_content = f"""[Unit]
Description=S3 Backup: {local_path} to {s3_uri}
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/s5cmd sync {local_path}/* {s3_uri}
StandardOutput=journal
StandardError=journal
"""

        # Create systemd timer file
        timer_interval = {"hourly": "hourly", "daily": "daily", "weekly": "weekly"}.get(
            schedule, "daily"
        )

        timer_content = f"""[Unit]
Description=S3 Backup Timer: {local_path} to {s3_uri}
Requires={service_name}.service

[Timer]
OnCalendar={timer_interval}
Persistent=true

[Install]
WantedBy=timers.target
"""

        # Write service file
        service_cmd = f"echo '{service_content}' | sudo tee /etc/systemd/system/{service_name}.service > /dev/null"
        result = subprocess.run(["ssh", hostname, service_cmd], capture_output=True, text=True)

        if result.returncode != 0:
            if lock:
                with lock:
                    print(f"✗ [Failed] {description} - service file creation failed")
            else:
                print(f"✗ [Failed] {description} - service file creation failed")
            results.append((description, False))
            continue

        # Write timer file
        timer_cmd = f"echo '{timer_content}' | sudo tee /etc/systemd/system/{service_name}.timer > /dev/null"
        result = subprocess.run(["ssh", hostname, timer_cmd], capture_output=True, text=True)

        if result.returncode != 0:
            if lock:
                with lock:
                    print(f"✗ [Failed] {description} - timer file creation failed")
            else:
                print(f"✗ [Failed] {description} - timer file creation failed")
            results.append((description, False))
            continue

        # Reload systemd, enable and start timer
        reload_cmd = f"sudo systemctl daemon-reload && sudo systemctl enable {service_name}.timer && sudo systemctl start {service_name}.timer"
        result = subprocess.run(["ssh", hostname, reload_cmd], capture_output=True, text=True)

        success = result.returncode == 0

        if lock:
            with lock:
                if success:
                    print(f"✓ [Complete] {description}")
                else:
                    print(f"✗ [Failed] {description}")
                    if result.stderr:
                        print(f"  Error: {result.stderr[:200]}")
        else:
            if success:
                print(f"✓ [Complete] {description}")
            else:
                print(f"✗ [Failed] {description}")
                if result.stderr:
                    print(f"  Error: {result.stderr[:200]}")

        results.append((description, success))

    return results
