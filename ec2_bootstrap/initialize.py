"""
Instance initialization orchestration - containers, repos, and models.

Features resilient initialization with SSH retry logic and state tracking.
"""

import concurrent.futures
import subprocess
import threading
import time

from ec2_bootstrap.config import (
    load_containers_config,
    load_models_config,
    load_repos_config,
    load_s3_config,
)
from ec2_bootstrap.containers.discovery import get_container_tags
from ec2_bootstrap.repos import copy_git_config, clone_repositories
from ec2_bootstrap.models.discovery import get_trending_vllm_models
from ec2_bootstrap.s3.sync import setup_s3_backups, sync_s3_paths
from ec2_bootstrap.ssh import copy_ssh_keys
from ec2_bootstrap.ec2 import setup_nvme_storage
from ec2_bootstrap.state import InitializationState
from ec2_bootstrap.ssh_utils import wait_for_ssh, run_ssh_with_retry, SSHConnectionError


def run_ssh_command(hostname, cmd, description, lock, max_retries=3):
    """
    Run SSH command with automatic retry on connection failures.
    
    Args:
        hostname: SSH hostname
        cmd: Command to execute
        description: Task description for logging
        lock: Threading lock for synchronized output
        max_retries: Maximum retry attempts (default: 3)
    
    Returns:
        Tuple of (description, success)
    """
    with lock:
        print(f"\n[Starting] {description}")

    try:
        returncode, stdout, stderr = run_ssh_with_retry(
            hostname=hostname,
            command=cmd,
            max_retries=max_retries,
            retry_delay=30,
            timeout=300,
        )

        with lock:
            if returncode == 0:
                print(f"✓ [Complete] {description}")
            else:
                print(f"✗ [Failed] {description}")
                if stderr:
                    print(f"  Error: {stderr[:200]}")

        return (description, returncode == 0)

    except SSHConnectionError as e:
        with lock:
            print(f"✗ [Failed] {description}")
            print(f"  Error: {str(e)[:200]}")
        return (description, False)


def initialize_containers(hostname, containers_config_file, lock, max_workers=10):
    """Initialize containers by pulling Docker images."""
    config = load_containers_config(containers_config_file)
    containers = config.get("containers", [])
    registries_config = config.get("registries", {})

    if not containers:
        print("No containers found in config")
        return []

    print(f"\nFetching tags for {len(containers)} containers...")

    tasks = []
    for container in containers:
        repository = container["repository"]
        tags = get_container_tags(container, registries_config)

        if tags:
            for tag in tags:
                full_image = f"{repository}:{tag}"
                tasks.append((f"docker pull {full_image}", f"Pull {repository}:{tag}"))
                print(f"  Will pull: {full_image}")
        else:
            print(f"  No matching tags found for {repository}")

    # Execute pulls in parallel
    results = []
    if tasks:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(run_ssh_command, hostname, cmd, desc, lock) for cmd, desc in tasks
            ]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

    return results


def initialize_repos(hostname, repos_config_file, use_ssh, lock):
    """Initialize repositories by cloning from GitHub."""
    config = load_repos_config(repos_config_file)

    return clone_repositories(hostname, config, use_ssh, lock)


def initialize_models(hostname, models_config_file, instance_config, lock, max_workers=10):
    """Initialize models by downloading from HuggingFace with retry logic."""
    config = load_models_config(models_config_file)
    discovery_config = config.get("discovery", {})

    # Get trending models if discovery is enabled
    trending_models = []
    if discovery_config.get("enabled", True):
        trending_models = get_trending_vllm_models(discovery_config)

    # Load additional models from config
    config_models = config.get("models", [])

    # Combine and deduplicate
    all_models = list(dict.fromkeys(config_models + trending_models))

    if not all_models:
        print("No models to download")
        return []

    print(f"\nWill download {len(all_models)} models")

    # Install huggingface-cli first with retry
    print("\n[Starting] Install huggingface_hub")
    try:
        returncode, _, stderr = run_ssh_with_retry(
            hostname=hostname,
            command="pip install -q huggingface_hub",
            max_retries=3,
            retry_delay=30,
            timeout=120,
        )
        if returncode == 0:
            print("✓ [Complete] Install huggingface_hub")
        else:
            print(f"✗ [Failed] Install huggingface_hub: {stderr[:200]}")
            return []
    except SSHConnectionError as e:
        print(f"✗ [Failed] Install huggingface_hub: {str(e)[:200]}")
        return []

    # Get HuggingFace cache path from config
    storage_config = instance_config.get("storage", {})
    hf_cache = storage_config.get("huggingface_cache", "/opt/dlami/nvme/huggingface")

    # Add download tasks
    tasks = []
    for model in all_models:
        download_cmd = f"HF_HOME={hf_cache} python3 -c \"from huggingface_hub import snapshot_download; snapshot_download('{model}')\""
        tasks.append((download_cmd, f"Download model: {model}"))

    # Execute downloads in parallel
    results = []
    if tasks:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(run_ssh_command, hostname, cmd, desc, lock) for cmd, desc in tasks
            ]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]

    return results


