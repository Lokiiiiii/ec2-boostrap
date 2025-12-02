# Integration Tests

End-to-end integration tests that launch actual EC2 instances. These tests require AWS credentials and will incur costs.

**⚠️ WARNING: These tests launch real EC2 instances and incur AWS costs (~$0.50-$1.00 per run)**

## Running Integration Tests

```bash
# Recommended: Use make target (includes confirmation)
make test-integration

# Direct pytest
pytest tests/integration/ -v -s -m integration

# Using shell script
./run_integration_tests.sh
```

## Test Files

- `test_integration.py` - Complete EC2 lifecycle tests (12 tests)
- `conftest.py` - Shared fixtures

## What Gets Tested

1. Instance launch and configuration
2. SSH connectivity
3. Docker installation and service
4. NVMe storage configuration
5. HuggingFace cache setup
6. Repository cloning
7. Docker image pulls
8. Model downloads
9. SSH key management
10. Instance tagging

## Characteristics

- **Real AWS Resources**: Launches actual g6.12xlarge instance
- **Guaranteed Cleanup**: Instance terminated even on failure
- **Duration**: ~5-10 minutes
- **Cost**: ~$0.50-$1.00 per run
- **Comprehensive**: Tests complete initialization workflow

## Safety Features

- Interactive confirmation required
- try/finally ensures cleanup
- Waiter pattern confirms termination
- Clear cost warnings
- Excluded from default test runs

See [INTEGRATION_TESTS.md](../../INTEGRATION_TESTS.md) for detailed documentation.
