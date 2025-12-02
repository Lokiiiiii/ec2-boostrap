# Project Structure

## Directory Layout

```
.
├── ec2_bootstrap/              # Main package
│   ├── __init__.py            # Public API exports
│   ├── cli.py                 # CLI interface (~145 lines)
│   ├── initialize.py          # Bootstrap orchestration (~188 lines)
│   │
│   ├── config/                # Configuration management
│   │   ├── __init__.py
│   │   ├── loaders.py        # JSON config loaders (~70 lines)
│   │   └── validator.py      # Schema validation (~85 lines)
│   │
│   ├── ec2/                   # EC2 operations
│   │   ├── __init__.py
│   │   ├── instance.py       # Instance launch/AMI (~176 lines)
│   │   ├── storage.py        # NVMe storage (~76 lines)
│   │   └── instance-v10.schema.json  # Instance config schema
│   │
│   ├── containers/            # Container operations
│   │   ├── __init__.py
│   │   ├── discovery.py      # Tag discovery (~159 lines)
│   │   ├── selenium_utils.py # Browser utilities (~26 lines)
│   │   └── containers-v10.schema.json # Container config schema
│   │
│   ├── models/                # HuggingFace models
│   │   ├── __init__.py
│   │   ├── discovery.py      # Model discovery (~162 lines)
│   │   └── models-v10.schema.json # Models config schema
│   │
│   ├── repos/                 # Git repositories
│   │   ├── __init__.py
│   │   ├── clone.py          # Repository cloning (~220 lines)
│   │   ├── git.py            # Git config (~52 lines)
│   │   └── repos-v10.schema.json # Repos config schema
│   │
│   ├── s3/                    # S3 operations
│   │   ├── __init__.py
│   │   ├── sync.py           # S3 sync/backup (~216 lines)
│   │   └── s3-v10.schema.json # S3 config schema
│   │
│   └── ssh/                   # SSH operations
│       ├── __init__.py
│       └── keys.py           # SSH key management (~87 lines)
│
├── launch_ec2.py              # Legacy script (~82 lines)
├── verify_install.py          # Installation verification
├── *.json                     # Configuration files
├── pyproject.toml             # Modern packaging config
├── setup.py                   # Legacy setup script
├── requirements.txt           # Core dependencies
├── requirements-dev.txt       # Development dependencies
└── README.md                  # User documentation
```

## Module Organization

### Design Principle: Domain-Driven Modules

Code is organized by business domain into focused submodules. Each module is kept between 50-200 lines for maintainability and clarity.

**Configuration Management** (`config/`):
- **loaders.py**: JSON configuration file loading
- **validator.py**: Schema validation and versioning (generic logic)
- Note: Schemas are colocated with their owning modules for better organization

**EC2 Operations** (`ec2/`):
- **instance.py**: AMI discovery, instance launch, SSH config
- **storage.py**: NVMe storage configuration
- **instance-v10.schema.json**: Instance configuration schema

**Container Operations** (`containers/`):
- **discovery.py**: Docker/ECR tag discovery and filtering
- **selenium_utils.py**: Selenium availability checking
- **containers-v10.schema.json**: Container configuration schema

**Model Operations** (`models/`):
- **discovery.py**: HuggingFace model scraping and discovery
- **models-v10.schema.json**: Models configuration schema

**Repository Operations** (`repos/`):
- **clone.py**: GitHub repository cloning, remotes, LFS
- **git.py**: Git configuration management
- **repos-v10.schema.json**: Repository configuration schema

**S3 Operations** (`s3/`):
- **sync.py**: S3 data sync and backup scheduling
- **s3-v10.schema.json**: S3 sync configuration schema

**SSH Operations** (`ssh/`):
- **keys.py**: SSH key copying and configuration

**Orchestration** (top-level):
- **initialize.py**: Orchestrates parallel bootstrap tasks
- **cli.py**: CLI argument parsing and entry point

## Configuration Files

All in project root:

- **instance.json**: EC2 instance settings (AMI, instance type, IAM role, volumes, SSH)
- **containers.json**: Docker containers to pull with regex tag filters
- **models.json**: HuggingFace models to download (can be empty for auto-discovery)
- **repos.json**: GitHub repositories to clone

## Code Conventions

### Style

- Line length: 100 characters (black/isort configured)
- Docstrings: Simple descriptions, no strict format enforced
- Imports: Sorted with isort (black profile)
- Quotes: Single quotes preferred (black default)

### Naming

- Functions: `snake_case`
- Variables: `snake_case`
- Constants: `UPPER_SNAKE_CASE` (rare, mostly in config)
- Classes: `PascalCase` (minimal class usage)

### Error Handling

- Print descriptive error messages to stdout
- Use `sys.exit(1)` for fatal errors
- Use `sys.exit(130)` for KeyboardInterrupt
- Warnings for non-fatal issues (missing optional configs)

### Patterns

- **Configuration-driven (CRITICAL)**: ZERO hardcoded values in code - all settings, URLs, defaults, and data sources must be in JSON config files
- **Functional style**: Mostly functions, minimal classes
- **Parallel execution**: ThreadPoolExecutor for concurrent operations
- **Selenium-first**: Use headless browser for JavaScript-rendered content
- **API fallback**: Graceful degradation when Selenium unavailable

### Configuration-First Development

When adding new features:
1. **First**: Define configuration structure in appropriate JSON file
2. **Second**: Load config in config.py
3. **Third**: Use config values in implementation
4. **Never**: Hardcode URLs, paths, defaults, or magic values in Python code

Examples of what belongs in config files:
- URLs and endpoints
- File paths and directories
- Default values and limits
- Regex patterns
- Tag filters
- Model names
- Repository URLs

## Entry Points

1. **CLI**: `ec2-bootstrap` command → `ec2_bootstrap.cli:main`
2. **Legacy**: `python launch_ec2.py` (backward compatibility)
3. **Python API**: Import functions from `ec2_bootstrap` module

## Testing

### Test Organization

```
tests/
├── unit/              # Unit tests (31 tests, <1s, no AWS)
│   ├── test_config.py
│   ├── test_containers.py
│   ├── test_ec2.py
│   ├── test_models.py
│   ├── test_repos.py
│   ├── test_ssh.py
│   └── test_storage.py
└── integration/       # Integration tests (12 tests, ~5-10min, requires AWS)
    └── test_integration.py
```

### Running Tests

```bash
# Unit tests (default)
make test
pytest tests/unit/

# Integration tests (requires AWS, incurs costs)
make test-integration
pytest tests/integration/

# All tests
pytest
```

### Test Characteristics

**Unit Tests**:
- Fast execution (<1 second)
- All external calls mocked
- No AWS credentials needed
- 42% code coverage
- Run on every commit

**Integration Tests**:
- End-to-end verification
- Real EC2 instances
- Requires AWS credentials
- ~$0.50-$1.00 per run
- Guaranteed cleanup
- Run before releases
