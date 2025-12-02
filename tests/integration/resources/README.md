# Integration Test Resources

Minimal configuration files for fast integration testing.

## Purpose

These configs are designed to complete integration tests in ~5-10 minutes instead of 20+ minutes by limiting:
- Number of containers pulled
- Number of models downloaded
- Number of repositories cloned
- Disabling optional features

## Configuration Summary

### instance.json
- Smaller root volume (200GB vs 1000GB)
- Only 1 package (s5cmd, no git-lfs)
- Reduced parallel workers (3 vs 10)
- SSH key copying disabled
- Git config copying disabled

### containers.json
- **1 container**: vllm/vllm-openai (latest v0.6.x)
- Only Docker Hub registry (no ECR)

### models.json
- **1 model**: TinyLlama-1.1B-Chat-v1.0 (~2.2GB)
- Model discovery disabled

### repos.json
- **1 repository**: vllm-project/vllm
- Additional remotes disabled (no fork setup)

### s3.json
- No sync mappings
- No backup mappings

## Usage

Integration tests automatically use these configs:

```bash
pytest tests/integration/test_integration.py -v -s
```

## Expected Execution Time

- Instance launch: ~2-3 minutes
- Initialization: ~5-10 minutes
  - NVMe storage setup: ~30 seconds
  - Package installation (s5cmd): ~1 minute
  - Container pull (vllm): ~2-3 minutes
  - Model download (TinyLlama): ~2-3 minutes
  - Repository clone (vllm): ~1 minute
- Total: ~7-13 minutes

## Cost Estimate

- g6.12xlarge: ~$5.47/hour
- Test duration: ~15 minutes
- Cost per test run: ~$1.37

## Comparison to Production Configs

| Feature | Production | Test | Savings |
|---------|-----------|------|---------|
| Containers | 3 | 1 | 67% |
| Models | 3 + discovery | 1 | 75% |
| Repositories | 9 | 1 | 89% |
| Packages | 2 | 1 | 50% |
| S3 operations | Yes | No | 100% |
| Parallel workers | 10 | 3 | 70% |
| **Total time** | **20-30 min** | **5-10 min** | **67%** |
