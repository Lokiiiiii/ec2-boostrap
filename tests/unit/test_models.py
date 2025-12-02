"""Tests for model discovery."""

from unittest.mock import Mock, patch

from ec2_bootstrap.models.discovery import get_trending_vllm_models


class TestModelDiscovery:
    """Test HuggingFace model discovery."""

    @patch("ec2_bootstrap.models.discovery.scrape_huggingface_models_selenium")
    def test_get_trending_models_selenium_success(self, mock_scrape):
        """Test model discovery with Selenium."""
        mock_scrape.return_value = [
            "TinyLlama/TinyLlama-1.1B-Chat-v1.0",
            "Qwen/Qwen2.5-0.5B-Instruct",
        ]

        discovery_config = {
            "enabled": True,
            "max_params": "1B",
            "limit": 10,
            "url": "https://huggingface.co/models",
            "filters": {
                "exclude_keywords": ["gguf", "gptq", "awq"],
                "include_sizes": ["1b", "0.5b"],
            },
        }

        models = get_trending_vllm_models(discovery_config)

        assert len(models) == 2
        assert "TinyLlama/TinyLlama-1.1B-Chat-v1.0" in models
        mock_scrape.assert_called_once_with(discovery_config)

    @patch("ec2_bootstrap.models.discovery.scrape_huggingface_models_selenium")
    @patch("requests.get")
    def test_get_trending_models_api_fallback(self, mock_get, mock_scrape):
        """Test model discovery falls back to API when Selenium fails."""
        mock_scrape.return_value = []

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {"id": "TinyLlama/TinyLlama-1.1B-Chat-v1.0"},
            {"id": "Qwen/Qwen2.5-0.5B-Instruct"},
            {"id": "meta-llama/Llama-2-7b-hf"},  # Should be excluded
        ]
        mock_get.return_value = mock_response

        discovery_config = {
            "enabled": True,
            "max_params": "1B",
            "limit": 10,
            "api_url": "https://huggingface.co/api/models",
            "api_params": {"sort": "downloads", "limit": 100, "filter": "text-generation"},
            "filters": {
                "exclude_keywords": ["7b", "8b", "13b"],
                "include_sizes": ["1b", "0.5b"],
            },
        }

        models = get_trending_vllm_models(discovery_config)

        assert len(models) == 2
        assert "TinyLlama/TinyLlama-1.1B-Chat-v1.0" in models
        assert "Qwen/Qwen2.5-0.5B-Instruct" in models
        assert "meta-llama/Llama-2-7b-hf" not in models

    @patch("ec2_bootstrap.models.discovery.scrape_huggingface_models_selenium")
    @patch("requests.get")
    def test_get_trending_models_respects_limit(self, mock_get, mock_scrape):
        """Test model discovery respects limit configuration."""
        mock_scrape.return_value = []

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{"id": f"model/tiny-{i}b"} for i in range(20)]
        mock_get.return_value = mock_response

        discovery_config = {
            "limit": 5,
            "api_url": "https://huggingface.co/api/models",
            "api_params": {"sort": "downloads", "limit": 100},
            "filters": {
                "exclude_keywords": [],
                "include_sizes": ["b"],
            },
        }

        models = get_trending_vllm_models(discovery_config)

        assert len(models) <= 5

    @patch("ec2_bootstrap.models.discovery.scrape_huggingface_models_selenium")
    @patch("requests.get")
    def test_get_trending_models_api_error(self, mock_get, mock_scrape):
        """Test model discovery when both Selenium and API fail."""
        mock_scrape.return_value = []
        mock_get.side_effect = Exception("API error")

        discovery_config = {
            "enabled": True,
            "limit": 10,
            "api_url": "https://huggingface.co/api/models",
            "filters": {"exclude_keywords": [], "include_sizes": ["1b"]},
        }

        models = get_trending_vllm_models(discovery_config)

        assert models == []

    @patch("ec2_bootstrap.models.discovery.scrape_huggingface_models_selenium")
    @patch("requests.get")
    def test_get_trending_models_api_bad_response(self, mock_get, mock_scrape):
        """Test model discovery with bad API response."""
        mock_scrape.return_value = []

        mock_response = Mock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        discovery_config = {
            "limit": 10,
            "api_url": "https://huggingface.co/api/models",
            "filters": {"exclude_keywords": [], "include_sizes": ["1b"]},
        }

        models = get_trending_vllm_models(discovery_config)

        assert models == []
