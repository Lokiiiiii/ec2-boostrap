# Configuration Schema Versioning

## Overview

EC2 Bootstrap uses JSON Schema for configuration validation and versioning. This ensures backward compatibility, clear migration paths, and helpful validation errors.

## Versioning Strategy: Major Version Alignment

**Schema major versions align with package major versions:**

- Package **1.x.x** → Schema version **"1.0"**
- Package **2.x.x** → Schema version **"2.0"**
- Package **3.x.x** → Schema version **"3.0"**

### Key Principles

1. **Schema version changes only on breaking config changes**
   - Adding/removing required fields
   - Changing field types
   - Removing fields
   - Changing validation rules

2. **Minor/patch package updates don't require config changes**
   - Package 1.0.0 → 1.5.0: configs remain valid
   - Package 1.5.0 → 1.9.9: configs remain valid
   - Package 1.9.9 → 2.0.0: may require config updates

3. **All minor/patch versions within a major version are compatible**
   - Version "1.0", "1.0.0", "1.1" all validate against the same schema
   - Validator uses major version only for schema lookup

### Benefits

- **Clear upgrade signal**: Major version bump = potential config changes
- **Stability**: Minor/patch releases never break configs
- **Simple mental model**: "Same major version = configs work"
- **Flexibility**: Can release 1.1.0, 1.2.0 without forcing config updates

## Design Principles

### 1. **Versioned JSON (Not YAML)**

We chose to stay with JSON and add explicit versioning rather than switching to K8s-style YAML:

**Why JSON?**
- Zero migration burden for existing users
- Simpler parsing (stdlib only)
- No new dependencies (jsonschema is optional)
- Lighter weight for a "run once" provisioning tool

**Why Not YAML?**
- K8s-style declarative configs are designed for continuous reconciliation systems
- EC2 Bootstrap is a one-time provisioning tool, not a state management system
- YAML adds complexity without proportional benefit for this use case

### 2. **Schema-First Validation**

Each config type has a versioned JSON Schema that defines:
- Required fields
- Data types and formats
- Validation patterns (regex)
- Enums and constraints
- Default values
- Field descriptions

### 3. **Backward Compatibility**

Configs without a `version` field automatically default to "1.0" for backward compatibility. Existing configs work without modification.

## Configuration Structure

### Adding Version to Configs

```json
{
  "version": "1.0",
  "repositories": ["org/repo1", "org/repo2"],
  "workspace_path": "~/workspace"
}
```

### Optional: IDE Validation

Add `$schema` field for real-time validation in VSCode/PyCharm:

```json
{
  "$schema": "https://raw.githubusercontent.com/yourorg/ec2-bootstrap/main/ec2_bootstrap/repos/repos-v10.schema.json",
  "version": "1.0",
  "repositories": ["org/repo1"]
}
```

## Schema Files

Schemas are colocated with their owning modules for better organization:

- `ec2_bootstrap/ec2/instance-v10.schema.json` - EC2 instance configuration (v1.0)
- `ec2_bootstrap/containers/containers-v10.schema.json` - Docker container configuration (v1.0)
- `ec2_bootstrap/models/models-v10.schema.json` - HuggingFace model configuration (v1.0)
- `ec2_bootstrap/repos/repos-v10.schema.json` - GitHub repository configuration (v1.0)
- `ec2_bootstrap/s3/s3-v10.schema.json` - S3 sync configuration (v1.0)

Note: Version dots are removed in filenames (1.0 → v10, 2.0 → v20)

**Design Principle**: Each schema lives with the code that uses it, making ownership clear and improving discoverability.

## Validation

### Automatic Validation

Validation happens automatically when loading configs:

```python
from ec2_bootstrap.config import load_repos_config

# Validates automatically, prints warnings for errors
config = load_repos_config('repos.json')
```

### Manual Validation

```bash
# Validate all configs
ec2-bootstrap validate-config

# Validate specific configs
ec2-bootstrap validate-config --repos-config my-repos.json
```

### Validation Behavior

- **Non-strict mode** (default): Prints warnings but continues
- **Strict mode** (validate-config command): Fails on errors
- **Without jsonschema**: Gracefully skips validation with warning

## Schema Features

### Type Validation

```json
{
  "count": {
    "type": "integer",
    "minimum": 1,
    "maximum": 100
  }
}
```

### Pattern Validation (Regex)

```json
{
  "region": {
    "type": "string",
    "pattern": "^[a-z]{2}-[a-z]+-\\d+$",
    "description": "AWS region (e.g., us-west-2)"
  }
}
```

### Enum Validation

```json
{
  "architecture": {
    "type": "string",
    "enum": ["x86_64", "arm64"],
    "default": "x86_64"
  }
}
```

### Array Validation

