.PHONY: help install install-dev test test-unit test-integration lint format clean

help:
	@echo "Available commands:"
	@echo "  make install           - Install package"
	@echo "  make install-dev       - Install package with dev dependencies"
	@echo "  make test              - Run unit tests with coverage"
	@echo "  make test-unit         - Run only unit tests"
	@echo "  make test-integration  - Run integration tests (requires AWS)"
	@echo "  make lint              - Run linting checks"
	@echo "  make format            - Format code with black and isort"
	@echo "  make clean             - Remove build artifacts"

install:
	pip install -e .

install-dev:
	pip install -e ".[dev]"

test:
	pytest tests/unit/ -n auto

test-unit:
	pytest tests/unit/ -n auto -v

test-integration:
	@echo "⚠️  WARNING: This will launch a g6.12xlarge EC2 instance!"
	@echo "⚠️  This will incur AWS costs (~\$$1.37 per run)!"
	@echo "⚠️  Tests run SERIALLY (no parallel execution) to avoid launching multiple instances!"
	@echo ""
	@read -p "Continue? [y/N] " -n 1 -r; \
	echo; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		pytest tests/integration/ -v -s --tb=short; \
	else \
		echo "Cancelled."; \
	fi

lint:
	@echo "Running flake8..."
	flake8 ec2_bootstrap/ tests/
	@echo "Running black check..."
	black --check ec2_bootstrap/ tests/
	@echo "Running isort check..."
	isort --check-only ec2_bootstrap/ tests/
	@echo "All linting checks passed!"

format:
	black ec2_bootstrap/ tests/
	isort ec2_bootstrap/ tests/

clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
