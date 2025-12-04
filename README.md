# EC2 Bootstrap

Automated tool to bootstrap EC2 instances with containers, models, and repositories.

## Features

- Launch EC2 instances with custom configurations
- **Automatic capacity reservation discovery** - avoid capacity errors by automatically finding and using available capacity reservations
- Initialize instances with:
  - Docker containers (vLLM, LMI, etc.)
  - HuggingFace models
  - GitHub repositories with automatic fork remotes
  - S3 data sync with fast parallel downloads (s5cmd)
  - Required packages (git-lfs, s5cmd, etc.)
- Automatic NVMe storage configuration
- SSH key management for private repos
- Git configuration copying for proper commit attribution
- Automatic git remote setup for personal forks
- Git LFS support for repositories with large files
- Parallel downloads for fast initialization
- Headless browser support for dynamic content scraping

## Installation

### From PyPI (when published)
```bash
pip install ec2-bootstrap
```

### From Source
```bash
# Clone the repository
git clone https://github.com/yourusername/ec2-bootstrap.git
cd ec2-bootstrap

# Install in development mode
pip install -e .

# Or install with development dependencies
pip install -e ".[dev]"
```

### Using pip directly from git
```bash
pip install git+https://github.com/yourusername/ec2-bootstrap.git
```

### Verify Installation
```bash
# Run verification script
python verify_install.py

# Or test the CLI
ec2-bootstrap --version
ec2-bootstrap --help
```

## Prerequisites

### Required
- Python 3.10+
- AWS CLI configured with credentials
- **Chrome/Chromium browser** (required for web scraping)
  - macOS: `brew install --cask google-chrome`
  - Ubuntu: `apt-get install chromium-browser chromium-chromedriver`

All Python dependencies are automatically installed with the package:
- boto3 (AWS SDK)
- requests (HTTP client)
- packaging (version parsing)
- selenium (browser automation)

**Note**: Selenium and Chrome are required dependencies. The tool uses them to:
- Scrape HuggingFace models with proper filters
- Extract ECR Public Gallery tags by clicking UI elements
- No hardcoded fallbacks - always gets live data

## Configuration Files

### instance.json
EC2 instance configuration:
```json
{
  "region": "us-west-2",
  "ami": {
    "name_filter": "Deep Learning*PyTorch*Ubuntu*",
    "owner": "amazon",
    "architecture": "x86_64"
  },
  "key_name": "your-key-name",
  "iam_instance_profile": {
    "arn": "arn:aws:iam::account:instance-profile/RoleName"
  },
  "root_volume": {
    "size_gb": 1000,
    "type": "gp3",
    "delete_on_termination": true
  },
  "tags": {
    "Name": "my-instance"
  },
  "ssh": {
    "copy_keys_for_private_repos": true,
    "user": "ubuntu",
    "keys_to_copy": ["id_rsa", "id_ed25519", "id_ecdsa"],
    "github_config": {
      "hostname": "github.com",
      "user": "git",
      "strict_host_key_checking": false
    }
  },
  "git": {
    "copy_config": true,
    "config_files": [".gitconfig", ".gitignore_global"],
    "user": "ubuntu"
  },
  "initialization": {
    "packages": [
      {
        "name": "s5cmd",
        "install_command": "curl -sSL https://github.com/peak/s5cmd/releases/latest/download/s5cmd_$(uname -s)_$(uname -m | sed 's/x86_64/amd64/').tar.gz | sudo tar -xz -C /usr/local/bin s5cmd",
        "verify_command": "s5cmd version"
      }
    ]
  },
  "capacity_reservations": {
    "enabled": true,
    "preference": "open",
    "fallback_to_on_demand": true
  }
}
```

### containers.json
Docker containers to pull:
```json
{
  "containers": [
    {
      "repository": "vllm/vllm-openai",
      "tag_regex": "^v\\d+\\.\\d+\\.\\d+$",
      "registry": "docker.io",
      "count": 1
    }
  ]
}
```

### models.json
HuggingFace models (optional - auto-discovers if empty):
```json
{
  "models": [
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
  ]
}
```

### repos.json
GitHub repositories to clone with optional fork remotes:
```json
{
  "repositories": [
    "deepjavalibrary/djl-serving",
    "vllm-project/vllm"
  ],
  "workspace_path": "~/workspace",
  "github": {
    "ssh_url_template": "git@github.com:{repo}.git",
    "https_url_template": "https://github.com:{repo}.git"
  },
  "additional_remotes": {
    "enabled": true,
    "github_handle": "Lokiiiiii",
    "remote_name": "loki"
  }
}
```

**Note**: When `additional_remotes` is enabled, the tool attempts to add a remote for your fork of each repository. If a fork doesn't exist, it gracefully skips it without failing.

