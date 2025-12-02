# Unit Tests

Unit tests for the ec2_bootstrap package. These tests use mocking and do not require AWS credentials or external resources.

## Running Unit Tests

```bash
# Run all unit tests
make test
pytest tests/unit/

# Run specific test file
pytest tests/unit/test_config.py

# Run with verbose output
pytest tests/unit/ -v

# Run with coverage
pytest tests/unit/ --cov=ec2_bootstrap
```

## Test Files

- `test_config.py` - Configuration loading tests
- `test_containers.py` - Docker/ECR tag fetching tests
- `test_ec2.py` - EC2 operations tests
- `test_models.py` - HuggingFace model discovery tests
- `test_repos.py` - Repository cloning tests
- `test_ssh.py` - SSH key management tests
- `test_storage.py` - NVMe storage setup tests
- `conftest.py` - Shared fixtures

## Characteristics

- **Fast**: Complete in <1 second
- **No AWS Required**: All external calls mocked
- **High Coverage**: 42% code coverage
- **Isolated**: No side effects or external dependencies
