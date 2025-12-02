"""
Unit tests for schema validation.
"""

import json
import pytest
from pathlib import Path

from ec2_bootstrap.config.validator import (
    validate_config,
    validate_config_file,
    add_version_to_config,
    get_schema_path,
    load_schema,
    parse_version,
    CURRENT_SCHEMA_VERSION,
)


class TestSchemaValidation:
    """Test schema validation functionality."""

    def test_valid_repos_config(self):
        """Test validation of valid repos config."""
        config = {
            "version": "1.0",
            "repositories": ["org/repo1", "org/repo2"],
            "workspace_path": "~/workspace",
        }
        is_valid, errors = validate_config(config, "repos")
        assert is_valid
        assert len(errors) == 0

    def test_invalid_repos_config_bad_pattern(self):
        """Test validation catches invalid repository pattern."""
        config = {
            "version": "1.0",
            "repositories": ["invalid-repo-name"],  # Missing org/
        }
        is_valid, errors = validate_config(config, "repos")
        assert not is_valid
        assert len(errors) > 0

    def test_valid_containers_config(self):
        """Test validation of valid containers config."""
        config = {
            "version": "1.0",
            "containers": [
                {
                    "repository": "vllm/vllm-openai",
                    "tag_regex": "^v\\d+\\.\\d+\\.\\d+$",
                    "registry": "docker.io",
                    "count": 1,
                }
            ],
        }
        is_valid, errors = validate_config(config, "containers")
        assert is_valid
        assert len(errors) == 0

    def test_invalid_containers_config_missing_required(self):
        """Test validation catches missing required fields."""
        config = {
            "version": "1.0",
            "containers": [
                {
                    "repository": "vllm/vllm-openai",
                    # Missing tag_regex and registry
                }
            ],
        }
        is_valid, errors = validate_config(config, "containers")
        assert not is_valid
        assert len(errors) >= 2  # At least 2 missing fields

    def test_valid_models_config(self):
        """Test validation of valid models config."""
        config = {
            "version": "1.0",
            "models": ["org/model-1", "org/model-2"],
            "discovery": {"enabled": True, "max_params": "1B", "limit": 10},
        }
        is_valid, errors = validate_config(config, "models")
        assert is_valid
        assert len(errors) == 0

    def test_valid_instance_config(self):
        """Test validation of valid instance config."""
        config = {
            "version": "1.0",
            "region": "us-west-2",
            "ami": {
                "name_filter": "Deep Learning*",
                "owner": "amazon",
                "architecture": "x86_64",
            },
            "key_name": "my-key",
        }
        is_valid, errors = validate_config(config, "instance")
        assert is_valid
        assert len(errors) == 0

    def test_invalid_instance_config_bad_region(self):
        """Test validation catches invalid region format."""
        config = {
            "version": "1.0",
            "region": "invalid-region",  # Wrong format
            "ami": {"name_filter": "Deep Learning*", "owner": "amazon"},
            "key_name": "my-key",
        }
        is_valid, errors = validate_config(config, "instance")
        assert not is_valid
        assert any("region" in err.lower() for err in errors)

    def test_valid_s3_config(self):
        """Test validation of valid S3 config."""
        config = {
            "version": "1.0",
            "sync_mappings": [
                {"s3_uri": "s3://bucket/path", "local_path": "/opt/data"}
            ],
            "backup_mappings": [
                {
                    "local_path": "/opt/checkpoints",
                    "s3_uri": "s3://bucket/backups/",
                    "schedule": "hourly",
                    "enabled": True,
                }
            ],
        }
        is_valid, errors = validate_config(config, "s3")
        assert is_valid
        assert len(errors) == 0

    def test_invalid_s3_config_bad_uri(self):
        """Test validation catches invalid S3 URI."""
        config = {
            "version": "1.0",
            "sync_mappings": [
                {"s3_uri": "not-an-s3-uri", "local_path": "/opt/data"}
            ],
        }
        is_valid, errors = validate_config(config, "s3")
        assert not is_valid
        assert len(errors) > 0

    def test_add_version_to_config(self):
        """Test adding version to config without one."""
        config = {"repositories": []}
        updated = add_version_to_config(config, "repos")
        assert "version" in updated
        assert updated["version"] == CURRENT_SCHEMA_VERSION

    def test_add_version_preserves_existing(self):
        """Test that existing version is not overwritten."""
        config = {"version": "2.0", "repositories": []}
        updated = add_version_to_config(config, "repos")
        assert updated["version"] == "2.0"

    def test_unsupported_version(self):
        """Test validation fails for unsupported version."""
        config = {"version": "99.0", "repositories": []}
        is_valid, errors = validate_config(config, "repos")
        assert not is_valid
        assert any("unsupported" in err.lower() for err in errors)

    def test_schema_path_exists(self):
        """Test that schema files exist."""
        for config_type in ["instance", "containers", "models", "repos", "s3"]:
            schema_path = get_schema_path(config_type, "1.0")
            assert schema_path.exists(), f"Schema not found: {schema_path}"

    def test_load_schema(self):
        """Test loading schema file."""
        schema = load_schema("repos", "1.0")
        assert "$schema" in schema
        assert "properties" in schema
        assert "version" in schema["properties"]

    def test_validation_without_jsonschema(self, monkeypatch):
        """Test graceful handling when jsonschema not installed."""
        import ec2_bootstrap.config.validator as validator
        monkeypatch.setattr(validator, "JSONSCHEMA_AVAILABLE", False)
        
        config = {"version": "1.0", "repositories": []}
        is_valid, errors = validate_config(config, "repos")
        assert is_valid  # Should pass without validation
        assert len(errors) == 0


