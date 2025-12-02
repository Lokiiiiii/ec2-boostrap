# Architecture Overview

## Design Principles

1. **Configuration-Driven**: All data sources defined in JSON config files
2. **No Hardcoded Fallbacks**: Always fetch live data from sources
3. **Selenium-First**: Use headless browser for JavaScript-rendered content
4. **Extensible**: Easy to add new registries, repositories, or models

## Components

### 1. Instance Configuration (`instance.json`)

Defines EC2 instance settings:

```json
{
  "region": "us-west-2",
  "ami": {
    "name_filter": "Deep Learning*PyTorch*Ubuntu*",
    "owner": "amazon",
    "architecture": "x86_64"
  },
  "key_name": "your-key",
  "iam_instance_profile": {"arn": "..."},
  "root_volume": {
    "size_gb": 1000,
    "type": "gp3",
    "delete_on_termination": true
  },
  "tags": {"Name": "my-instance"},
  "ssh": {
    "copy_keys_for_private_repos": true,
    "user": "ubuntu"
  },
  "nvme_mount": "/opt/dlami/nvme"
}
```

**Features:**
- Dynamic AMI selection based on filters
- Configurable volume size and type
- Custom tags
- SSH key management settings
- NVMe mount point configuration

### 2. Container Management (`containers.json`)

Defines Docker containers to pull with regex-based tag filtering:

```json
{
  "repository": "vllm/vllm-openai",
  "tag_regex": "^v\\d+\\.\\d+\\.\\d+$",
  "registry": "docker.io",
  "count": 1
}
```

**Supported Registries:**
- `docker.io`: Docker Hub (API-based)
- `ecr-public`: AWS ECR Public Gallery (Selenium-based)

**Tag Discovery:**
- Docker Hub: REST API (`/v2/repositories/{repo}/tags`)
- ECR Gallery: Selenium clicks "Image tags" button, scrapes table

### 2. Model Management (`models.json`)

Lists HuggingFace models to download. Can be empty - script will auto-discover:

```json
{
  "models": [
    "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
  ]
}
```

**Model Discovery:**
- URL: `https://huggingface.co/models?num_parameters=min:0,max:1B&apps=vllm&sort=trending`
- Method: Selenium scrapes article elements
- Filters: ≤1B parameters, vLLM-compatible, trending
- Fallback: HuggingFace API with client-side filtering

### 3. Repository Management (`repos.json`)

GitHub repositories to clone:

```json
{
  "repositories": [
    "deepjavalibrary/djl-serving",
    "vllm-project/vllm"
  ]
}
```

**Features:**
- SSH key copying for private repos
- Parallel cloning
- Automatic workspace setup

## Data Flow

```
1. Load Config Files
   ├── instance.json (EC2 settings)
   ├── containers.json (Docker images)
   ├── models.json (HuggingFace models)
   └── repos.json (GitHub repos)

2. Launch/Connect to Instance
   ├── Get latest AMI (filtered by config)
   ├── Launch with configured settings
   └── Setup NVMe storage

3. Fetch Latest Data
   ├── Docker Hub API → Tags
   ├── ECR Selenium → Tags (clicks UI)
   ├── HuggingFace Selenium → Models (filtered page)
   └── HuggingFace API → Models (fallback)

4. Filter & Sort
   ├── Regex matching
   ├── Version sorting
   └── Deduplication

5. Parallel Execution
   ├── Copy SSH keys (if configured)
   ├── Docker pulls
   ├── Git clones
   └── Model downloads
```

## Extensibility

### Adding a New Container Registry

1. Add registry type to `containers.json`:
```json
{
  "repository": "my-registry.io/my-image",
  "tag_regex": "^v\\d+\\.\\d+\\.\\d+$",
  "registry": "custom",
  "count": 1
}
```

2. Implement tag fetcher in `launch_ec2.py`:
```python
def get_custom_registry_tags(repository, tag_regex, count=1):
    # Your implementation
    return tags
```

