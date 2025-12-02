"""Tests for container tag fetching."""

from unittest.mock import Mock, patch

from ec2_bootstrap.containers.discovery import get_container_tags, get_dockerhub_tags


class TestDockerHubTags:
    """Test Docker Hub tag fetching."""

    @patch("ec2_bootstrap.containers.discovery.requests.get")
    def test_get_dockerhub_tags_success(self, mock_get):
        """Test successful Docker Hub tag fetching."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {"name": "v1.2.3"},
                {"name": "v1.2.2"},
                {"name": "v1.2.1"},
                {"name": "latest"},
            ]
        }
        mock_get.return_value = mock_response

        registry_config = {
            "api_url": "https://hub.docker.com/v2/repositories",
            "page_size": 100,
            "timeout_seconds": 10,
        }

        tags = get_dockerhub_tags(
            "test/repo", r"^v\d+\.\d+\.\d+$", count=2, registry_config=registry_config
        )

        assert len(tags) == 2
        assert tags[0] == "v1.2.3"
        assert tags[1] == "v1.2.2"
        mock_get.assert_called_once()

    @patch("ec2_bootstrap.containers.discovery.requests.get")
    def test_get_dockerhub_tags_no_matches(self, mock_get):
        """Test Docker Hub tag fetching with no matching tags."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {"name": "latest"},
                {"name": "dev"},
            ]
        }
        mock_get.return_value = mock_response

        tags = get_dockerhub_tags("test/repo", r"^v\d+\.\d+\.\d+$", count=1)

        assert tags == []

    @patch("ec2_bootstrap.containers.discovery.requests.get")
    def test_get_dockerhub_tags_with_custom_config(self, mock_get):
        """Test Docker Hub tag fetching with custom registry config."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": [{"name": "v1.0.0"}]}
        mock_get.return_value = mock_response

        registry_config = {
            "api_url": "https://custom.registry.com/v2/repositories",
            "page_size": 50,
            "timeout_seconds": 5,
        }

        get_dockerhub_tags(
            "test/repo", r"^v\d+\.\d+\.\d+$", count=1, registry_config=registry_config
        )

        call_args = mock_get.call_args
        assert "https://custom.registry.com/v2/repositories/test/repo/tags" in call_args[0][0]
        assert call_args[1]["params"]["page_size"] == 50
        assert call_args[1]["timeout"] == 5


class TestContainerTags:
    """Test container tag fetching dispatcher."""

    @patch("ec2_bootstrap.containers.discovery.get_dockerhub_tags")
    def test_get_container_tags_dockerhub(self, mock_dockerhub):
        """Test getting tags for Docker Hub container."""
        mock_dockerhub.return_value = ["v1.0.0"]

        container_config = {
            "repository": "test/repo",
            "tag_regex": r"^v\d+\.\d+\.\d+$",
            "registry": "docker.io",
            "count": 1,
        }
        registries_config = {"docker.io": {"api_url": "https://hub.docker.com/v2/repositories"}}

        tags = get_container_tags(container_config, registries_config)

        assert tags == ["v1.0.0"]
        mock_dockerhub.assert_called_once_with(
            "test/repo",
            r"^v\d+\.\d+\.\d+$",
            1,
            {"api_url": "https://hub.docker.com/v2/repositories"},
        )

    @patch("ec2_bootstrap.containers.discovery.get_ecr_public_tags")
    def test_get_container_tags_ecr(self, mock_ecr):
        """Test getting tags for ECR Public container."""
        mock_ecr.return_value = ["1.0.0-gpu"]

        container_config = {
            "repository": "public.ecr.aws/test/repo",
            "tag_regex": r"^\d+\.\d+\.\d+-gpu$",
            "registry": "ecr-public",
            "count": 1,
        }
        registries_config = {"ecr-public": {"gallery_url": "https://gallery.ecr.aws"}}

        tags = get_container_tags(container_config, registries_config)

        assert tags == ["1.0.0-gpu"]
        mock_ecr.assert_called_once()

    @patch("ec2_bootstrap.containers.discovery.requests.get")
    def test_get_dockerhub_tags_error(self, mock_get):
        """Test Docker Hub tag fetching with error."""
        mock_get.side_effect = Exception("Network error")

        tags = get_dockerhub_tags("test/repo", r"^v\d+\.\d+\.\d+$", count=1)

        assert tags == []

    @patch("ec2_bootstrap.containers.discovery.requests.get")
    def test_get_dockerhub_tags_version_sorting(self, mock_get):
        """Test that tags are sorted by version correctly."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {"name": "v1.2.1"},
                {"name": "v1.10.0"},
                {"name": "v1.2.10"},
                {"name": "v2.0.0"},
            ]
        }
        mock_get.return_value = mock_response

        tags = get_dockerhub_tags("test/repo", r"^v\d+\.\d+\.\d+$", count=10)

        # Should be sorted by version, not string
        assert tags[0] == "v2.0.0"
        assert tags[1] == "v1.10.0"
        assert tags[2] == "v1.2.10"
        assert tags[3] == "v1.2.1"
