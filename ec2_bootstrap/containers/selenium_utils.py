"""
Selenium utilities for web scraping.

Provides headless browser functionality for scraping JavaScript-rendered pages.
"""


def check_selenium_available():
    """Check if Selenium and Chrome/Chromium are available."""
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options

        # Try to initialize a driver to check if Chrome is available
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")

        try:
            driver = webdriver.Chrome(options=chrome_options)
            driver.quit()
            return True
        except Exception:
            return False
    except ImportError:
        return False
