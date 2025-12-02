# Contributing to EC2 Bootstrap

## Getting Started

```bash
# Clone and setup
git clone https://github.com/yourusername/ec2-bootstrap.git
cd ec2-bootstrap
pip install -e ".[dev]"

# Run tests
make test

# Run linting
make lint
```

## Project Structure

```
ec2_bootstrap/
├── __init__.py          # Package exports
├── cli.py               # CLI interface
├── config.py            # Configuration loaders
├── containers.py        # Docker operations
├── models.py            # HuggingFace operations
├── repos.py             # Git operations
├── s3.py                # S3 operations
├── git.py               # Git config management
├── ssh.py               # SSH key management
├── storage.py           # NVMe storage setup
├── ec2.py               # EC2 instance management
├── initialize.py        # Orchestration
└── selenium_utils.py    # Browser utilities
```

## Design Philosophy

See [PATTERNS.md](PATTERNS.md) for detailed architecture patterns.

**Key Principles**:
1. **Configuration-driven**: All data in JSON, all logic in Python
2. **Functional programming**: Simple functions over complex classes
3. **Graceful degradation**: Missing configs return defaults
4. **Comprehensive testing**: Every function has tests
5. **Small modules**: 50-200 lines per file

## Adding a New Feature

### 1. Follow the Pattern

Every data operation follows: **Config → Discovery → Prep → Transfer → Post-process**

See [PATTERNS.md](PATTERNS.md) for examples.

### 2. Write Tests First

```python
# tests/unit/test_myfeature.py
from ec2_bootstrap.myfeature import my_function

class TestMyFeature:
    @patch("ec2_bootstrap.myfeature.subprocess.run")
    def test_my_function_success(self, mock_run):
        mock_run.return_value = Mock(returncode=0)
        
        config = {"key": "value"}
        results = my_function("test-host", config)
        
        assert len(results) == 1
        assert results[0][1] is True
```

### 3. Implement the Feature

```python
# ec2_bootstrap/myfeature.py
"""
My feature - description of what it does.
"""

import subprocess


def my_function(hostname, config, lock=None):
    """
    Do something useful.
    
    Args:
        hostname: SSH hostname
        config: Configuration dict
        lock: Threading lock for output
    
    Returns:
        List of (description, success) tuples
    """
    # Implementation
    pass
```

### 4. Add Configuration

```json
// myfeature.json
{
  "items": [
    {
      "name": "example",
      "value": "data"
    }
  ]
}
```

### 5. Update Documentation

- Add to README.md features list
- Add config example to README.md
- Update ARCHITECTURE.md with module description

## Code Style

### Formatting

```bash
# Auto-format
make format

# Check formatting
black --check ec2_bootstrap/ tests/
isort --check-only ec2_bootstrap/ tests/
flake8 ec2_bootstrap/ tests/
```

### Conventions

- **Line length**: 100 characters
- **Imports**: Sorted with isort (black profile)
- **Quotes**: Single quotes preferred
- **Docstrings**: Simple descriptions, no strict format
- **Functions**: `snake_case`
- **Variables**: `snake_case`
- **Constants**: `UPPER_SNAKE_CASE`

### Module Size

Keep modules small (50-200 lines):
- Easier to understand
- Easier to test
- Single responsibility
- Clear boundaries

## Testing

### Running Tests

```bash
# All unit tests
make test

# Specific test file
pytest tests/unit/test_myfeature.py

# Specific test
pytest tests/unit/test_myfeature.py::TestMyFeature::test_success

# With coverage
pytest tests/unit/ --cov=ec2_bootstrap

# Integration tests (requires AWS)
make test-integration
```

### Test Structure

```python
class TestFeatureName:
    """Test feature operations."""
    
    def test_success_case(self):
        """Test successful operation."""
        pass
    
    def test_failure_case(self):
        """Test failed operation."""
        pass
    
    def test_empty_config(self):
        """Test with empty configuration."""
        pass
    
    def test_invalid_input(self):
        """Test with invalid input."""
        pass
```

### Mocking

```python
from unittest.mock import Mock, patch

@patch("ec2_bootstrap.mymodule.subprocess.run")
def test_with_mock(self, mock_run):
    """Mock subprocess calls."""
    mock_run.return_value = Mock(returncode=0, stdout="output")
    
    # Test code
    result = my_function()
    
    # Verify mock was called
    mock_run.assert_called_once()
```

## Configuration Files

### JSON Structure

```json
{
  "items": [
    {
      "required_field": "value",
      "optional_field": "value"
    }
  ],
  "settings": {
    "enabled": true,
    "timeout": 30
  }
}
```

### Config Loader Pattern

```python
def load_myfeature_config(config_file="myfeature.json"):
    """Load feature configuration."""
    try:
        with open(config_file, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Warning: Could not load config ({e})")
        return {"items": [], "settings": {}}  # Defaults
```

## Error Handling

### Graceful Degradation

```python
# Good: Returns empty, logs warning
if not items:
    print("No items to process")
    return []

# Bad: Crashes
if not items:
    raise ValueError("No items!")
```

### User-Friendly Messages

```python
# Good
print(f"✓ [Complete] Downloaded {name}")
print(f"✗ [Failed] Download {name}: {error}")
print(f"  [Skipped] {name} (not available)")

# Bad
print("Success")
print("Error")
```

## Pull Request Process

### 1. Create Branch

```bash
git checkout -b feature/my-feature
```

### 2. Make Changes

- Follow code style
- Write tests
- Update documentation

### 3. Run Checks

```bash
make test
make lint
```

### 4. Commit

```bash
git add .
git commit -m "Add feature: description"
```

### 5. Push and Create PR

```bash
git push origin feature/my-feature
```

## Common Patterns

### SSH Command Execution

```python
result = subprocess.run(
    ["ssh", hostname, command],
    capture_output=True,
    text=True
)

success = result.returncode == 0
```

### Parallel Execution

```python
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
    futures = [
        executor.submit(function, arg1, arg2)
        for item in items
    ]
    results = [
        future.result()
        for future in concurrent.futures.as_completed(futures)
    ]
```

### Thread-Safe Output

```python
if lock:
    with lock:
        print(message)
else:
    print(message)
```

## Questions?

- Check [PATTERNS.md](PATTERNS.md) for architecture details
- Check [ARCHITECTURE.md](ARCHITECTURE.md) for system design
- Check [TESTING.md](TESTING.md) for testing guide
- Open an issue for questions

## License

MIT License - see LICENSE file
