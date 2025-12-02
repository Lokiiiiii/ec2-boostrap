"""
Configuration loaders for EC2 launcher.

Handles loading and validation of JSON configuration files.
"""

import json
import sys
from typing import Dict, Any

from ec2_bootstrap.config.validator import (
    validate_config,
    print_validation_errors,
    add_version_to_config,
)


def load_instance_config(config_file="instance.json", validate=True):
    """Load instance configuration from config file."""
    try:
        with open(config_file, "r") as f:
            config = json.load(f)
        
        # Add version if missing (backward compatibility)
        config = add_version_to_config(config, 'instance')
        
        # Validate if requested
        if validate:
            is_valid, errors = validate_config(config, 'instance', strict=False)
            if not is_valid:
                print_validation_errors(errors, 'instance')
                print('Warning: Config validation failed, continuing anyway...')
        
        return config
    except Exception as e:
        print(f"Error: Could not load instance config ({e})")
        sys.exit(1)


def load_containers_config(config_file="containers.json", validate=True):
    """Load container configuration from config file."""
    try:
        with open(config_file, "r") as f:
            config = json.load(f)
        
        config = add_version_to_config(config, 'containers')
        
        if validate:
            is_valid, errors = validate_config(config, 'containers', strict=False)
            if not is_valid:
                print_validation_errors(errors, 'containers')
        
        return config
    except Exception as e:
        print(f"Warning: Could not load containers config ({e})")
        return {"version": "1.0", "containers": [], "registries": {}}


def load_models_config(config_file="models.json", validate=True):
    """Load model configuration from config file."""
    try:
        with open(config_file, "r") as f:
            config = json.load(f)
        
        config = add_version_to_config(config, 'models')
        
        if validate:
            is_valid, errors = validate_config(config, 'models', strict=False)
            if not is_valid:
                print_validation_errors(errors, 'models')
        
        return config
    except Exception as e:
        print(f"Warning: Could not load models config ({e})")
        return {"version": "1.0", "models": [], "discovery": {}}


def load_repos_config(config_file="repos.json", validate=True):
    """Load repository configuration from config file."""
    try:
        with open(config_file, "r") as f:
            config = json.load(f)
        
        config = add_version_to_config(config, 'repos')
        
        if validate:
            is_valid, errors = validate_config(config, 'repos', strict=False)
            if not is_valid:
                print_validation_errors(errors, 'repos')
        
        return config
    except Exception as e:
        print(f"Warning: Could not load repos config ({e})")
        return {"version": "1.0", "repositories": [], "workspace_path": "~/workspace", "github": {}}


def load_s3_config(config_file="s3.json", validate=True):
    """Load S3 sync configuration from config file."""
    try:
        with open(config_file, "r") as f:
            config = json.load(f)
        
        config = add_version_to_config(config, 's3')
        
        if validate:
            is_valid, errors = validate_config(config, 's3', strict=False)
            if not is_valid:
                print_validation_errors(errors, 's3')
        
        return config
    except Exception as e:
        print(f"Warning: Could not load S3 config ({e})")
        return {"version": "1.0", "sync_mappings": []}
