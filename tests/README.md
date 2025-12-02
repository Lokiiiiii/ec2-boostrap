# Test Suite

The test suite is organized into two directories:

## 📁 tests/unit/

**Unit tests** - Fast tests with mocking, no AWS required

- 31 tests covering all major modules
- Execution time: <1 second
- Coverage: 42%
- All external calls mocked

```bash
# Run unit tests
make test
pytest tests/unit/
```

See [unit/README.md](unit/README.md) for details.

## 📁 tests/integration/

**Integration tests** - End-to-end tests with real EC2 instances

- 12 tests verifying complete workflow
- Execution time: ~5-10 minutes
- Cost: ~$0.50-$1.00 per run
- Requires AWS credentials

```bash
# Run integration tests (with confirmation)
make test-integration
pytest tests/integration/
```

⚠️ **WARNING**: Integration tests launch real EC2 instances and incur costs!

See [integration/README.md](integration/README.md) and [INTEGRATION_TESTS.md](../INTEGRATION_TESTS.md) for details.

## Quick Reference

```bash
# Unit tests (default)
make test                           # Run all unit tests
pytest tests/unit/                  # Same as above
pytest tests/unit/test_config.py    # Run specific test file

# Integration tests (requires AWS)
make test-integration               # Run with confirmation
pytest tests/integration/           # Run directly

# All tests
pytest                              # Run both unit and integration

# Linting
make lint                           # Check code quality
make format                         # Auto-format code
```

## Test Statistics

- **Total Tests**: 43
  - Unit: 31 tests
  - Integration: 12 tests
- **Coverage**: 42% (unit tests)
- **Execution Time**:
  - Unit: <1 second
  - Integration: ~5-10 minutes

## Directory Structure

```
tests/
├── __init__.py
├── README.md                    # This file
├── conftest.py                  # Root fixtures
├── unit/                        # Unit tests
│   ├── __init__.py
│   ├── README.md
│   ├── conftest.py
│   ├── test_config.py          # Configuration loading
│   ├── test_containers.py      # Container tag fetching
│   ├── test_ec2.py             # EC2 operations
│   ├── test_models.py          # Model discovery
│   ├── test_repos.py           # Repository cloning
│   ├── test_ssh.py             # SSH key management
│   └── test_storage.py         # Storage configuration
└── integration/                 # Integration tests
    ├── __init__.py
    ├── README.md
    ├── conftest.py
    └── test_integration.py      # End-to-end tests
```