def install_packages(hostname, instance_config, lock):
    """Install required packages on the instance with retry logic."""
    init_settings = instance_config.get("initialization", {})
    packages = init_settings.get("packages", [])

    if not packages:
        return []

    # Wait a bit for cloud-init to finish (avoids apt lock conflicts)
    print("\nWaiting 10s for cloud-init to complete...")
    time.sleep(10)

    print(f"\nInstalling {len(packages)} packages...")

    results = []
    for package in packages:
        name = package.get("name", "unknown")
        install_cmd = package.get("install_command")
        verify_cmd = package.get("verify_command")

        if not install_cmd:
            print(f"  Skipping {name}: no install command")
            continue

        # Install the package with retry
        with lock:
            print(f"\n[Starting] Install {name}")

        try:
            returncode, stdout, stderr = run_ssh_with_retry(
                hostname=hostname,
                command=install_cmd,
                max_retries=3,
                retry_delay=30,
                timeout=300,
            )

            success = returncode == 0

            # Verify installation if verify command provided
            if success and verify_cmd:
                verify_returncode, _, _ = run_ssh_with_retry(
                    hostname=hostname,
                    command=verify_cmd,
                    max_retries=2,
                    retry_delay=10,
                    timeout=60,
                )
                success = verify_returncode == 0

            with lock:
                if success:
                    print(f"✓ [Complete] Install {name}")
                else:
                    print(f"✗ [Failed] Install {name}")
                    if stderr:
                        print(f"  Error: {stderr[:200]}")

            results.append((f"Install {name}", success))

        except SSHConnectionError as e:
            with lock:
                print(f"✗ [Failed] Install {name}")
                print(f"  Error: {str(e)[:200]}")
            results.append((f"Install {name}", False))

    return results


