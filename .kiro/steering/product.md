# Product Overview

EC2 Bootstrap is an automated tool for launching and configuring AWS EC2 instances with Docker containers, HuggingFace models, and GitHub repositories.

## Core Purpose

Streamline the setup of GPU-enabled EC2 instances for machine learning workloads by automating:
- EC2 instance provisioning with Deep Learning AMIs
- Docker container pulls (vLLM, LMI, etc.)
- HuggingFace model downloads
- GitHub repository cloning
- NVMe storage configuration
- SSH key management for private repos

## Key Features

- **Configuration-driven architecture**: ALL settings, values, and data sources defined in JSON files - zero hardcoded values in code
- **Schema-based validation**: JSON Schema validation with versioning for forward/backward compatibility
- **Dynamic content scraping**: Uses Selenium to fetch live data from Docker Hub, ECR Public Gallery, and HuggingFace
- **No hardcoded fallbacks**: Always retrieves current data from sources, never uses static defaults
- **Parallel execution**: Fast initialization using ThreadPoolExecutor
- **Modular design**: Focused modules (~50-200 lines each) for maintainability

## Configuration Philosophy

**NEVER hardcode values in Python code.** All configuration belongs in JSON files:
- Instance settings → instance.json
- Container sources → containers.json
- Model lists → models.json
- Repository lists → repos.json
- S3 sync settings → s3.json

This ensures users can modify behavior without touching code.

### Schema Versioning

All configs use JSON Schema for validation and versioning:
- Each config has a `version` field (e.g., "1.0")
- Schemas define types, patterns, required fields, defaults
- Backward compatible: configs without version default to "1.0"
- Forward compatible: version-specific parsers enable migrations
- Optional validation: works without jsonschema (with warnings)
- IDE support: $schema field enables real-time validation

**Why JSON Schema over K8s-style YAML?**
- Zero migration burden for existing users
- Simpler implementation (stdlib + optional jsonschema)
- Appropriate for "run once" provisioning (not continuous reconciliation)
- 90% of benefits with 10% of complexity

## Testing Philosophy

**Two-tier testing approach**:

1. **Unit Tests** (`tests/unit/`) - Fast feedback
   - Mock all external dependencies
   - No AWS credentials needed
   - Run on every commit
   - 31 tests, <1 second execution

2. **Integration Tests** (`tests/integration/`) - Real verification
   - Launch actual EC2 instances
   - Verify complete workflows
   - Guaranteed cleanup
   - 12 tests, ~5-10 minutes
   - Run before releases

This ensures both rapid development and production confidence.

## Target Users

Developers and ML engineers who need to quickly spin up GPU instances with pre-configured environments for model inference and development.
