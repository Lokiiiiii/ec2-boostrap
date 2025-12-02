"""
SSH key management for private repository access.
"""

import subprocess
from pathlib import Path


def copy_ssh_keys(hostname, ssh_config):
    """Copy local SSH keys to remote instance based on config."""
    print("\n[Starting] Copy SSH keys for private repo access")

    ssh_dir = Path.home() / ".ssh"
    keys_to_copy = []

    # Get key names from config
    key_names = ssh_config.get("keys_to_copy", ["id_rsa", "id_ed25519", "id_ecdsa"])

    # Look for configured SSH keys
    for key_name in key_names:
        private_key = ssh_dir / key_name
        public_key = ssh_dir / f"{key_name}.pub"

        if private_key.exists() and public_key.exists():
            keys_to_copy.append((private_key, public_key, key_name))

    if not keys_to_copy:
        print(f"✗ No SSH keys found in ~/.ssh/ (looked for: {', '.join(key_names)})")
        return False

    # Create .ssh directory on remote
    subprocess.run(["ssh", hostname, "mkdir -p ~/.ssh && chmod 700 ~/.ssh"], capture_output=True)

    # Copy each key pair
    for private_key, public_key, key_name in keys_to_copy:
        # Copy private key
        result = subprocess.run(
            ["scp", str(private_key), f"{hostname}:~/.ssh/{key_name}"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"✗ Failed to copy {key_name}")
            continue

        # Copy public key
        subprocess.run(
            ["scp", str(public_key), f"{hostname}:~/.ssh/{key_name}.pub"], capture_output=True
        )

        # Set correct permissions
        subprocess.run(
            ["ssh", hostname, f"chmod 600 ~/.ssh/{key_name} && chmod 644 ~/.ssh/{key_name}.pub"],
            capture_output=True,
        )

        print(f"✓ Copied {key_name}")

    # Configure SSH for GitHub (or other git hosts) from config
    github_config = ssh_config.get("github_config", {})
    gh_hostname = github_config.get("hostname", "github.com")
    gh_user = github_config.get("user", "git")
    strict_check = "yes" if github_config.get("strict_host_key_checking", False) else "no"

    # Build identity file lines
    identity_files = "\n    ".join([f"IdentityFile ~/.ssh/{key}" for _, _, key in keys_to_copy])

    ssh_config_cmd = f"""cat >> ~/.ssh/config << 'EOFCONFIG'
Host {gh_hostname}
    HostName {gh_hostname}
    User {gh_user}
    {identity_files}
    StrictHostKeyChecking {strict_check}
    UserKnownHostsFile=/dev/null
EOFCONFIG
chmod 600 ~/.ssh/config"""

    # Add GitHub SSH config
    subprocess.run(["ssh", hostname, ssh_config_cmd], capture_output=True)

    print(f"✓ [Complete] SSH keys copied and configured for {gh_hostname}")
    return True
