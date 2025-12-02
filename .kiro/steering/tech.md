# Technology Stack

## Language & Version

- **Python 3.10+** (required minimum version)
- Type hints used but not strictly enforced (mypy configured with `disallow_untyped_defs = false`)

## Core Dependencies

- **boto3** (≥1.28.0): AWS SDK for EC2 operations
- **requests** (≥2.31.0): HTTP client for API calls
- **packaging** (≥23.0): Version parsing and comparison
- **selenium** (≥4.15.0): Browser automation for web scraping
- **jsonschema** (≥4.17.0): JSON Schema validation (optional but recommended)
- **Chrome/Chromium**: Required for Selenium headless browsing

## Build System

- **setuptools** (≥68.0): Package building
- **pyproject.toml**: Modern Python packaging configuration
- **setup.py**: Legacy setup script (maintained for compatibility)

## Development Tools

- **black**: Code formatting (line length: 100)
- **isort**: Import sorting (black profile)
- **flake8**: Linting
- **mypy**: Type checking (lenient mode)
- **pytest**: Testing framework
- **pytest-cov**: Coverage reporting

## Common Commands

```bash
# Installation
pip install -e .                    # Install in development mode
pip install -e ".[dev]"             # Install with dev dependencies

# Testing
make test                           # Run unit tests
make test-integration               # Run integration tests (requires AWS)
pytest tests/unit/                  # Unit tests directly
pytest tests/integration/           # Integration tests directly
pytest                              # Run all tests

# Code Quality
make lint                           # Run all linting checks
make format                         # Auto-format code
black ec2_bootstrap/                # Format code
isort ec2_bootstrap/                # Sort imports
flake8 ec2_bootstrap/               # Lint

# Configuration Validation
ec2-bootstrap validate-config       # Validate all config files
ec2-bootstrap validate-config --repos-config my-repos.json  # Validate specific config

# Building
python -m build                     # Build distribution packages
pip install dist/*.whl              # Install built package

# Running
ec2-bootstrap --help                # CLI help
python verify_install.py            # Verify installation

# Cleanup
make clean                          # Remove build artifacts
```

## Package Structure

- Entry point: `ec2-bootstrap` command (defined in pyproject.toml)
- Package name: `ec2-bootstrap` (PyPI)
- Module name: `ec2_bootstrap` (Python import)
- Legacy script: `launch_ec2.py` (maintained for backward compatibility)

## Configuration-Driven Design

**Core principle**: Python code contains logic, JSON files contain data and settings.

All configuration lives in JSON files at project root:
- **instance.json**: EC2 settings, AMI filters, IAM roles, volumes, SSH config, storage paths, initialization settings
- **containers.json**: Docker registries, repositories, tag regex patterns, API URLs, timeouts
- **models.json**: HuggingFace model lists, discovery settings, filters, URLs
- **repos.json**: GitHub repository URLs, workspace paths, URL templates

When implementing features:
- ✅ Load values from JSON config files
- ✅ Pass config as function parameters
- ✅ Make behavior configurable
- ❌ Never hardcode URLs, paths, or defaults in Python
- ❌ Never use magic numbers or strings
- ❌ Never embed data lists in code

## Testing Strategy

**Unit Tests** (`tests/unit/`):
- Mock all external dependencies
- Fast execution (<1 second)
- No AWS credentials required
- Run on every commit
- Target: 40%+ coverage

**Integration Tests** (`tests/integration/`):
- Use real AWS resources
- Verify end-to-end workflows
- Guaranteed cleanup (try/finally)
- Run before releases
- Cost: ~$0.50-$1.00 per run

## External Services

- **AWS EC2**: Instance provisioning
- **Docker Hub API**: Container tag discovery
- **ECR Public Gallery**: Container tag scraping (Selenium)
- **HuggingFace**: Model discovery (Selenium + API fallback)
- **GitHub**: Repository cloning (SSH/HTTPS)
