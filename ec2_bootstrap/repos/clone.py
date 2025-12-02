"""
Git repository operations - cloning and workspace management.
"""

import subprocess


def clone_repositories(hostname, repos_config, use_ssh=False, lock=None):
    """
    Clone GitHub repositories to the instance.

    Args:
        hostname: SSH hostname of the instance
        repos_config: Repository configuration dict
        use_ssh: Whether to use SSH URLs (requires SSH keys)
        lock: Threading lock for synchronized output

    Returns:
        List of (description, success) tuples
    """
    repos = repos_config.get("repositories", [])
    workspace_path = repos_config.get("workspace_path", "~/workspace")
    github_config = repos_config.get("github", {})
    ssh_url_template = github_config.get("ssh_url_template", "git@github.com:{repo}.git")
    https_url_template = github_config.get("https_url_template", "https://github.com/{repo}.git")

    if not repos:
        print("No repositories to clone")
        return []

    # Create workspace directory first
    print(f"\n[Starting] Create workspace directory at {workspace_path}")
    subprocess.run(["ssh", hostname, f"mkdir -p {workspace_path}"], capture_output=True)
    print("✓ [Complete] Create workspace directory")

    results = []

    for repo in repos:
        repo_name = repo.split("/")[-1]
        git_url = (
            ssh_url_template.format(repo=repo) if use_ssh else https_url_template.format(repo=repo)
        )

        description = f"Clone {repo}"

        if lock:
            with lock:
                print(f"\n[Starting] {description}")
        else:
            print(f"\n[Starting] {description}")

        result = subprocess.run(
            ["ssh", hostname, f"cd {workspace_path} && git clone {git_url} {repo_name}"],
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

        # Add additional remote if configured
        if success:
            remote_results = add_git_remote(
                hostname, repo, repo_name, workspace_path, repos_config, use_ssh, lock
            )
            results.extend(remote_results)

            # Pull LFS files if configured
            lfs_results = pull_git_lfs(
                hostname, repo, repo_name, workspace_path, repos_config, lock
            )
            results.extend(lfs_results)

    return results


def add_git_remote(hostname, repo, repo_name, workspace_path, repos_config, use_ssh, lock):
    """
    Add additional git remote for a repository (e.g., personal fork).
    Attempts to add remote for all repos - gracefully handles failures if fork doesn't exist.

    Args:
        hostname: SSH hostname of the instance
        repo: Original repository (e.g., "org/repo")
        repo_name: Local directory name
        workspace_path: Workspace directory path
        repos_config: Repository configuration dict
        use_ssh: Whether to use SSH URLs
        lock: Threading lock for synchronized output

    Returns:
        List of (description, success) tuples
    """
    remotes_config = repos_config.get("additional_remotes", {})

    if not remotes_config.get("enabled", False):
        return []

    github_handle = remotes_config.get("github_handle")
    remote_name = remotes_config.get("remote_name", "fork")

    if not github_handle:
        return []

    # Build fork URL
    github_config = repos_config.get("github", {})
    ssh_url_template = github_config.get("ssh_url_template", "git@github.com:{repo}.git")
    https_url_template = github_config.get("https_url_template", "https://github.com:{repo}.git")

    # Replace org with github handle
    fork_repo = f"{github_handle}/{repo.split('/')[-1]}"
    fork_url = (
        ssh_url_template.format(repo=fork_repo)
        if use_ssh
        else https_url_template.format(repo=fork_repo)
    )

    description = f"Add remote '{remote_name}' for {repo}"

    if lock:
        with lock:
            print(f"\n[Starting] {description}")
    else:
        print(f"\n[Starting] {description}")

    # Add remote
    result = subprocess.run(
        [
            "ssh",
            hostname,
            f"cd {workspace_path}/{repo_name} && git remote add {remote_name} {fork_url}",
        ],
        capture_output=True,
        text=True,
    )

    success = result.returncode == 0

    if lock:
        with lock:
            if success:
                print(f"✓ [Complete] {description}")
            else:
                # Gracefully handle missing forks - just log as info, not error
                print(f"  [Skipped] {description} (fork may not exist)")
    else:
        if success:
            print(f"✓ [Complete] {description}")
        else:
            # Gracefully handle missing forks - just log as info, not error
            print(f"  [Skipped] {description} (fork may not exist)")

    return [(description, success)]


def pull_git_lfs(hostname, repo, repo_name, workspace_path, repos_config, lock):
    """
    Pull Git LFS files for a repository.
    Always attempts LFS pull - gracefully handles repos without LFS.

    Args:
        hostname: SSH hostname of the instance
        repo: Original repository (e.g., "org/repo")
        repo_name: Local directory name
        workspace_path: Workspace directory path
        repos_config: Repository configuration dict (unused, for consistency)
        lock: Threading lock for synchronized output

    Returns:
        List of (description, success) tuples
    """
    description = f"Pull Git LFS files for {repo}"

    if lock:
        with lock:
            print(f"\n[Starting] {description}")
    else:
        print(f"\n[Starting] {description}")

    # Pull LFS files - will succeed even if repo has no LFS files
    result = subprocess.run(
        ["ssh", hostname, f"cd {workspace_path}/{repo_name} && git lfs pull"],
        capture_output=True,
        text=True,
    )

    success = result.returncode == 0

    if lock:
        with lock:
            if success:
                print(f"✓ [Complete] {description}")
            else:
                # Gracefully handle repos without LFS
                print(f"  [Skipped] {description} (no LFS files or LFS not installed)")
    else:
        if success:
            print(f"✓ [Complete] {description}")
        else:
            # Gracefully handle repos without LFS
            print(f"  [Skipped] {description} (no LFS files or LFS not installed)")

    return [(description, success)]