class TestConfigFileValidation:
    """Test validation of actual config files."""

    def test_validate_config_file(self, tmp_path):
        """Test validating a config file."""
        config_file = tmp_path / "test.json"
        config = {
            "version": "1.0",
            "repositories": ["org/repo"],
        }
        config_file.write_text(json.dumps(config))
        
        is_valid, errors = validate_config_file(str(config_file), "repos")
        assert is_valid
        assert len(errors) == 0

    def test_validate_invalid_json(self, tmp_path):
        """Test handling of invalid JSON."""
        config_file = tmp_path / "invalid.json"
        config_file.write_text("not valid json{")
        
        is_valid, errors = validate_config_file(str(config_file), "repos")
        assert not is_valid
        assert len(errors) > 0

    def test_validate_missing_file(self):
        """Test handling of missing file."""
        is_valid, errors = validate_config_file("nonexistent.json", "repos")
        assert not is_valid
        assert len(errors) > 0


class TestSchemaFeatures:
    """Test specific schema features."""

    def test_enum_validation(self):
        """Test enum field validation."""
        config = {
            "version": "1.0",
            "region": "us-west-2",
            "ami": {
                "name_filter": "Deep Learning*",
                "owner": "amazon",
                "architecture": "invalid-arch",  # Not in enum
            },
            "key_name": "my-key",
        }
        is_valid, errors = validate_config(config, "instance")
        assert not is_valid

    def test_pattern_validation(self):
        """Test regex pattern validation."""
        config = {
            "version": "1.0",
            "sync_mappings": [
                {"s3_uri": "s3://bucket/path", "local_path": "relative/path"}  # Must start with /
            ],
        }
        is_valid, errors = validate_config(config, "s3")
        assert not is_valid

    def test_minimum_validation(self):
        """Test minimum value validation."""
        config = {
            "version": "1.0",
            "containers": [
                {
                    "repository": "vllm/vllm-openai",
                    "tag_regex": "^v\\d+$",
                    "registry": "docker.io",
                    "count": 0,  # Minimum is 1
                }
            ],
        }
        is_valid, errors = validate_config(config, "containers")
        assert not is_valid

    def test_array_items_validation(self):
        """Test array items validation."""
        config = {
            "version": "1.0",
            "models": [
                "valid/model",
                "invalid-model-format",  # Missing org/
            ],
        }
        is_valid, errors = validate_config(config, "models")
        assert not is_valid