def initialize_instance(
    hostname,
    init_type,
    instance_config,
    repos_config="repos.json",
    models_config="models.json",
    containers_config="containers.json",
    s3_config="s3.json",
):
    """
    Initialize instance with resilient execution.
    
    Features:
    - SSH retry logic for connection failures
    - State tracking for resumable initialization
    - Parallel execution of containers, repos, and models
    """
    print(f"\n{'=' * 60}")
    print(f"Initializing instance with: {init_type}")
    print(f"{'=' * 60}")

    # Initialize state tracker
    state = InitializationState(hostname)

    # Check if already complete
    if state.is_complete():
        print("\n✓ Initialization already complete (resuming from saved state)")
        summary = state.get_summary()
        print(f"  Completed: {summary['completed']} tasks")
        print(f"  Started: {summary['started_at']}")
        return

    # Mark initialization as started
    state.mark_started(init_type)

    # Get initialization settings from config
    init_settings = instance_config.get("initialization", {})
    ssh_ready_wait = init_settings.get("ssh_ready_wait_seconds", 60)
    max_workers = init_settings.get("max_parallel_workers", 10)

    # Wait for SSH to be available with retry
    print(f"\nWaiting for SSH to be ready (timeout: {ssh_ready_wait}s)...")
    try:
        wait_for_ssh(hostname, timeout=ssh_ready_wait, check_interval=5)
        print("✓ SSH connection established")
    except SSHConnectionError as e:
        print(f"✗ SSH not available: {e}")
        print("  Initialization cannot proceed without SSH access")
        return

    # Set up NVMe storage first (always do this)
    if not state.is_task_complete("nvme_storage"):
        setup_nvme_storage(hostname, instance_config)
        state.mark_task_complete("nvme_storage")
    else:
        print("\n✓ NVMe storage already configured (skipping)")

    # Initialize results list
    all_results = []

    # Install required packages
    lock = threading.Lock()
    if not state.is_task_complete("packages"):
        package_results = install_packages(hostname, instance_config, lock)
        if package_results:
            all_results.extend(package_results)
        state.mark_task_complete("packages")
    else:
        print("\n✓ Packages already installed (skipping)")

    # Copy SSH keys if configured
    ssh_config = instance_config.get("ssh", {})
    use_ssh = False
    if ssh_config.get("copy_keys_for_private_repos", False):
        if not state.is_task_complete("ssh_keys"):
            use_ssh = copy_ssh_keys(hostname, ssh_config)
            state.mark_task_complete("ssh_keys")
        else:
            print("\n✓ SSH keys already copied (skipping)")
            use_ssh = True

    # Copy git configuration if configured
    git_config = instance_config.get("git", {})
    if git_config.get("copy_config", False):
        if not state.is_task_complete("git_config"):
            copy_git_config(hostname, git_config)
            state.mark_task_complete("git_config")
        else:
            print("\n✓ Git config already copied (skipping)")

    # Sync S3 paths if configured (always do this for all init types)
    s3_sync_config = load_s3_config(s3_config)
    if not state.is_task_complete("s3_sync"):
        s3_results = sync_s3_paths(hostname, s3_sync_config, lock)
        all_results.extend(s3_results)
        state.mark_task_complete("s3_sync")
    else:
        print("\n✓ S3 sync already complete (skipping)")

    # Setup S3 backups if configured
    if not state.is_task_complete("s3_backups"):
        backup_results = setup_s3_backups(hostname, s3_sync_config, lock)
        all_results.extend(backup_results)
        state.mark_task_complete("s3_backups")
    else:
        print("\n✓ S3 backups already configured (skipping)")

    # Execute initialization based on type
    if init_type == "containers":
        if not state.is_task_complete("containers"):
            container_results = initialize_containers(hostname, containers_config, lock, max_workers)
            all_results.extend(container_results)
            state.mark_task_complete("containers")
        else:
            print("\n✓ Containers already initialized (skipping)")

    elif init_type == "repos":
        if not state.is_task_complete("repos"):
            repo_results = initialize_repos(hostname, repos_config, use_ssh, lock)
            all_results.extend(repo_results)
            state.mark_task_complete("repos")
        else:
            print("\n✓ Repos already initialized (skipping)")

    elif init_type == "models":
        if not state.is_task_complete("models"):
            model_results = initialize_models(
                hostname, models_config, instance_config, lock, max_workers
            )
            all_results.extend(model_results)
            state.mark_task_complete("models")
        else:
            print("\n✓ Models already initialized (skipping)")

    elif init_type == "all":
        # Run all initialization types in parallel
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        with ThreadPoolExecutor(max_workers=3) as executor:
            # Submit all three initialization tasks to run concurrently
            futures = {}
            
            if not state.is_task_complete("containers"):
                futures[executor.submit(
                    initialize_containers, hostname, containers_config, lock, max_workers
                )] = "containers"
            else:
                print("\n✓ Containers already initialized (skipping)")
            
            if not state.is_task_complete("repos"):
                futures[executor.submit(
                    initialize_repos, hostname, repos_config, use_ssh, lock
                )] = "repos"
            else:
                print("\n✓ Repos already initialized (skipping)")
            
            if not state.is_task_complete("models"):
                futures[executor.submit(
                    initialize_models, hostname, models_config, instance_config, lock, max_workers
                )] = "models"
            else:
                print("\n✓ Models already initialized (skipping)")
            
            # Collect results as they complete
            for future in as_completed(futures):
                task_name = futures[future]
                try:
                    results = future.result()
                    all_results.extend(results)
                    state.mark_task_complete(task_name)
                except Exception as e:
                    print(f"✗ Error in {task_name} initialization: {e}")
                    state.mark_task_failed(task_name, str(e))
                    import traceback
                    traceback.print_exc()

    # Mark initialization as complete
    state.mark_complete()

    # Summary
    if all_results:
        print(f"\n{'=' * 60}")
        successful = sum(1 for _, success in all_results if success)
        print(f"✓ Initialization complete: {successful}/{len(all_results)} tasks succeeded")
        print(f"{'=' * 60}")
    else:
        print(f"\n{'=' * 60}")
        print("✓ Initialization complete (all tasks already done)")
        print(f"{'=' * 60}")


def init_existing_instance(
    hostname,
    init_type,
    instance_config_file="instance.json",
    repos_config="repos.json",
    models_config="models.json",
    containers_config="containers.json",
    s3_config="s3.json",
):
    """Initialize an existing instance by hostname using config."""
    from .config import load_instance_config

    print(f"\nInitializing existing instance: {hostname}")

    # Load instance config
    config = load_instance_config(instance_config_file)

    initialize_instance(
        hostname, init_type, config, repos_config, models_config, containers_config, s3_config
    )
