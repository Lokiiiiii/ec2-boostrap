"""Pytest configuration and fixtures."""

import pytest


@pytest.fixture
def sample_instance_config():
    """Sample instance configuration for testing."""
    return {
        "region": "us-west-2",
        "ami": {
            "name_filter": "Deep Learning*PyTorch*Ubuntu*",
            "owner": "amazon",
            "architecture": "x86_64",
        },
        "key_name": "test-key",
        "iam_instance_profile": {"arn": "arn:aws:iam::123456789012:instance-profile/TestRole"},
        "root_volume": {"size_gb": 100, "type": "gp3", "delete_on_termination": True},
        "tags": {"Name": "test-instance"},
        "ssh": {
            "copy_keys_for_private_repos": True,
            "user": "ubuntu",
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "keys_to_copy": ["id_rsa", "id_ed25519"],
            "github_config": {
                "hostname": "github.com",
                "user": "git",
                "strict_host_key_checking": False,
            },
        },
        "storage": {
            "docker_root": "/opt/dlami/nvme/docker",
            "huggingface_cache": "/opt/dlami/nvme/huggingface",
            "docker_daemon_config_path": "/etc/docker/daemon.json",
            "environment_variables": {
                "HF_HOME": "/opt/dlami/nvme/huggingface",
                "HUGGINGFACE_HUB_CACHE": "/opt/dlami/nvme/huggingface",
            },
        },
        "initialization": {"ssh_ready_wait_seconds": 10, "max_parallel_workers": 10},
    }


@pytest.fixture
def sample_containers_config():
    """Sample containers configuration for testing."""
    return {
        "containers": [
            {
                "repository": "vllm/vllm-openai",
                "tag_regex": "^v\\d+\\.\\d+\\.\\d+$",
                "registry": "docker.io",
                "count": 1,
            }
        ],
        "registries": {
            "docker.io": {
                "api_url": "https://hub.docker.com/v2/repositories",
                "page_size": 100,
                "timeout_seconds": 10,
            }
        },
    }


@pytest.fixture
def sample_models_config():
    """Sample models configuration for testing."""
    return {
        "models": ["TinyLlama/TinyLlama-1.1B-Chat-v1.0"],
        "discovery": {
            "enabled": True,
            "max_params": "1B",
            "limit": 10,
            "url": "https://huggingface.co/models",
            "api_url": "https://huggingface.co/api/models",
            "api_params": {"sort": "downloads", "limit": 100, "filter": "text-generation"},
            "filters": {
                "exclude_keywords": ["gguf", "gptq", "awq", "bnb", "2b", "3b", "7b"],
                "include_sizes": ["1b", "0.5b", "500m"],
            },
            "page_load_wait_seconds": 8,
        },
    }


@pytest.fixture
def sample_repos_config():
    """Sample repositories configuration for testing."""
    return {
        "repositories": ["vllm-project/vllm", "deepjavalibrary/djl-serving"],
        "workspace_path": "~/workspace",
        "github": {
            "ssh_url_template": "git@github.com:{repo}.git",
            "https_url_template": "https://github.com/{repo}.git",
        },
    }