### s3.json
S3 data synchronization and automated backups:
```json
{
  "sync_mappings": [
    {
      "s3_uri": "s3://my-bucket/models/*",
      "local_path": "/opt/dlami/nvme/models"
    },
    {
      "s3_uri": "s3://my-bucket/datasets/*",
      "local_path": "/opt/dlami/nvme/datasets"
    }
  ],
  "backup_mappings": [
    {
      "local_path": "/opt/dlami/nvme/checkpoints",
      "s3_uri": "s3://my-bucket/backups/checkpoints/",
      "schedule": "hourly",
      "enabled": true
    },
    {
      "local_path": "/opt/dlami/nvme/logs",
      "s3_uri": "s3://my-bucket/backups/logs/",
      "schedule": "daily",
      "enabled": true
    }
  ]
}
```

**Features**:
- **sync_mappings**: Download from S3 to instance (runs during initialization)
- **backup_mappings**: Periodic reverse sync from instance to S3 using systemd timers
- Schedules: `hourly`, `daily`, `weekly`
- Backups persist through restarts and system maintenance
- Uses s5cmd for fast parallel transfers
- Directories created automatically

## Capacity Reservations

Avoid "InsufficientInstanceCapacity" errors by automatically discovering and using available capacity reservations.

### Configuration

Add to your `instance.json`:

```json
{
  "capacity_reservations": {
    "enabled": true,
    "preference": "any",
    "fallback_to_on_demand": true
  }
}
```

### Options

- **enabled** (boolean): Enable automatic capacity reservation discovery
  - `true`: Search for and use available capacity reservations
  - `false`: Launch as on-demand only (default)

- **preference** (string): Type of capacity reservations to use
  - `"any"`: Use all available capacity reservations (default - most flexible)
  - `"open"`: Use only open capacity reservations (available to any instance in your account)
  - `"targeted"`: Use only targeted capacity reservations (reserved for specific instances)
  - `"none"`: Don't use capacity reservations

- **fallback_to_on_demand** (boolean): What to do if no capacity reservations available
  - `true`: Fall back to on-demand launch (default)
  - `false`: Fail if no capacity reservations available

### How It Works

1. When launching an instance, the tool queries for active capacity reservations matching your instance type
2. Filters for "open" reservations with available capacity
3. Tries each capacity reservation one at a time
4. If all fail or none exist, falls back to on-demand (if enabled)
5. Reports which capacity reservation was used (if any)

### Example Output

```
Launching g4dn.xlarge instance in us-west-2...
Searching for available any capacity reservations...
Found 3 capacity reservation(s):
  - cr-12345abcde (open) in us-west-2a (5 available)
  - cr-67890fghij (open) in us-west-2b (3 available)
  - cr-target123 (targeted) in us-west-2c (2 available)

Attempting to use capacity reservation cr-12345abcde...
✓ Successfully launched using capacity reservation cr-12345abcde

✓ Instance launched successfully!
  Instance ID: i-0123456789abcdef0
  Instance Type: g4dn.xlarge
  Region: us-west-2
  AMI: ami-0abcdef1234567890
  Capacity Reservation: cr-12345abcde
```

## Usage

### Command Line Interface

After installation, use the `ec2-bootstrap` command:

```bash
# Launch new instance with full bootstrap
ec2-bootstrap --instance-type g6e.48xlarge --init all

# Launch without initialization
ec2-bootstrap --instance-type g4dn.xlarge

# Bootstrap existing instance
ec2-bootstrap --hostname g6e-48xlarge --init all
```

### Bootstrap Modes
- `containers`: Download Docker containers only
- `repos`: Clone GitHub repositories only
- `models`: Download HuggingFace models only
- `all`: Everything

### Command Options
```bash
ec2-bootstrap --help

Options:
  --instance-type TYPE      EC2 instance type (e.g., g4dn.xlarge)
  --hostname HOSTNAME       SSH hostname of existing instance
  --init {containers,repos,models,all}
                           Bootstrap instance with specified components
  --instance-config FILE    Instance config file (default: instance.json)
  --containers-config FILE  Containers config file (default: containers.json)
  --models-config FILE      Models config file (default: models.json)
  --repos-config FILE       Repos config file (default: repos.json)
  --version                Show version and exit
  -h, --help               Show help message
```

### Python API

You can also use ec2-bootstrap as a Python library:

```python
from ec2_bootstrap import launch_instance, init_existing_instance

# Launch new instance
hostname = launch_instance(
    instance_type="g4dn.xlarge",
    init_type="all",
    instance_config_file="instance.json"
)

# Bootstrap existing instance
init_existing_instance(
    hostname="g6e-48xlarge",
    init_type="containers",
    containers_config="containers.json"
)
```

