"""
EC2 instance operations - AMI discovery, instance launching, SSH configuration.
"""

import os
import sys
from pathlib import Path

import boto3


def get_latest_ami(ec2_client, ami_config):
    """Get the latest AMI based on config filters."""
    response = ec2_client.describe_images(
        Filters=[
            {"Name": "name", "Values": [ami_config["name_filter"]]},
            {"Name": "state", "Values": ["available"]},
            {"Name": "architecture", "Values": [ami_config["architecture"]]},
        ],
        Owners=[ami_config["owner"]],
    )

    if not response["Images"]:
        print(f"Error: No AMI found matching filter: {ami_config['name_filter']}")
        sys.exit(1)

    # Sort by creation date and get the latest
    images = sorted(response["Images"], key=lambda x: x["CreationDate"], reverse=True)
    latest_ami = images[0]

    print(f"Using AMI: {latest_ami['ImageId']} - {latest_ami['Name']}")
    return latest_ami["ImageId"]


def update_ssh_config(hostname, public_ip, key_name, ssh_config):
    """Add or update SSH config entry for the instance."""
    config_path = ssh_config.get("config_path", "~/.ssh/config")
    key_path_template = ssh_config.get("key_path_template", "~/.ssh/{key_name}.pem")
    user = ssh_config.get("user", "ubuntu")

    ssh_config_path = Path(config_path).expanduser()
    key_path = Path(key_path_template.format(key_name=key_name)).expanduser()

    # Create SSH config entry
    ssh_entry = f"""
Host {hostname}
    HostName {public_ip}
    User {user}
    IdentityFile {key_path}
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
"""

    # Read existing config
    if ssh_config_path.exists():
        with open(ssh_config_path, "r") as f:
            config_content = f.read()

        # Check if host already exists and remove it
        lines = config_content.split("\n")
        new_lines = []
        skip = False
        for line in lines:
            if line.startswith(f"Host {hostname}"):
                skip = True
            elif line.startswith("Host ") and skip:
                skip = False

            if not skip:
                new_lines.append(line)

        config_content = "\n".join(new_lines).rstrip()
    else:
        config_content = ""

    # Append new entry
    with open(ssh_config_path, "w") as f:
        if config_content:
            f.write(config_content + "\n")
        f.write(ssh_entry)

    # Set proper permissions
    os.chmod(ssh_config_path, 0o600)

    print("\n✓ SSH config updated!")
    print(f"  You can now connect with: ssh {hostname}")


def launch_instance(
    instance_type,
    init_type=None,
    instance_config_file="instance.json",
    repos_config="repos.json",
    models_config="models.json",
    containers_config="containers.json",
    s3_config="s3.json",
):
    """Launch EC2 instance with configuration from config file."""
    from ec2_bootstrap.config import load_instance_config
    from ec2_bootstrap.initialize import initialize_instance

    # Load instance configuration
    config = load_instance_config(instance_config_file)
    region = config["region"]

    # Initialize boto3 client
    ec2_client = boto3.client("ec2", region_name=region)

    # Get the latest AMI
    ami_id = get_latest_ami(ec2_client, config["ami"])

    # Build tags list
    tags = [{"Key": k, "Value": v} for k, v in config["tags"].items()]

    # Launch instance
    print(f"\nLaunching {instance_type} instance in {region}...")

    try:
        launch_params = {
            "ImageId": ami_id,
            "InstanceType": instance_type,
            "KeyName": config["key_name"],
            "IamInstanceProfile": config["iam_instance_profile"],
            "BlockDeviceMappings": [
                {
                    "DeviceName": "/dev/sda1",
                    "Ebs": {
                        "VolumeSize": config["root_volume"]["size_gb"],
                        "VolumeType": config["root_volume"]["type"],
                        "DeleteOnTermination": config["root_volume"]["delete_on_termination"],
                    },
                }
            ],
            "TagSpecifications": [{"ResourceType": "instance", "Tags": tags}],
            "MinCount": 1,
            "MaxCount": 1,
        }

        # Add security groups if specified
        if config.get("security_groups"):
            launch_params["SecurityGroups"] = config["security_groups"]

        response = ec2_client.run_instances(**launch_params)

        instance_id = response["Instances"][0]["InstanceId"]
        print("\n✓ Instance launched successfully!")
        print(f"  Instance ID: {instance_id}")
        print(f"  Instance Type: {instance_type}")
        print(f"  Region: {region}")
        print(f"  AMI: {ami_id}")
        print("\nWaiting for instance to start...")

        # Wait for instance to be running
        waiter = ec2_client.get_waiter("instance_running")
        waiter.wait(InstanceIds=[instance_id])

        # Get instance details
        instances = ec2_client.describe_instances(InstanceIds=[instance_id])
        instance = instances["Reservations"][0]["Instances"][0]

        public_ip = instance.get("PublicIpAddress")
        private_ip = instance.get("PrivateIpAddress", "N/A")

        print("\n✓ Instance is now running!")
        print(f"  Public IP: {public_ip}")
        print(f"  Private IP: {private_ip}")

        # Update SSH config with hostname based on instance type
        hostname = instance_type.replace(".", "-")
        ssh_config = config.get("ssh", {})
        update_ssh_config(hostname, public_ip, config["key_name"], ssh_config)

        # Initialize instance if requested
        if init_type:
            initialize_instance(
                hostname, init_type, config, repos_config, models_config, containers_config, s3_config
            )

        return hostname

    except Exception as e:
        print(f"\nError launching instance: {str(e)}")
        sys.exit(1)
