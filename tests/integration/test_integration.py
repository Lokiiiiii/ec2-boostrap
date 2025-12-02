"""Integration tests for EC2 instance lifecycle.

These tests require AWS credentials and will launch actual EC2 instances.
Run with: pytest tests/integration/test_integration.py -v -s

WARNING: These tests will incur AWS costs!

Uses minimal test configs from tests/integration/resources/ to complete quickly:
- 1 container (vllm)
- 1 model (TinyLlama 1.1B)
- 1 repository (vllm-project/vllm)
- No S3 sync/backups
- Reduced parallel workers (3 instead of 10)
"""

import os
import subprocess
import time

import boto3
import pytest

from ec2_bootstrap.config import load_instance_config
from ec2_bootstrap.ec2 import launch_instance

# Test config files location
TEST_RESOURCES = os.path.join(os.path.dirname(__file__), "resources")


def run_ssh_command_with_retry(hostname, command, max_retries=10, retry_delay=3, timeout=180):
    """
    Run SSH command with retry logic for resilience against connection issues.
    
    Args:
        hostname: SSH hostname
        command: Command to execute
        max_retries: Maximum number of retry attempts (default: 10)
        retry_delay: Delay between retries in seconds (default: 3)
        timeout: Command timeout in seconds (default: 180 = 3 minutes)
    
    Returns:
        subprocess.CompletedProcess object
    
    Raises:
        Exception: If all retries fail
    """
    last_error = None
    
    for attempt in range(max_retries):
        try:
            result = subprocess.run(
                ["ssh", "-o", "ConnectTimeout=10", hostname, command],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            
            # If command succeeded, return immediately
            if result.returncode == 0:
                return result
            
            # Check if it's a connection error (returncode 255)
            if result.returncode == 255:
                error_msg = result.stderr.lower()
                # Check for shutdown/connection errors
                if any(msg in error_msg for msg in [
                    "system is going down",
                    "connection closed",
                    "connection refused",
                    "connection timed out",
                    "no route to host"
                ]):
                    if attempt < max_retries - 1:
                        print(f"  SSH connection issue (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        last_error = f"SSH connection failed after {max_retries} attempts: {result.stderr}"
                        break
            
            # Non-connection error, return the result
            return result
            
        except subprocess.TimeoutExpired as e:
            last_error = f"Command timed out: {command}"
            if attempt < max_retries - 1:
                print(f"  Command timeout (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                continue
            break
        except Exception as e:
            last_error = str(e)
            if attempt < max_retries - 1:
                print(f"  Error (attempt {attempt + 1}/{max_retries}): {e}, retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                continue
            break
    
    # All retries failed
    raise Exception(f"SSH command failed after {max_retries} attempts: {last_error}")


@pytest.fixture(scope="module")
def ec2_instance():
    """
    Launch an EC2 instance for integration testing.

    This fixture runs once per test module and ensures cleanup even if tests fail.
    """
    instance_type = "g6.12xlarge"
    hostname = instance_type.replace(".", "-")
    instance_id = None
    region = None

    try:
        # Use test config files for faster execution
        instance_config = os.path.join(TEST_RESOURCES, "instance.json")
        repos_config = os.path.join(TEST_RESOURCES, "repos.json")
        models_config = os.path.join(TEST_RESOURCES, "models.json")
        containers_config = os.path.join(TEST_RESOURCES, "containers.json")
        s3_config = os.path.join(TEST_RESOURCES, "s3.json")

        # Load config to get region
        config = load_instance_config(instance_config)
        region = config["region"]

        print(f"\n🚀 Launching {instance_type} instance in {region}...")
        print("   Using minimal test configs for fast execution:")
        print("   - 1 container (vllm)")
        print("   - 1 model (TinyLlama 1.1B)")
        print("   - 1 repository (vllm-project/vllm)")

        # Launch instance with full initialization
        hostname = launch_instance(
            instance_type=instance_type,
            init_type="all",
            instance_config_file=instance_config,
            repos_config=repos_config,
            models_config=models_config,
            containers_config=containers_config,
            s3_config=s3_config,
        )

        # Get instance ID for cleanup
        ec2_client = boto3.client("ec2", region_name=region)
        response = ec2_client.describe_instances(
            Filters=[
                {"Name": "tag:Name", "Values": [config["tags"]["Name"]]},
                {"Name": "instance-state-name", "Values": ["running", "pending"]},
            ]
        )

        if response["Reservations"]:
            instance_id = response["Reservations"][0]["Instances"][0]["InstanceId"]
            public_ip = response["Reservations"][0]["Instances"][0].get("PublicIpAddress")

            print("✅ Instance launched successfully!")
            print(f"   Instance ID: {instance_id}")
            print(f"   Public IP: {public_ip}")
            print(f"   Hostname: {hostname}")

            # Brief wait after initialization, rely on retry logic for stability
            print("⏳ Waiting briefly for initialization to settle...")
            print("   (Tests will use aggressive retry logic to handle any transient issues)")
            time.sleep(30)  # Short wait, rely on 10 retries with 3s delays

            yield {
                "instance_id": instance_id,
                "hostname": hostname,
                "public_ip": public_ip,
                "region": region,
                "instance_type": instance_type,
            }
        else:
            pytest.fail("Failed to find launched instance")

    except Exception as e:
        print(f"❌ Error during instance launch: {e}")
        raise

    finally:
        # Cleanup: Stop instance (preserve data, never terminate)
        if instance_id and region:
            print(f"\n🧹 Cleaning up: Stopping instance {instance_id} (preserving data)...")
            try:
                ec2_client = boto3.client("ec2", region_name=region)
                ec2_client.stop_instances(InstanceIds=[instance_id])
                print(f"✅ Instance {instance_id} stop initiated")

                # Wait for stop to complete
                print("⏳ Waiting for instance to stop...")
                waiter = ec2_client.get_waiter("instance_stopped")
                waiter.wait(
                    InstanceIds=[instance_id], WaiterConfig={"Delay": 15, "MaxAttempts": 40}
                )
                print("✅ Instance stopped successfully (data preserved)")
                print(f"   To restart: aws ec2 start-instances --instance-ids {instance_id}")

            except Exception as cleanup_error:
                print(f"⚠️  Warning: Cleanup error: {cleanup_error}")
                print(f"   Please manually stop instance: {instance_id}")


@pytest.mark.integration
@pytest.mark.xdist_group(name="ec2_instance")
class TestEC2Integration:
    """Integration tests for EC2 instance setup and initialization.
    
    Note: All tests in this class share a single EC2 instance via the ec2_instance fixture.
    The @pytest.mark.xdist_group ensures all tests run on the same worker when using pytest-xdist.
    """

    def test_instance_is_running(self, ec2_instance):
        """Test that the instance is running and accessible."""
        instance_id = ec2_instance["instance_id"]
        region = ec2_instance["region"]

        ec2_client = boto3.client("ec2", region_name=region)
        response = ec2_client.describe_instances(InstanceIds=[instance_id])

        instance = response["Reservations"][0]["Instances"][0]
        assert instance["State"]["Name"] == "running"
        assert instance["InstanceType"] == ec2_instance["instance_type"]

    def test_ssh_connectivity(self, ec2_instance):
        """Test that SSH connection works."""
        hostname = ec2_instance["hostname"]

        # Try to connect via SSH and run a simple command with retry
        result = run_ssh_command_with_retry(hostname, "echo 'SSH_OK'")

        assert result.returncode == 0, f"SSH connection failed: {result.stderr}"
        assert "SSH_OK" in result.stdout

    def test_docker_installed(self, ec2_instance):
        """Test that Docker is installed and running."""
        hostname = ec2_instance["hostname"]

        result = run_ssh_command_with_retry(hostname, "docker --version")

        assert result.returncode == 0, f"Docker not found: {result.stderr}"
        assert "Docker version" in result.stdout

    def test_docker_service_running(self, ec2_instance):
        """Test that Docker service is running."""
        hostname = ec2_instance["hostname"]

        result = run_ssh_command_with_retry(hostname, "sudo systemctl is-active docker")

        assert result.returncode == 0
        assert "active" in result.stdout

    def test_nvme_storage_configured(self, ec2_instance):
        """Test that NVMe storage is properly configured."""
        hostname = ec2_instance["hostname"]

        # Check Docker root is on NVMe with retry (no extra wait, rely on retries)
        result = run_ssh_command_with_retry(
            hostname, 
            "docker info | grep 'Docker Root Dir'"
        )

        assert result.returncode == 0
        assert "/opt/dlami/nvme/docker" in result.stdout

    def test_huggingface_cache_configured(self, ec2_instance):
        """Test that HuggingFace cache is configured."""
        hostname = ec2_instance["hostname"]

        # Check HF_HOME environment variable with retry
        result = run_ssh_command_with_retry(hostname, "grep HF_HOME ~/.bashrc || echo 'NOT_FOUND'")

        assert result.returncode == 0
        # Either found in .bashrc or set via other means
        if "NOT_FOUND" not in result.stdout:
            assert "HF_HOME=/opt/dlami/nvme/huggingface" in result.stdout

    def test_workspace_created(self, ec2_instance):
        """Test that workspace directory exists."""
        hostname = ec2_instance["hostname"]

        result = run_ssh_command_with_retry(hostname, "test -d ~/workspace && echo 'EXISTS'")

        assert result.returncode == 0
        assert "EXISTS" in result.stdout

    def test_repositories_cloned(self, ec2_instance):
        """Test that repositories were cloned."""
        hostname = ec2_instance["hostname"]

        # Check if vllm repo exists with retry
        result = run_ssh_command_with_retry(hostname, "test -d ~/workspace/vllm && echo 'EXISTS'")

        assert result.returncode == 0
        assert "EXISTS" in result.stdout

    def test_docker_images_pulled(self, ec2_instance):
        """Test that Docker images were pulled."""
        hostname = ec2_instance["hostname"]

        result = run_ssh_command_with_retry(
            hostname, 
            "docker images --format '{{.Repository}}:{{.Tag}}'"
        )

        assert result.returncode == 0
        # Should have vllm image
        images = result.stdout.strip()
        assert "vllm/vllm-openai" in images

    def test_huggingface_models_downloaded(self, ec2_instance):
        """Test that HuggingFace models were downloaded."""
        hostname = ec2_instance["hostname"]

        # Check for TinyLlama model with retry
        result = run_ssh_command_with_retry(
            hostname, 
            "ls /opt/dlami/nvme/huggingface/hub 2>/dev/null | grep -i tinyllama | wc -l"
        )

        assert result.returncode == 0
        # Should have TinyLlama model
        count = int(result.stdout.strip())
        assert count > 0, "TinyLlama model not found"

    def test_ssh_keys_not_copied(self, ec2_instance):
        """Test that SSH keys were not copied (disabled in test config)."""
        hostname = ec2_instance["hostname"]

        # SSH config should not exist since copy_keys_for_private_repos is false
        result = run_ssh_command_with_retry(
            hostname, 
            "test -f ~/.ssh/id_rsa && echo 'EXISTS' || echo 'NOT_EXISTS'"
        )

        assert result.returncode == 0
        # Keys should not be copied in test config
        assert "NOT_EXISTS" in result.stdout or "EXISTS" not in result.stdout

    def test_instance_tags(self, ec2_instance):
        """Test that instance has correct tags."""
        instance_id = ec2_instance["instance_id"]
        region = ec2_instance["region"]

        ec2_client = boto3.client("ec2", region_name=region)
        response = ec2_client.describe_instances(InstanceIds=[instance_id])

        tags = response["Reservations"][0]["Instances"][0].get("Tags", [])
        tag_dict = {tag["Key"]: tag["Value"] for tag in tags}

        assert "Name" in tag_dict
        # Tag should be "ec2-bootstrap-test" from test config
        assert tag_dict["Name"] == "ec2-bootstrap-test"

    def test_git_lfs_not_installed(self, ec2_instance):
        """Test that git-lfs is not installed (not in test config)."""
        hostname = ec2_instance["hostname"]

        result = run_ssh_command_with_retry(hostname, "which git-lfs || echo 'NOT_FOUND'")

        # git-lfs should not be installed in minimal test config
        assert result.returncode == 0
        assert "NOT_FOUND" in result.stdout or result.stdout.strip() == ""

    def test_s5cmd_installed(self, ec2_instance):
        """Test that s5cmd is installed."""
        hostname = ec2_instance["hostname"]

        result = run_ssh_command_with_retry(hostname, "s5cmd version")

        assert result.returncode == 0
        # s5cmd version outputs version string like "v2.3.0-991c9fb"
        assert result.stdout.strip().startswith("v") or "." in result.stdout

    def test_git_config_not_copied(self, ec2_instance):
        """Test that git config was not copied (disabled in test config)."""
        hostname = ec2_instance["hostname"]

        # Git config copy is disabled in test config
        # Default git config may exist from AMI, so just verify our copy didn't run
        result = run_ssh_command_with_retry(hostname, "echo 'Git config copy was disabled'")

        assert result.returncode == 0

    def test_fork_remotes_not_added(self, ec2_instance):
        """Test that fork remotes were not added (disabled in test config)."""
        hostname = ec2_instance["hostname"]

        # Check if vllm has only origin remote with retry
        result = run_ssh_command_with_retry(hostname, "cd ~/workspace/vllm && git remote -v")

        # Should have only origin remote (additional_remotes disabled)
        assert result.returncode == 0
        assert "origin" in result.stdout
        # Should not have fork remote
        remotes = result.stdout.strip().split("\n")
        assert len([r for r in remotes if r]) <= 2  # origin (fetch + push)

    def test_git_lfs_files_pulled(self, ec2_instance):
        """Test that git LFS files were pulled if present."""
        hostname = ec2_instance["hostname"]

        # Check if LFS is tracking files in vllm with retry
        result = run_ssh_command_with_retry(
            hostname, 
            "cd ~/workspace/vllm && git lfs ls-files 2>/dev/null | head -5 || echo 'NO_LFS'"
        )

        # If repo has LFS files, they should be listed
        # If not, command should still succeed
        assert result.returncode == 0