```json
{
  "repositories": {
    "type": "array",
    "items": {
      "type": "string",
      "pattern": "^[\\w-]+/[\\w.-]+$"
    }
  }
}
```

### Nested Object Validation

```json
{
  "ami": {
    "type": "object",
    "required": ["name_filter", "owner"],
    "properties": {
      "name_filter": {"type": "string"},
      "owner": {"type": "string"}
    }
  }
}
```

## Version Migration

### When to Create New Schema Version

**Create a new major schema version (2.0, 3.0) when making breaking config changes:**
- Renaming fields
- Changing field types
- Removing fields
- Restructuring data
- Making optional fields required

**This typically coincides with a package major version bump.**

**Non-breaking changes don't require schema version changes:**
- Adding optional fields
- Adding new enum values
- Relaxing constraints
- Bug fixes
- Performance improvements

These can be released as package minor/patch versions (1.1.0, 1.0.1) without changing schema version.

### Migration Process

1. **Create new schema**: `ec2_bootstrap/ec2/instance-v20.schema.json`
2. **Update version mappings**:
   ```python
   SCHEMA_VERSIONS = {
       'instance': ['1.0', '2.0'],
   }
   ```
3. **Implement migration function**:
   ```python
   def migrate_config(config, config_type, from_version, to_version):
       if config_type == 'instance' and from_version == '1.0' and to_version == '2.0':
           # Rename field
           config['instance_settings'] = config.pop('instance')
       return config
   ```
4. **Update documentation**

### Deprecation Workflow

**Version 1.0** (current):
```json
{"instance": {...}}
```

**Version 1.1** (deprecation warning):
```json
{
  "instance": {...},  // Deprecated, still works
  "instance_settings": {...}  // New field
}
```

**Version 2.0** (breaking change):
```json
{
  "instance_settings": {...}  // Only new field works
}
```

## Error Messages

Schema validation provides clear, actionable error messages:

```
❌ Validation errors in instance configuration:
  1. region: 'us-west' does not match '^[a-z]{2}-[a-z]+-\d+$'
  2. ami.owner: '' is too short
  3. root_volume.size_gb: 5 is less than the minimum of 8
```

## Implementation Details

### Schema Validator Module

`ec2_bootstrap/schema_validator.py` provides:
- `validate_config()` - Validate config dict
- `validate_config_file()` - Load and validate file
- `add_version_to_config()` - Add version for backward compat
- `migrate_config()` - Migrate between versions
- `load_schema()` - Load schema file
- `print_validation_errors()` - Format error messages

### Config Loaders

All config loaders in `ec2_bootstrap/config.py` support:
- Automatic version addition (backward compat)
- Optional validation (enabled by default)
- Graceful degradation without jsonschema

```python
def load_repos_config(config_file="repos.json", validate=True):
    config = json.load(f)
    config = add_version_to_config(config, 'repos')
    if validate:
        is_valid, errors = validate_config(config, 'repos')
        if not is_valid:
            print_validation_errors(errors, 'repos')
    return config
```

## Benefits

1. **Forward/Backward Compatibility**: Version field enables safe evolution
2. **Clear Migration Paths**: Explicit version-to-version migrations
3. **Self-Documenting**: Schemas serve as API documentation
4. **IDE Support**: Real-time validation with $schema field
5. **Helpful Errors**: Precise validation messages
6. **Optional Dependency**: Works without jsonschema (with warnings)
7. **No Breaking Changes**: Existing configs work without modification

## Comparison: JSON Schema vs K8s YAML

| Feature | JSON Schema | K8s YAML |
|---------|-------------|----------|
| Versioning | ✅ Explicit version field | ✅ apiVersion field |
| Validation | ✅ JSON Schema | ✅ OpenAPI/CRD |
| Comments | ❌ No comments | ✅ YAML comments |
| Migration | ✅ No file changes needed | ❌ All users must convert |
| Complexity | ✅ Simple (stdlib + jsonschema) | ❌ Complex (YAML parser) |
| Use Case | ✅ One-time provisioning | ✅ Continuous reconciliation |
| Dependencies | ✅ Optional (jsonschema) | ❌ Required (PyYAML) |
| IDE Support | ✅ $schema field | ✅ Native YAML support |

## Future Enhancements

Potential future additions:
- Config migration CLI tool: `ec2-bootstrap migrate-config --from 1.0 --to 2.0`
- Schema documentation generator
- Config file templates: `ec2-bootstrap init-config --type instance`
- Strict mode flag: `ec2-bootstrap --strict-validation`
- Schema registry for public hosting

## Testing

Schema validation has comprehensive test coverage:
- Valid config validation
- Invalid config detection
- Pattern/enum/type validation
- Version handling
- Migration logic
- Error message formatting

Run tests:
```bash
pytest tests/unit/test_schema_validator.py -v
```
