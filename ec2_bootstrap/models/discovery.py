"""
HuggingFace model discovery and downloading.
"""

from ec2_bootstrap.containers.selenium_utils import check_selenium_available


def scrape_huggingface_models_selenium(discovery_config):
    """
    Scrape HuggingFace models page using Selenium with proper filters.
    Uses HuggingFace's built-in parameter filtering for accuracy.
    """
    max_params = discovery_config.get("max_params", "1B")
    limit = discovery_config.get("limit", 10)
    base_url = discovery_config.get("url", "https://huggingface.co/models")
    page_wait = discovery_config.get("page_load_wait_seconds", 8)
    filters = discovery_config.get("filters", {})
    exclude_keywords = filters.get("exclude_keywords", [])

    try:
        if not check_selenium_available():
            return []

        import time

        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By

        # Use HuggingFace's parameter filter for ≤1B models with vLLM support
        url = f"{base_url}?num_parameters=min:0,max:{max_params}&apps=vllm&sort=trending"

        print(f"  Scraping HuggingFace with filters (≤{max_params}, vLLM, trending)...")

        chrome_options = Options()
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")

        driver = webdriver.Chrome(options=chrome_options)

        try:
            driver.get(url)
            time.sleep(page_wait)

            # Find model cards - HuggingFace uses article elements
            links = driver.find_elements(By.CSS_SELECTOR, 'article a[href^="/"]')

            models = []
            seen = set()

            for link in links:
                try:
                    href = link.get_attribute("hre")
                    if not href:
                        continue

                    # Extract model ID from href
                    model_id = href.replace("https://huggingface.co/", "").strip("/")
                    model_id = model_id.split("?")[0]  # Remove query params

                    # Validate format: username/model-name
                    if "/" not in model_id or model_id.count("/") != 1:
                        continue

                    # Skip non-model pages
                    if any(x in model_id for x in ["spaces", "datasets", "docs", "blog"]):
                        continue

                    # Skip models matching exclude keywords
                    if any(x in model_id.lower() for x in exclude_keywords):
                        continue

                    if model_id not in seen:
                        seen.add(model_id)
                        models.append(model_id)

                        if len(models) >= limit:
                            break

                except Exception:
                    continue

            return models

        finally:
            driver.quit()

    except Exception as e:
        print(f"  Error scraping HuggingFace: {e}")
        return []


def get_trending_vllm_models(discovery_config):
    """
    Get popular small vLLM-compatible models from HuggingFace.

    Uses Selenium to scrape filtered models from HuggingFace with proper
    parameter and vLLM compatibility filters. Falls back to API if Selenium unavailable.
    """
    import requests

    limit = discovery_config.get("limit", 10)
    api_url = discovery_config.get("api_url", "https://huggingface.co/api/models")
    api_params = discovery_config.get(
        "api_params", {"sort": "downloads", "limit": 100, "filter": "text-generation"}
    )
    filters = discovery_config.get("filters", {})
    exclude_keywords = filters.get("exclude_keywords", [])
    include_sizes = filters.get("include_sizes", [])

    try:
        # Try Selenium scraping with HuggingFace's built-in filters
        scraped_models = scrape_huggingface_models_selenium(discovery_config)

        if scraped_models:
            print(f"\nScraped {len(scraped_models)} trending models from HuggingFace:")
            for model in scraped_models[:5]:
                print(f"  - {model}")
            if len(scraped_models) > 5:
                print(f"  ... and {len(scraped_models) - 5} more")
            return scraped_models

        # Fallback to API approach
        print("\n  Selenium unavailable, using HuggingFace API...")

        response = requests.get(api_url, params=api_params, timeout=10)

        if response.status_code != 200:
            raise Exception(f"API returned {response.status_code}")

        models = response.json()

        if not isinstance(models, list):
            raise Exception("Unexpected API response format")

        # Filter for small models
        small_models = []
        for model in models:
            model_id = model.get("id", "")

            # Skip models matching exclude keywords
            if any(x in model_id.lower() for x in exclude_keywords):
                continue

            # Include models with small size indicators
            if any(size in model_id.lower() for size in include_sizes):
                small_models.append(model_id)
                if len(small_models) >= limit:
                    break

        if small_models:
            print(f"Fetched {len(small_models)} small models from HuggingFace API:")
            for model in small_models[:5]:
                print(f"  - {model}")
            if len(small_models) > 5:
                print(f"  ... and {len(small_models) - 5} more")
            return small_models

        print("\nError: No models found from HuggingFace")
        print("Ensure Chrome/Chromium is installed for Selenium scraping")
        return []

    except Exception as e:
        print(f"\nError: Could not fetch models from HuggingFace: {e}")
        print("Ensure Chrome/Chromium is installed for Selenium scraping")
        return []
