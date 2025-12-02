"""
NVMe storage configuration for Docker and HuggingFace cache.
"""

import subprocess


def setup_nvme_storage(hostname, instance_config):
    """Set up NVMe storage for Docker and HuggingFace cache."""
    print("\n[Starting] Configure NVMe storage")

    storage_config = instance_config.get("storage", {})
    ssh_config = instance_config.get("ssh", {})

    docker_root = storage_config.get("docker_root", "/opt/dlami/nvme/docker")
    hf_cache = storage_config.get("huggingface_cache", "/opt/dlami/nvme/huggingface")
    daemon_config_path = storage_config.get("docker_daemon_config_path", "/etc/docker/daemon.json")
    env_vars = storage_config.get(
        "environment_variables",
        {
            "HF_HOME": "/opt/dlami/nvme/huggingface",
            "HUGGINGFACE_HUB_CACHE": "/opt/dlami/nvme/huggingface",
        },
    )
    user = ssh_config.get("user", "ubuntu")

    # Build environment variable exports
    env_exports = "\n".join(
        [
            f"grep -q {key} ~/.bashrc || echo 'export {key}={value}' >> ~/.bashrc"
            for key, value in env_vars.items()
        ]
    )

    setup_script = f"""
# Create directories on NVMe
sudo mkdir -p {docker_root}
sudo mkdir -p {hf_cache}
sudo chown -R {user}:{user} {hf_cache}

# Stop Docker if running
sudo systemctl stop docker 2>/dev/null || true

# Backup existing Docker data if any
if [ -d /var/lib/docker ] && [ ! -L /var/lib/docker ]; then
    echo "Moving Docker data to NVMe..."
    sudo rsync -a /var/lib/docker/ {docker_root}/ 2>/dev/null || true
    sudo rm -rf /var/lib/docker
fi

# Create symlink for Docker
sudo ln -sf {docker_root} /var/lib/docker

# Configure Docker daemon
sudo mkdir -p $(dirname {daemon_config_path})
sudo tee {daemon_config_path} > /dev/null <<EOF
{{
  "data-root": "{docker_root}"
}}
EOF

# Start Docker
sudo systemctl start docker
sudo systemctl enable docker

# Move existing HuggingFace cache to NVMe if needed
if [ -d ~/.cache/huggingface ] && [ ! -L ~/.cache/huggingface ]; then
    echo "Moving HuggingFace cache to NVMe..."
    rsync -a ~/.cache/huggingface/ {hf_cache}/ 2>/dev/null || true
    rm -rf ~/.cache/huggingface
fi

# Set up HuggingFace cache directory
mkdir -p {hf_cache}
ln -sf {hf_cache} ~/.cache/huggingface

# Set environment variables
{env_exports}

echo "NVMe storage configured successfully"
"""

    result = subprocess.run(["ssh", hostname, setup_script], capture_output=True, text=True)

    if result.returncode == 0:
        print("✓ [Complete] NVMe storage configured")
        print(f"  - Docker root: {docker_root}")
        print(f"  - HuggingFace cache: {hf_cache}")
        return True
    else:
        print("✗ [Failed] NVMe storage setup")
        if result.stderr:
            print(f"  Error: {result.stderr[:200]}")
        return False