**Note**: SSH key copying is fully configured in `instance.json`:
- `ssh.copy_keys_for_private_repos`: Enable/disable key copying
- `ssh.keys_to_copy`: List of key names to copy
- `ssh.github_config`: Git host configuration (hostname, user, etc.)

## Dynamic Content Scraping

The script uses Selenium to interact with JavaScript-rendered pages:

### HuggingFace Models
- URL: `https://huggingface.co/models?num_parameters=min:0,max:1B&apps=vllm&sort=trending`
- Extracts models from rendered page elements
- Filters by parameter size and vLLM compatibility
- No hardcoded model lists

### ECR Public Gallery
- URL: `https://gallery.ecr.aws/deep-learning-containers/vllm`
- Clicks "Image tags" button
- Extracts all tags from paginated table
- Filters using regex patterns
- No hardcoded tag lists

**Benefits:**
- Always up-to-date with latest data
- No manual maintenance required
- Configuration-driven via JSON files

## Storage Configuration

All data is automatically stored on NVMe volumes:
- Docker root: `/opt/dlami/nvme/docker`
- HuggingFace cache: `/opt/dlami/nvme/huggingface`
- Workspace: `~/workspace`

## Examples

```bash
# Launch with containers only
ec2-bootstrap --instance-type g4dn.xlarge --init containers

# Bootstrap with models and repos
ec2-bootstrap --hostname my-instance --init models
ec2-bootstrap --hostname my-instance --init repos

# Full bootstrap
ec2-bootstrap --instance-type g6e.48xlarge --init all

# Use custom config files
ec2-bootstrap --instance-type g4dn.xlarge \
  --init all \
  --instance-config my-instance.json \
  --containers-config my-containers.json
```

## SSH Access

After initialization, connect with:
```bash
ssh <instance-type-with-dashes>
# Example: ssh g6e-48xlarge
```

## Project Structure

The codebase is modular and organized into focused files (~50-200 lines each):

```
.
├── launch_ec2.py              # Legacy script (use ec2-bootstrap command)
├── instance.json              # EC2 configuration
├── containers.json            # Docker containers
├── models.json                # HuggingFace models
├── repos.json                 # GitHub repositories
└── ec2_bootstrap/             # Core package
    ├── __init__.py           # Package exports
    ├── cli.py                # CLI interface
    ├── config.py             # Config loaders
    ├── containers.py         # Container tag fetching
    ├── ec2.py                # EC2 operations
    ├── initialize.py         # Bootstrap orchestration
    ├── models.py             # Model discovery
    ├── repos.py              # Repository cloning
    ├── selenium_utils.py     # Browser utilities
    ├── ssh.py                # SSH key management
    └── storage.py            # NVMe storage setup
```

All settings are defined in JSON config files - no hardcoded values!

## Development

### Setup Development Environment

```bash
# Clone the repository
git clone https://github.com/yourusername/ec2-bootstrap.git
cd ec2-bootstrap

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install in development mode with dev dependencies
pip install -e ".[dev]"
```

### Testing

```bash
# Run unit tests
make test

# Run integration tests (requires AWS, incurs costs)
make test-integration

# Run linting
make lint

# Auto-format code
make format
```

See [TESTING.md](TESTING.md) for unit tests and [INTEGRATION_TESTS.md](INTEGRATION_TESTS.md) for integration tests.

### Code Quality

All code must pass:
- **pytest**: Unit tests with 35%+ coverage
- **black**: Code formatting (100 char lines)
- **isort**: Import sorting
- **flake8**: Linting

Pre-commit hooks available:
```bash
pip install pre-commit
pre-commit install
```

### Building and Distribution

```bash
# Build package
python -m build

# Install locally
pip install dist/ec2_bootstrap-1.0.0-py3-none-any.whl

# Upload to PyPI (requires credentials)
python -m twine upload dist/*
```

## Versioning

EC2 Bootstrap uses **major version alignment** for package and configuration schemas:

- **Package version** (e.g., 1.2.3): Follows semantic versioning for code changes
- **Schema version** (e.g., "1.0"): Aligns with package major version

### What This Means

- **Package 1.x.x** uses schema version **"1.0"**
- **Package 2.x.x** will use schema version **"2.0"**

### Upgrade Guarantees

- **Minor/patch updates** (1.0.0 → 1.5.0): Your configs always work, no changes needed
- **Major updates** (1.9.9 → 2.0.0): May require config updates (clearly documented)

Schema version only changes when config structure changes (rare). Most package improvements don't affect configs.

See [SCHEMA_VERSIONING.md](SCHEMA_VERSIONING.md) for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
