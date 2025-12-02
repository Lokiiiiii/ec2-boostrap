"""Tests for Selenium utilities."""

from ec2_bootstrap.containers.selenium_utils import check_selenium_available


class TestSeleniumUtils:
    """Test Selenium utility functions."""

    def test_check_selenium_available(self):
        """Test Selenium availability check."""
        # This will test the actual import behavior
        result = check_selenium_available()

        # Should return True or False depending on environment
        assert isinstance(result, bool)
