"""Tests for configuration loading."""

import json

import pytest

from ec2_bootstrap.config.loaders import (
    load_containers_config,
    load_instance_config,
    load_models_config,
    load_repos_config,
    load_s3_config,
)


class TestConfigLoading:
    """Test configuration file loading."""

    def test_load_instance_config(self, tmp_path):
        """Test loading instance configuration."""
        config_file = tmp_path / "instance.json"
        config_data = {
            "region": "us-west-2",
            "ami": {"name_filter": "Deep Learning*", "owner": "amazon", "architecture": "x86_64"},
            "key_name": "test-key",
            "iam_instance_profile": {"arn": "arn:aws:iam::123456789012:instance-profile/TestRole"},
            "root_volume": {"size_gb": 100, "type": "gp3", "delete_on_termination": True},
            "tags": {"Name": "test-instance"},
            "ssh": {"user": "ubuntu"},
        }
        config_file.write_text(json.dumps(config_data))

        config = load_instance_config(str(config_file))

        assert config["region"] == "us-west-2"
        assert config["ami"]["name_filter"] == "Deep Learning*"
        assert config["key_name"] == "test-key"
        assert config["ssh"]["user"] == "ubuntu"

    def test_load_containers_config(self, tmp_path):
        """Test loading containers configuration."""
        config_file = tmp_path / "containers.json"
        config_data = {
            "containers": [
                {
                    "repository": "vllm/vllm-openai",
                    "tag_regex": "^v\\d+\\.\\d+\\.\\d+$",
                    "registry": "docker.io",
                    "count": 1,
                }
            ],
            "registries": {
                "docker.io": {"api_url": "https://hub.docker.com/v2/repositories", "page_size": 100}
            },
        }
        config_file.write_text(json.dumps(config_data))

        config = load_containers_config(str(config_file))

        assert len(config["containers"]) == 1
        assert config["containers"][0]["repository"] == "vllm/vllm-openai"
        assert "registries" in config
        assert "docker.io" in config["registries"]

    def test_load_models_config(self, tmp_path):
        """Test loading models configuration."""
        config_file = tmp_path / "models.json"
        config_data = {
            "models": ["TinyLlama/TinyLlama-1.1B-Chat-v1.0"],
            "discovery": {"enabled": True, "max_params": "1B", "limit": 10},
        }
        config_file.write_text(json.dumps(config_data))

        config = load_models_config(str(config_file))

        assert len(config["models"]) == 1
        assert config["models"][0] == "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
        assert config["discovery"]["enabled"] is True
        assert config["discovery"]["max_params"] == "1B"

    def test_load_repos_config(self, tmp_path):
        """Test loading repositories configuration."""
        config_file = tmp_path / "repos.json"
        config_data = {
            "repositories": ["vllm-project/vllm", "deepjavalibrary/djl-serving"],
            "workspace_path": "~/workspace",
            "github": {
                "ssh_url_template": "git@github.com:{repo}.git",
                "https_url_template": "https://github.com/{repo}.git",
            },
        }
        config_file.write_text(json.dumps(config_data))

        config = load_repos_config(str(config_file))

        assert len(config["repositories"]) == 2
        assert config["workspace_path"] == "~/workspace"
        assert "github" in config

    def test_load_containers_config_with_defaults(self, tmp_path):
        """Test containers config returns defaults when file missing."""
        config = load_containers_config(str(tmp_path / "nonexistent.json"))

        assert config["containers"] == []
        assert config["registries"] == {}

    def test_load_models_config_with_defaults(self, tmp_path):
        """Test models config returns defaults when file missing."""
        config = load_models_config(str(tmp_path / "nonexistent.json"))

        assert config["models"] == []
        assert config["discovery"] == {}

    def test_load_repos_config_with_defaults(self, tmp_path):
        """Test repos config returns defaults when file missing."""
        config = load_repos_config(str(tmp_path / "nonexistent.json"))

        assert config["repositories"] == []
        assert config["workspace_path"] == "~/workspace"
        assert config["github"] == {}

    def test_load_instance_config_missing_file(self):
        """Test loading instance config when file doesn't exist."""
        import sys

        from ec2_bootstrap.config.loaders import load_instance_config

        with pytest.raises(SystemExit):
            load_instance_config("nonexistent_file.json")

    def test_load_instance_config_invalid_json(self, tmp_path):
        """Test loading instance config with invalid JSON."""
        import sys

        from ec2_bootstrap.config.loaders import load_instance_config

        config_file = tmp_path / "invalid.json"
        config_file.write_text("{ invalid json }")

        with pytest.raises(SystemExit):
            load_instance_config(str(config_file))

    def test_load_s3_config(self, tmp_path):
        """Test loading S3 configuration."""
        config_file = tmp_path / "s3.json"
        config_data = {
            "sync_mappings": [
                {
                    "s3_uri": "s3://my-bucket/models/*",
                    "local_path": "/opt/dlami/nvme/models",
                }
            ],
            "backup_mappings": [
                {
                    "local_path": "/opt/dlami/nvme/checkpoints",
                    "s3_uri": "s3://my-bucket/backups/checkpoints/",
                    "schedule": "hourly",
                    "enabled": True,
                }
            ],
        }
        config_file.write_text(json.dumps(config_data))

        config = load_s3_config(str(config_file))

        assert len(config["sync_mappings"]) == 1
        assert config["sync_mappings"][0]["s3_uri"] == "s3://my-bucket/models/*"
        assert config["sync_mappings"][0]["local_path"] == "/opt/dlami/nvme/models"
        assert len(config["backup_mappings"]) == 1
        assert config["backup_mappings"][0]["schedule"] == "hourly"

    def test_load_s3_config_with_defaults(self, tmp_path):
        """Test S3 config returns defaults when file missing."""
        config = load_s3_config(str(tmp_path / "nonexistent.json"))

        assert config["sync_mappings"] == []
