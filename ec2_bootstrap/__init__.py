"""
EC2 Bootstrap

A configuration-driven system for bootstrapping EC2 instances
with containers, models, and repositories.
"""

__version__ = "1.0.0"

# Re-export public API from submodules
from ec2_bootstrap.config import (
    load_containers_config,
    load_instance_config,
    load_models_config,
    load_repos_config,
    load_s3_config,
)
from ec2_bootstrap.ec2 import (
    get_latest_ami,
    launch_instance,
    update_ssh_config,
    setup_nvme_storage,
)
from ec2_bootstrap.containers.discovery import (
    get_dockerhub_tags,
    get_container_tags,
)
from ec2_bootstrap.models.discovery import (
    get_trending_vllm_models,
)
from ec2_bootstrap.repos import (
    clone_repositories,
    copy_git_config,
)
from ec2_bootstrap.s3.sync import (
    sync_s3_paths,
    setup_s3_backups,
)
from ec2_bootstrap.ssh import copy_ssh_keys
from ec2_bootstrap.initialize import (
    initialize_instance,
    init_existing_instance,
)
from ec2_bootstrap.state import InitializationState
from ec2_bootstrap.ssh_utils import (
    wait_for_ssh,
    run_ssh_with_retry,
    SSHConnectionError,
)

__all__ = [
    "__version__",
    # Config
    "load_instance_config",
    "load_containers_config",
    "load_models_config",
    "load_repos_config",
    "load_s3_config",
    # EC2
    "get_latest_ami",
    "launch_instance",
    "update_ssh_config",
    "setup_nvme_storage",
    # Containers
    "get_dockerhub_tags",
    "get_container_tags",
    # Models
    "get_trending_vllm_models",
    # Repos
    "clone_repositories",
    "copy_git_config",
    # S3
    "sync_s3_paths",
    "setup_s3_backups",
    # SSH
    "copy_ssh_keys",
    # Initialize
    "initialize_instance",
    "init_existing_instance",
    # State & SSH Utils
    "InitializationState",
    "wait_for_ssh",
    "run_ssh_with_retry",
    "SSHConnectionError",
]
