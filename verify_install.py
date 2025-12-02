#!/usr/bin/env python3
"""
Verify ec2-bootstrap installation and dependencies.
"""

import sys
import subprocess
from pathlib import Path


def check_python_version():
    """Check Python version."""
    print("Checking Python version...")
    version = sys.version_info
    if version >= (3, 10):
        print(f"  ✓ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"  ✗ Python {version.major}.{version.minor}.{version.micro} (requires 3.10+)")
        return False


def check_package_installed():
    """Check if ec2-bootstrap is installed."""
    print("\nChecking ec2-bootstrap package...")
    try:
        import ec2_bootstrap
        print(f"  ✓ ec2-bootstrap {ec2_bootstrap.__version__}")
        return True
    except ImportError:
        print("  ✗ ec2-bootstrap not installed")
        return False


def check_dependencies():
    """Check required dependencies."""
    print("\nChecking dependencies...")
    deps = {
        "boto3": "AWS SDK",
        "requests": "HTTP client",
        "packaging": "Version parsing",
        "selenium": "Browser automation",
    }
    
    all_ok = True
    for module, description in deps.items():
        try:
            __import__(module)
            print(f"  ✓ {module} ({description})")
        except ImportError:
            print(f"  ✗ {module} ({description}) - not installed")
            all_ok = False
    
    return all_ok


def check_chrome():
    """Check if Chrome/Chromium is available."""
    print("\nChecking Chrome/Chromium...")
    
    # Try to find Chrome
    chrome_paths = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",  # macOS
        "/usr/bin/google-chrome",  # Linux
        "/usr/bin/chromium-browser",  # Linux
        "/usr/bin/chromium",  # Linux
    ]
    
    for path in chrome_paths:
        if Path(path).exists():
            print(f"  ✓ Chrome/Chromium found at {path}")
            return True
    
    # Try to run chrome command
    try:
        result = subprocess.run(
            ["which", "google-chrome"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print(f"  ✓ Chrome found at {result.stdout.strip()}")
            return True
    except Exception:
        pass
    
    print("  ✗ Chrome/Chromium not found")
    print("    Install with:")
    print("      macOS: brew install --cask google-chrome")
    print("      Ubuntu: sudo apt-get install chromium-browser")
    return False


def check_aws_credentials():
    """Check if AWS credentials are configured."""
    print("\nChecking AWS credentials...")
    
    aws_config = Path.home() / ".aws" / "credentials"
    if aws_config.exists():
        print(f"  ✓ AWS credentials file exists")
        return True
    
    # Check environment variables
    import os
    if "AWS_ACCESS_KEY_ID" in os.environ and "AWS_SECRET_ACCESS_KEY" in os.environ:
        print("  ✓ AWS credentials in environment variables")
        return True
    
    print("  ✗ AWS credentials not configured")
    print("    Run: aws configure")
    return False


def check_cli_command():
    """Check if CLI command is available."""
    print("\nChecking CLI command...")
    try:
        result = subprocess.run(
            ["ec2-bootstrap", "--version"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print(f"  ✓ CLI command available: {result.stdout.strip()}")
            return True
    except FileNotFoundError:
        pass
    
    print("  ✗ ec2-bootstrap command not found")
    print("    Make sure package is installed: pip install ec2-bootstrap")
    return False


def check_config_files():
    """Check if config files exist."""
    print("\nChecking configuration files...")
    
    configs = {
        "instance.json": "EC2 instance configuration",
        "containers.json": "Docker containers (optional)",
        "models.json": "HuggingFace models (optional)",
        "repos.json": "GitHub repositories (optional)",
    }
    
    required_ok = True
    for filename, description in configs.items():
        if Path(filename).exists():
            print(f"  ✓ {filename} ({description})")
        else:
            if filename == "instance.json":
                print(f"  ✗ {filename} ({description}) - REQUIRED")
                required_ok = False
            else:
                print(f"  ⚠ {filename} ({description}) - not found")
    
    return required_ok


def main():
    """Run all checks."""
    print("=" * 60)
    print("EC2 Bootstrap Installation Verification")
    print("=" * 60)
    
    checks = [
        ("Python Version", check_python_version),
        ("Package Installation", check_package_installed),
        ("Dependencies", check_dependencies),
        ("Chrome/Chromium", check_chrome),
        ("AWS Credentials", check_aws_credentials),
        ("CLI Command", check_cli_command),
        ("Config Files", check_config_files),
    ]
    
    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"  ✗ Error: {e}")
            results.append((name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nPassed: {passed}/{total}")
    
    if passed == total:
        print("\n✓ All checks passed! You're ready to use ec2-bootstrap.")
        return 0
    else:
        print("\n✗ Some checks failed. Please fix the issues above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