3. Update `get_container_tags()` to route to your function

### Adding Model Sources

1. Implement scraper function:
```python
def scrape_custom_model_source(filters, limit=10):
    # Your implementation
    return model_ids
```

2. Call from `get_trending_vllm_models()` or create new function

### Adding Repository Sources

Currently supports GitHub. To add GitLab/Bitbucket:

1. Update `repos.json` with source indicator
2. Modify clone logic in `initialize_instance()`

## Error Handling

- **No Selenium**: Clear error message with installation instructions
- **No matching tags**: Warning with regex pattern shown
- **API failures**: Descriptive error messages
- **Network issues**: Timeout with retry suggestions

## Performance

- **Parallel execution**: ThreadPoolExecutor with 10 workers
- **NVMe storage**: All data on fast instance storage
- **Caching**: Docker layers, HuggingFace cache
- **Typical init time**: 5-10 minutes for full setup

## Module Structure

The codebase is organized into focused modules (~50-200 lines each):

### launch_ec2.py (~82 lines)
- Legacy script (use `ec2-bootstrap` command instead)
- Maintained for backward compatibility

### ec2_bootstrap/cli.py (~145 lines)
- Modern CLI interface
- Argument parsing with help text
- Config file validation
- Entry point for `ec2-bootstrap` command

### ec2_bootstrap/config.py (~51 lines)
- Loads JSON configuration files
- Validates configuration structure
- Provides configuration to other modules

### ec2_bootstrap/ec2.py (~176 lines)
- AMI discovery and selection
- EC2 instance launching
- SSH config file management
- Waits for instance to be ready

### ec2_bootstrap/containers.py (~159 lines)
- Fetches Docker Hub tags via REST API
- Scrapes ECR Public Gallery tags using Selenium
- Filters tags based on regex patterns
- Sorts tags by version

### ec2_bootstrap/models.py (~162 lines)
- Scrapes HuggingFace for trending vLLM models
- Filters models by parameter count
- Falls back to API when Selenium unavailable

### ec2_bootstrap/repos.py (~200 lines)
- Clones GitHub repositories
- Supports both HTTPS and SSH URLs
- Creates workspace directory structure
- Automatically adds git remotes for personal forks
- Pulls Git LFS files for all repositories
- Gracefully handles repos without forks or LFS

### ec2_bootstrap/storage.py (~76 lines)
- Configures NVMe storage for Docker
- Sets up HuggingFace cache on NVMe
- Creates symlinks and environment variables

### ec2_bootstrap/ssh.py (~87 lines)
- Copies local SSH keys to remote instance
- Configures SSH for GitHub access
- Supports multiple key types (RSA, Ed25519, ECDSA)

### ec2_bootstrap/git.py (~55 lines)
- Copies git configuration files from local machine
- Ensures proper commit attribution on remote instance
- Supports .gitconfig, .gitignore_global, and other git files

### ec2_bootstrap/s3.py (~220 lines)
- Syncs S3 URIs to local paths using s5cmd
- Sets up periodic backups with systemd timers
- Supports multiple S3 to local path mappings
- Fast parallel downloads for large datasets
- Automatic directory creation
- Persistent backup schedules (hourly/daily/weekly)

### ec2_bootstrap/initialize.py (~260 lines)
- Orchestrates parallel bootstrap tasks
- Coordinates containers, repos, and models setup
- Provides progress reporting and error handling

### ec2_bootstrap/selenium_utils.py (~26 lines)
- Checks Selenium availability
- Provides headless Chrome browser utilities
- Used for scraping JavaScript-rendered pages

## Dependencies

**Required:**
- boto3 (AWS SDK)
- requests (HTTP client)
- packaging (version parsing)
- selenium (browser automation)
- Chrome/Chromium (headless browser)

**No Optional Dependencies**: All features require Selenium
