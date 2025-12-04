"""
EC2 instance operations - AMI discovery, instance launching, SSH configuration.
"""

import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError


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


def find_capacity_reservations(ec2_client, instance_type, region, preference="any"):
    """Find available capacity reservations for the given instance type.

    Args:
        ec2_client: Boto3 EC2 client
        instance_type: EC2 instance type (e.g., 'g4dn.xlarge')
        region: AWS region
        preference: 'any', 'open', 'targeted', or 'none' (default: 'any')

    Returns:
        List of available capacity reservations with id, available count, az, and type
    """
    try:
        response = ec2_client.describe_capacity_reservations(
            Filters=[
                {"Name": "instance-type", "Values": [instance_type]},
                {"Name": "state", "Values": ["active"]},
            ]
        )

        # Filter reservations based on preference and available capacity
        available_crs = []
        for cr in response.get("CapacityReservations", []):
            match_criteria = cr.get("InstanceMatchCriteria")
            available_count = cr.get("AvailableInstanceCount", 0)

            # Skip if no capacity available
            if available_count <= 0:
                continue

            # Filter based on preference
            if preference == "open" and match_criteria != "open":
                continue
            elif preference == "targeted" and match_criteria != "targeted":
                continue
            # 'any' accepts any match criteria

            available_crs.append(
                {
                    "id": cr["CapacityReservationId"],
                    "available": available_count,
                    "az": cr["AvailabilityZone"],
                    "type": match_criteria,
                }
            )

        return available_crs

    except ClientError as e:
        print(f"Warning: Could not query capacity reservations: {e}")
        return []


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

    # Check for capacity reservations if enabled
    cr_config = config.get("capacity_reservations", {})
    cr_enabled = cr_config.get("enabled", False)
    cr_preference = cr_config.get("preference", "open")
    fallback_to_on_demand = cr_config.get("fallback_to_on_demand", True)

    capacity_reservations = []
    if cr_enabled and cr_preference != "none":
        print(f"Searching for available {cr_preference} capacity reservations...")
        capacity_reservations = find_capacity_reservations(
            ec2_client, instance_type, region, cr_preference
        )
        if capacity_reservations:
            print(f"Found {len(capacity_reservations)} capacity reservation(s):")
            for cr in capacity_reservations:
                print(f"  - {cr['id']} ({cr['type']}) in {cr['az']} ({cr['available']} available)")
        else:
            print("No capacity reservations found")
            if not fallback_to_on_demand:
                print("Error: No capacity reservations available and fallback disabled")
                sys.exit(1)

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

        # Try capacity reservations one by one
        instance_id = None
        used_cr = None

        if capacity_reservations:
            for cr in capacity_reservations:
                try:
                    print(f"\nAttempting to use capacity reservation {cr['id']}...")
                    cr_launch_params = launch_params.copy()
                    cr_launch_params["CapacityReservationSpecification"] = {
                        "CapacityReservationTarget": {"CapacityReservationId": cr["id"]}
                    }

                    response = ec2_client.run_instances(**cr_launch_params)
                    instance_id = response["Instances"][0]["InstanceId"]
                    used_cr = cr["id"]
                    print(f"✓ Successfully launched using capacity reservation {used_cr}")
                    break

                except ClientError as e:
                    error_code = e.response.get("Error", {}).get("Code", "")
                    if error_code == "InsufficientInstanceCapacity":
                        print(
                            f"  Capacity reservation {cr['id']} has no available capacity, trying next..."
                        )
                        continue
                    else:
                        # Other errors should be raised
                        raise

        # Fall back to on-demand if no CR worked
        if instance_id is None:
            if not fallback_to_on_demand and capacity_reservations:
                print("\nError: All capacity reservations failed and fallback disabled")
                sys.exit(1)

            print("\nLaunching as on-demand instance...")
            response = ec2_client.run_instances(**launch_params)
            instance_id = response["Instances"][0]["InstanceId"]

        print("\n✓ Instance launched successfully!")
        print(f"  Instance ID: {instance_id}")
        print(f"  Instance Type: {instance_type}")
        print(f"  Region: {region}")
        print(f"  AMI: {ami_id}")
        if used_cr:
            print(f"  Capacity Reservation: {used_cr}")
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
                hostname,
                init_type,
                config,
                repos_config,
                models_config,
                containers_config,
                s3_config,
            )

        return hostname

    except Exception as e:
        print(f"\nError launching instance: {str(e)}")
        sys.exit(1)
