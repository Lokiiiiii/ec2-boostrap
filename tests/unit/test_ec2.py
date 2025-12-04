"""Tests for EC2 operations."""

from unittest.mock import Mock, mock_open, patch

import pytest
from botocore.exceptions import ClientError

from ec2_bootstrap.ec2.instance import get_latest_ami, update_ssh_config, find_capacity_reservations


class TestAMIDiscovery:
    """Test AMI discovery operations."""

    def test_get_latest_ami_success(self):
        """Test successful AMI discovery."""
        mock_client = Mock()
        mock_client.describe_images.return_value = {
            "Images": [
                {
                    "ImageId": "ami-old",
                    "Name": "Old AMI",
                    "CreationDate": "2023-01-01T00:00:00.000Z",
                },
                {
                    "ImageId": "ami-new",
                    "Name": "New AMI",
                    "CreationDate": "2024-01-01T00:00:00.000Z",
                },
            ]
        }

        ami_config = {
            "name_filter": "Deep Learning*",
            "owner": "amazon",
            "architecture": "x86_64",
        }

        ami_id = get_latest_ami(mock_client, ami_config)

        assert ami_id == "ami-new"
        mock_client.describe_images.assert_called_once()


class TestSSHConfig:
    """Test SSH configuration management."""

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch("builtins.open", new_callable=mock_open, read_data="")
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_new_entry(self, mock_chmod, mock_file, mock_exists):
        """Test adding new SSH config entry."""
        mock_exists.return_value = False

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ubuntu",
        }

        update_ssh_config("test-host", "1.2.3.4", "test-key", ssh_config)

        mock_file.assert_called()
        written_content = "".join(call.args[0] for call in mock_file().write.call_args_list)
        assert "Host test-host" in written_content
        assert "HostName 1.2.3.4" in written_content
        assert "User ubuntu" in written_content

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch(
        "builtins.open", new_callable=mock_open, read_data="Host old-host\n    HostName 5.6.7.8\n"
    )
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_existing_file(self, mock_chmod, mock_file, mock_exists):
        """Test updating SSH config with existing entries."""
        mock_exists.return_value = True

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ec2-user",
        }

        update_ssh_config("new-host", "1.2.3.4", "new-key", ssh_config)

        mock_file.assert_called()
        written_content = "".join(call.args[0] for call in mock_file().write.call_args_list)
        assert "Host new-host" in written_content
        assert "User ec2-user" in written_content

    def test_get_latest_ami_no_images(self):
        """Test AMI discovery when no images found."""
        import sys

        mock_client = Mock()
        mock_client.describe_images.return_value = {"Images": []}

        ami_config = {
            "name_filter": "Deep Learning*",
            "owner": "amazon",
            "architecture": "x86_64",
        }

        with pytest.raises(SystemExit):
            get_latest_ami(mock_client, ami_config)

    def test_get_latest_ami_multiple_images(self):
        """Test AMI discovery with multiple images."""
        mock_client = Mock()
        mock_client.describe_images.return_value = {
            "Images": [
                {
                    "ImageId": "ami-old1",
                    "Name": "Old AMI 1",
                    "CreationDate": "2023-01-01T00:00:00.000Z",
                },
                {
                    "ImageId": "ami-old2",
                    "Name": "Old AMI 2",
                    "CreationDate": "2023-06-01T00:00:00.000Z",
                },
                {
                    "ImageId": "ami-new",
                    "Name": "New AMI",
                    "CreationDate": "2024-01-01T00:00:00.000Z",
                },
            ]
        }

        ami_config = {
            "name_filter": "Deep Learning*",
            "owner": "amazon",
            "architecture": "x86_64",
        }

        ami_id = get_latest_ami(mock_client, ami_config)

        assert ami_id == "ami-new"


class TestSSHConfigAdvanced:
    """Test advanced SSH configuration scenarios."""

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch("builtins.open", new_callable=mock_open)
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_replace_existing(self, mock_chmod, mock_file, mock_exists):
        """Test updating SSH config when host already exists."""
        mock_exists.return_value = True
        existing_config = """Host test-host
    HostName 1.2.3.4
    User ubuntu

Host other-host
    HostName 5.6.7.8
"""
        mock_file.return_value.read.return_value = existing_config

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ubuntu",
        }

        update_ssh_config("test-host", "9.10.11.12", "new-key", ssh_config)

        # Should have been called to write
        assert mock_file().write.called

    @patch("ec2_bootstrap.ec2.instance.Path.exists")
    @patch("builtins.open", new_callable=mock_open, read_data="")
    @patch("ec2_bootstrap.ec2.instance.os.chmod")
    def test_update_ssh_config_custom_user(self, mock_chmod, mock_file, mock_exists):
        """Test SSH config with custom user."""
        mock_exists.return_value = False

        ssh_config = {
            "config_path": "~/.ssh/config",
            "key_path_template": "~/.ssh/{key_name}.pem",
            "user": "ec2-user",
        }

        update_ssh_config("test-host", "1.2.3.4", "test-key", ssh_config)

        written_content = "".join(call.args[0] for call in mock_file().write.call_args_list)
        assert "User ec2-user" in written_content