class TestMajorVersionAlignment:
    """Test major version alignment strategy."""

    def test_parse_version_simple(self):
        """Test parsing simple version format."""
        major, minor = parse_version("1.0")
        assert major == 1
        assert minor == 0

    def test_parse_version_with_patch(self):
        """Test parsing version with patch number."""
        major, minor = parse_version("1.0.0")
        assert major == 1
        assert minor == 0

    def test_parse_version_with_minor(self):
        """Test parsing version with minor number."""
        major, minor = parse_version("1.5")
        assert major == 1
        assert minor == 5

    def test_parse_version_full_semver(self):
        """Test parsing full semantic version."""
        major, minor = parse_version("2.3.7")
        assert major == 2
        assert minor == 3

    def test_version_1_0_validates(self):
        """Test that version 1.0 validates correctly."""
        config = {
            "version": "1.0",
            "repositories": ["org/repo"],
        }
        is_valid, errors = validate_config(config, "repos")
        assert is_valid
        assert len(errors) == 0

    def test_version_1_0_0_validates(self):
        """Test that version 1.0.0 validates (same as 1.0)."""
        config = {
            "version": "1.0.0",
            "repositories": ["org/repo"],
        }
        is_valid, errors = validate_config(config, "repos")
        assert is_valid
        assert len(errors) == 0

    def test_version_1_5_validates(self):
        """Test that version 1.5 validates (same major version)."""
        config = {
            "version": "1.5",
            "repositories": ["org/repo"],
        }
        is_valid, errors = validate_config(config, "repos")
        assert is_valid
        assert len(errors) == 0

    def test_version_1_5_0_validates(self):
        """Test that version 1.5.0 validates (same major version)."""
        config = {
            "version": "1.5.0",
            "repositories": ["org/repo"],
        }
        is_valid, errors = validate_config(config, "repos")
        assert is_valid
        assert len(errors) == 0

    def test_version_2_0_fails(self):
        """Test that version 2.0 fails (unsupported major version)."""
        config = {
            "version": "2.0",
            "repositories": ["org/repo"],
        }
        is_valid, errors = validate_config(config, "repos")
        assert not is_valid
        assert any("major version" in err.lower() for err in errors)

    def test_schema_path_uses_major_version(self):
        """Test that schema path uses major version only."""
        path_1_0 = get_schema_path("repos", "1.0")
        path_1_5 = get_schema_path("repos", "1.5")
        path_1_0_0 = get_schema_path("repos", "1.0.0")
        
        # All should point to the same schema file
        assert path_1_0 == path_1_5
        assert path_1_0 == path_1_0_0
        assert "v10.schema.json" in str(path_1_0)

    def test_invalid_version_format(self):
        """Test handling of invalid version format."""
        config = {
            "version": "invalid",
            "repositories": ["org/repo"],
        }
        is_valid, errors = validate_config(config, "repos")
        assert not is_valid
        assert any("invalid version format" in err.lower() for err in errors)

    def test_all_config_types_support_version_variants(self):
        """Test that all config types support version variants."""
        test_configs = {
            "repos": {"repositories": ["org/repo"]},
            "containers": {
                "containers": [
                    {
                        "repository": "vllm/vllm-openai",
                        "tag_regex": "^v\\d+$",
                        "registry": "docker.io",
                    }
                ]
            },
            "models": {"models": ["org/model"]},
            "instance": {
                "region": "us-west-2",
                "ami": {"name_filter": "Deep*", "owner": "amazon"},
                "key_name": "key",
            },
            "s3": {"sync_mappings": []},
        }
        
        for config_type, base_config in test_configs.items():
            for version in ["1.0", "1.0.0", "1.5", "1.9.9"]:
                config = {"version": version, **base_config}
                is_valid, errors = validate_config(config, config_type)
                assert is_valid, f"{config_type} failed for version {version}: {errors}"
