# Integration Test Guide

## ⚠️ CRITICAL: Preventing Multiple Instance Launches

Integration tests launch **real EC2 instances** that cost money. It's critical to prevent accidentally launching multiple instances in parallel.

## The Problem with pytest-xdist

By default, `pytest -n auto` uses pytest-xdist to run tests in parallel across multiple workers. This is great for unit tests but **dangerous for integration tests** because:

1. Each worker gets its own copy of module-scoped fixtures
2. The `ec2_instance` fixture launches an EC2 instance
3. With 12 workers, you'd launch **12 instances simultaneously** 💸💸💸

## Solutions Implemented

### 1. Removed `-n auto` from pytest.ini

The `pytest.ini` file does **NOT** include `-n auto` in `addopts`. This means:
- ✅ `pytest` runs serially by default (safe for integration tests)
- ✅ `pytest tests/unit/ -n auto` can still parallelize unit tests
- ✅ `pytest tests/integration/` always runs serially

### 2. Added `@pytest.mark.xdist_group`

The integration test class is marked with:
```python
@pytest.mark.xdist_group(name="ec2_instance")
class TestEC2Integration:
    ...
```

This ensures that if someone accidentally runs with `-n auto`, all tests in the group run on the **same worker**, sharing the same fixture instance.

### 3. Updated Makefile

The `make test-integration` target:
- Shows cost warning
- Requires confirmation
- Runs tests serially (no `-n` flag)

## How to Run Tests Safely

### Unit Tests (Fast, Parallel)
```bash
# Run with parallelization (safe, no AWS resources)
pytest tests/unit/ -n auto
make test
make test-unit
```

### Integration Tests (Slow, Serial, Costs Money)
```bash
# CORRECT: Run serially
pytest tests/integration/ -v -s
make test-integration

# WRONG: Never use -n auto with integration tests!
# pytest tests/integration/ -n auto  # ❌ DON'T DO THIS!
```

### All Tests
```bash
# Run all tests (unit tests parallel, integration tests serial)
pytest tests/unit/ -n auto && pytest tests/integration/ -v -s
```

## Cost Breakdown

| Test Run | Instances | Duration | Cost |
|----------|-----------|----------|------|
| Correct (serial) | 1 | ~12 min | ~$1.37 |
| Wrong (12 workers) | 12 | ~12 min | ~$16.44 |
| Wrong (stopped late) | 12 | ~1 hour | ~$65.64 |

## Emergency: Stop All Test Instances

If you accidentally launched multiple instances:

```bash
# List all test instances
aws ec2 describe-instances \
  --filters "Name=tag:Name,Values=ec2-bootstrap-test" \
            "Name=instance-state-name,Values=running" \
  --query 'Reservations[*].Instances[*].[InstanceId,State.Name]' \
  --output table

# Stop all running test instances (NEVER terminate!)
aws ec2 describe-instances \
  --filters "Name=tag:Name,Values=ec2-bootstrap-test" \
            "Name=instance-state-name,Values=running" \
  --query 'Reservations[*].Instances[*].InstanceId' \
  --output text | \
  xargs -n 1 aws ec2 stop-instances --instance-ids

# Verify all stopped
aws ec2 describe-instances \
  --filters "Name=tag:Name,Values=ec2-bootstrap-test" \
  --query 'Reservations[*].Instances[*].[InstanceId,State.Name]' \
  --output table
```

## CI/CD Considerations

If running in CI/CD:

```yaml
# GitHub Actions example
- name: Run Integration Tests
  run: |
    # Explicitly disable parallel execution
    pytest tests/integration/ -v -s
  env:
    AWS_ACCESS_KEY_ID: ${{ secrets.AWS_ACCESS_KEY_ID }}
    AWS_SECRET_ACCESS_KEY: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
```

## Fixture Scope

The `ec2_instance` fixture uses `scope="module"`:
- ✅ One instance per test module (file)
- ✅ All tests in the class share the same instance
- ✅ Instance is stopped (not terminated) after all tests complete
- ✅ Data is preserved on stopped instances

## Debugging

If tests hang or fail:

1. **Check running instances:**
   ```bash
   aws ec2 describe-instances \
     --filters "Name=tag:Name,Values=ec2-bootstrap-test" \
               "Name=instance-state-name,Values=running" \
     --output table
   ```

2. **SSH into the instance:**
   ```bash
   ssh g6-12xlarge
   ```

3. **Check initialization state:**
   ```bash
   ssh g6-12xlarge "cat /var/lib/ec2-bootstrap/state.json"
   ```

4. **Stop the instance when done:**
   ```bash
   aws ec2 stop-instances --instance-ids i-xxxxx
   ```

## Summary

✅ **DO:**
- Run integration tests serially: `pytest tests/integration/`
- Use `make test-integration` for safety
- Stop instances when done (never terminate)

❌ **DON'T:**
- Use `-n auto` with integration tests
- Terminate instances (use stop instead)
- Run integration tests in parallel
- Forget to check for running instances after tests