class TestCapacityReservations:
    """Test capacity reservation discovery."""

    def test_find_capacity_reservations_success(self):
        """Test finding available open capacity reservations."""
        mock_client = Mock()
        mock_client.describe_capacity_reservations.return_value = {
            "CapacityReservations": [
                {
                    "CapacityReservationId": "cr-12345",
                    "InstanceType": "g4dn.xlarge",
                    "InstanceMatchCriteria": "open",
                    "AvailableInstanceCount": 5,
                    "AvailabilityZone": "us-west-2a",
                    "State": "active",
                },
                {
                    "CapacityReservationId": "cr-67890",
                    "InstanceType": "g4dn.xlarge",
                    "InstanceMatchCriteria": "open",
                    "AvailableInstanceCount": 3,
                    "AvailabilityZone": "us-west-2b",
                    "State": "active",
                },
            ]
        }

        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2", "open")

        assert len(crs) == 2
        assert crs[0]["id"] == "cr-12345"
        assert crs[0]["available"] == 5
        assert crs[0]["az"] == "us-west-2a"
        assert crs[0]["type"] == "open"
        assert crs[1]["id"] == "cr-67890"
        assert crs[1]["type"] == "open"

    def test_find_capacity_reservations_no_available(self):
        """Test when no capacity reservations have available capacity."""
        mock_client = Mock()
        mock_client.describe_capacity_reservations.return_value = {
            "CapacityReservations": [
                {
                    "CapacityReservationId": "cr-12345",
                    "InstanceType": "g4dn.xlarge",
                    "InstanceMatchCriteria": "open",
                    "AvailableInstanceCount": 0,
                    "AvailabilityZone": "us-west-2a",
                    "State": "active",
                }
            ]
        }

        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2")

        assert len(crs) == 0

    def test_find_capacity_reservations_targeted_only(self):
        """Test finding targeted capacity reservations."""
        mock_client = Mock()
        mock_client.describe_capacity_reservations.return_value = {
            "CapacityReservations": [
                {
                    "CapacityReservationId": "cr-12345",
                    "InstanceType": "g4dn.xlarge",
                    "InstanceMatchCriteria": "targeted",
                    "AvailableInstanceCount": 5,
                    "AvailabilityZone": "us-west-2a",
                    "State": "active",
                }
            ]
        }

        # Should not find targeted CRs when looking for open
        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2", "open")
        assert len(crs) == 0

        # Should find targeted CRs when specifically looking for them
        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2", "targeted")
        assert len(crs) == 1
        assert crs[0]["id"] == "cr-12345"
        assert crs[0]["type"] == "targeted"

    def test_find_capacity_reservations_empty_response(self):
        """Test when no capacity reservations exist."""
        mock_client = Mock()
        mock_client.describe_capacity_reservations.return_value = {"CapacityReservations": []}

        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2")

        assert len(crs) == 0

    def test_find_capacity_reservations_any_types(self):
        """Test finding any available capacity reservations (both open and targeted)."""
        mock_client = Mock()
        mock_client.describe_capacity_reservations.return_value = {
            "CapacityReservations": [
                {
                    "CapacityReservationId": "cr-open",
                    "InstanceType": "g4dn.xlarge",
                    "InstanceMatchCriteria": "open",
                    "AvailableInstanceCount": 5,
                    "AvailabilityZone": "us-west-2a",
                    "State": "active",
                },
                {
                    "CapacityReservationId": "cr-targeted",
                    "InstanceType": "g4dn.xlarge",
                    "InstanceMatchCriteria": "targeted",
                    "AvailableInstanceCount": 3,
                    "AvailabilityZone": "us-west-2b",
                    "State": "active",
                },
            ]
        }

        # Should find both when preference is 'any'
        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2", "any")
        assert len(crs) == 2
        assert crs[0]["id"] == "cr-open"
        assert crs[0]["type"] == "open"
        assert crs[1]["id"] == "cr-targeted"
        assert crs[1]["type"] == "targeted"

    def test_find_capacity_reservations_client_error(self):
        """Test handling of AWS API errors."""
        mock_client = Mock()
        mock_client.describe_capacity_reservations.side_effect = ClientError(
            {"Error": {"Code": "UnauthorizedOperation", "Message": "Not authorized"}},
            "DescribeCapacityReservations",
        )

        crs = find_capacity_reservations(mock_client, "g4dn.xlarge", "us-west-2", "open")

        assert len(crs) == 0
