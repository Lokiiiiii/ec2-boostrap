"""
JSON Schema validation for configuration files.

Provides version-aware schema validation with helpful error messages.

Versioning Strategy:
- Schema major version aligns with package major version
- Package 1.x.x uses schema version "1.0"
- Minor/patch package updates don't require config changes
- Schema version only changes on breaking config changes
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import jsonschema
    from jsonschema import Draft7Validator, validators
    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False


# Current schema versions (aligned with package major version)
# Package 1.x.x -> Schema "1.0"
CURRENT_SCHEMA_VERSION = '1.0'

# Supported schema major versions for each config type
SUPPORTED_MAJOR_VERSIONS = {
    'instance': [1],
    'containers': [1],
    'models': [1],
    'repos': [1],
    's3': [1],
}


def parse_version(version: str) -> Tuple[int, int]:
    """
    Parse version string into (major, minor) tuple.
    
    Supports formats: "1.0", "1.0.0", "1"
    Returns: (major, minor)
    """
    parts = version.split('.')
    major = int(parts[0])
    minor = int(parts[1]) if len(parts) > 1 else 0
    return major, minor


def get_schema_path(config_type: str, version: str) -> Path:
    """
    Get path to schema file for given config type and version.
    
    Uses major version only for schema lookup since minor/patch versions
    within the same major version are compatible.
    """
    # Schemas are colocated with their owning modules
    base_dir = Path(__file__).parent.parent  # ec2_bootstrap/
    
    # Map config types to their module directories
    module_map = {
        'instance': 'ec2',
        'containers': 'containers',
        'models': 'models',
        'repos': 'repos',
        's3': 's3',
    }
    
    module_dir = module_map.get(config_type)
    if not module_dir:
        raise ValueError(f'Unknown config type: {config_type}')
    
    # Extract major version for schema lookup
    major, _ = parse_version(version)
    
    # Schema files use format: config-v10.schema.json (major version only)
    return base_dir / module_dir / f'{config_type}-v{major}0.schema.json'


def load_schema(config_type: str, version: str) -> Dict[str, Any]:
    """Load JSON schema for given config type and version."""
    schema_path = get_schema_path(config_type, version)
    
    if not schema_path.exists():
        raise FileNotFoundError(f'Schema not found: {schema_path}')
    
    with open(schema_path) as f:
        return json.load(f)


def validate_config(
    config: Dict[str, Any],
    config_type: str,
    strict: bool = False
) -> Tuple[bool, List[str]]:
    """
    Validate configuration against its schema.
    
    Uses major version alignment: configs with version "1.0", "1.0.0", "1.1", etc.
    all validate against the same schema (major version 1).
    
    Args:
        config: Configuration dictionary to validate
        config_type: Type of config (instance, containers, models, repos, s3)
        strict: If True, fail on validation errors. If False, return warnings.
    
    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    if not JSONSCHEMA_AVAILABLE:
        if strict:
            print('Warning: jsonschema not installed, skipping validation')
            print('Install with: pip install jsonschema')
        return True, []
    
    # Get version from config, default to current version
    version = config.get('version', CURRENT_SCHEMA_VERSION)
    
    # Parse and validate major version
    try:
        major, minor = parse_version(version)
    except (ValueError, IndexError) as e:
        return False, [f'Invalid version format: {version}. Expected format: "1.0" or "1.0.0"']
    
    # Check if major version is supported
    supported_majors = SUPPORTED_MAJOR_VERSIONS.get(config_type, [])
    if major not in supported_majors:
        error = f'Unsupported {config_type} config major version: {major}'
        supported = ', '.join(str(v) for v in supported_majors)
        error += f'\nSupported major versions: {supported}'
        error += f'\n(Minor/patch versions within major version {major} are compatible)'
        return False, [error]
    
    # Load schema (uses major version only)
    try:
        schema = load_schema(config_type, version)
    except FileNotFoundError as e:
        return False, [str(e)]
    
    # Validate
    validator = Draft7Validator(schema)
    errors = []
    
    for error in validator.iter_errors(config):
        # Format error message with path
        path = '.'.join(str(p) for p in error.path) if error.path else 'root'
        message = f'{path}: {error.message}'
        errors.append(message)
    
    return len(errors) == 0, errors


def validate_config_file(
    config_path: str,
    config_type: str,
    strict: bool = False
) -> Tuple[bool, List[str]]:
    """
    Load and validate a configuration file.
    
    Args:
        config_path: Path to config file
        config_type: Type of config (instance, containers, models, repos, s3)
        strict: If True, fail on validation errors
    
    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    try:
        with open(config_path) as f:
            config = json.load(f)
    except Exception as e:
        return False, [f'Failed to load config: {e}']
    
    return validate_config(config, config_type, strict)


def print_validation_errors(errors: List[str], config_type: str):
    """Print formatted validation errors."""
    print(f'\n❌ Validation errors in {config_type} configuration:')
    for i, error in enumerate(errors, 1):
        print(f'  {i}. {error}')
    print()


def add_version_to_config(config: Dict[str, Any], config_type: str) -> Dict[str, Any]:
    """Add version field to config if missing."""
    if 'version' not in config:
        config['version'] = CURRENT_SCHEMA_VERSION
    return config


def migrate_config(
    config: Dict[str, Any],
    config_type: str,
    from_version: str,
    to_version: str
) -> Dict[str, Any]:
    """
    Migrate configuration from one version to another.
    
    Args:
        config: Configuration to migrate
        config_type: Type of config
        from_version: Source version
        to_version: Target version
    
    Returns:
        Migrated configuration
    """
    # For now, no migrations needed (only v1.0 exists)
    # Future migrations would be implemented here
    
    if from_version == to_version:
        return config
    
    # Example migration (not yet implemented):
    # if config_type == 'instance' and from_version == '1.0' and to_version == '2.0':
    #     config = _migrate_instance_v1_to_v2(config)
    
    raise NotImplementedError(
        f'Migration from {from_version} to {to_version} not implemented for {config_type}'
    )


def get_schema_url(config_type: str, version: str) -> str:
    """
    Get public URL for schema (for $schema field in configs).
    
    Uses major version only since minor/patch versions are compatible.
    """
    # Map config types to their module directories
    module_map = {
        'instance': 'ec2',
        'containers': 'containers',
        'models': 'models',
        'repos': 'repos',
        's3': 's3',
    }
    
    module_dir = module_map.get(config_type, config_type)
    major, _ = parse_version(version)
    
    # This would point to your GitHub repo or docs site
    base_url = 'https://raw.githubusercontent.com/yourorg/ec2-bootstrap/main'
    return f'{base_url}/ec2_bootstrap/{module_dir}/{config_type}-v{major}0.schema.json'
