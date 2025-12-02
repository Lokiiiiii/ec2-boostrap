# Testing Guide

## Overview

This project uses pytest for unit testing with comprehensive mocking to avoid requiring actual AWS resources.

## Running Tests

### Quick Start

```bash
# Run unit tests (default)
make test

# Run tests with verbose output
pytest tests/unit/ -v

# Run specific test file
pytest tests/unit/test_config.py

# Run specific test
pytest tests/unit/test_config.py::TestConfigLoading::test_load_instance_config

# Run integration tests (requires AWS credentials)
make test-integration
pytest tests/integration/ -v -s
```

**Note**: Unit and integration tests are now in separate directories. See [INTEGRATION_TESTS.md](INTEGRATION_TESTS.md) for integration test details.

### Linting

```bash
# Run all linting checks
make lint

# Auto-format code
make format

# Individual tools
flake8 ec2_bootstrap/ tests/
black ec2_bootstrap/ tests/
isort ec2_bootstrap/ tests/
```

## Test Structure

```
tests/
├── __init__.py
├── conftest.py              # Root fixtures
├── unit/                    # Unit tests (fast, no AWS)
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_config.py
│   ├── test_containers.py
│   ├── test_ec2.py
│   ├── test_models.py
│   ├── test_repos.py
│   ├── test_ssh.py
│   └── test_storage.py
└── integration/             # Integration tests (requires AWS)
    ├── __init__.py
    ├── conftest.py
    └── test_integration.py
```

## Test Coverage

Current coverage: ~42%

```bash
# Generate coverage report
pytest --cov=ec2_bootstrap --cov-report=html

# View HTML report
open htmlcov/index.html
```

## Writing Tests

### Using Fixtures

```python
def test_with_config(sample_instance_config):
    """Test using shared fixture from conftest.py."""
    assert sample_instance_config['region'] == 'us-west-2'
```

### Mocking External Calls

```python
from unittest.mock import Mock, patch

@patch('ec2_bootstrap.repos.subprocess.run')
def test_clone_repositories(mock_run):
    """Test with mocked subprocess calls."""
    mock_run.return_value = Mock(returncode=0)
    # Test implementation
```

## Continuous Integration

Tests run automatically on:
- Push to main/develop branches
- Pull requests

See `.github/workflows/test.yml` for CI configuration.

## Pre-commit Hooks

Install pre-commit hooks to run linting automatically:

```bash
pip install pre-commit
pre-commit install
```

This will run black, isort, and flake8 before each commit.

## Test Philosophy

- **No AWS Resources**: All tests use mocks to avoid requiring AWS credentials
- **Fast Execution**: Tests complete in under 1 second
- **Comprehensive Mocking**: External calls (subprocess, requests, boto3) are mocked
- **Config-Driven**: Tests verify configuration is properly loaded and used
