"""
Container management - Docker Hub and ECR Public tag fetching.
"""

import re

import requests
from packaging import version

from ec2_bootstrap.containers.selenium_utils import check_selenium_available


def get_dockerhub_tags(repository, tag_regex, count=1, registry_config=None):
    """Get latest tags from Docker Hub matching regex."""
    if registry_config is None:
        registry_config = {}

    api_url = registry_config.get("api_url", "https://hub.docker.com/v2/repositories")
    page_size = registry_config.get("page_size", 100)
    timeout = registry_config.get("timeout_seconds", 10)

    try:
        url = f"{api_url}/{repository}/tags"
        params = {"page_size": page_size}
        response = requests.get(url, params=params, timeout=timeout)
        response.raise_for_status()

        tags = response.json().get("results", [])
        pattern = re.compile(tag_regex)
        matching_tags = [tag["name"] for tag in tags if pattern.match(tag["name"])]

        if not matching_tags:
            return []

        # Sort by version
        def extract_version(tag):
            version_match = re.search(r"(\d+\.\d+\.\d+)", tag)
            if version_match:
                return version.parse(version_match.group(1))
            return version.parse("0.0.0")

        matching_tags.sort(key=extract_version, reverse=True)
        return matching_tags[:count]

    except Exception as e:
        print(f"  Warning: Could not fetch tags for {repository}: {e}")
        return []


def scrape_ecr_gallery_tags_selenium(repository, registry_config=None):
    """
    Scrape ECR Gallery tags using Selenium by clicking 'Image tags' button.
    """
    if registry_config is None:
        registry_config = {}

    gallery_url = registry_config.get("gallery_url", "https://gallery.ecr.aws")
    page_load_wait = registry_config.get("page_load_wait_seconds", 5)
    button_click_wait = registry_config.get("button_click_wait_seconds", 3)
    tag_pattern_str = registry_config.get("tag_pattern", r"^\d+\.\d+\.\d+[-\w.]+$")
    filter_keywords = registry_config.get(
        "filter_keywords", ["gpu", "cpu", "ubuntu", "sagemaker", "py3", "cu1"]
    )

    try:
        if not check_selenium_available():
            return []

        import time

        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By

        repo_path = repository.replace("public.ecr.aws/", "").replace("gallery.ecr.aws/", "")
        url = f"{gallery_url}/{repo_path}"

        print(f"  Scraping {url} with headless browser...")

        chrome_options = Options()
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")

        driver = webdriver.Chrome(options=chrome_options)

        try:
            driver.get(url)
            time.sleep(page_load_wait)

            # Find and click the 'Image tags' button
            print("  Looking for 'Image tags' button...")
            buttons = driver.find_elements(By.TAG_NAME, "button")

            clicked = False
            for btn in buttons:
                if "image tag" in btn.text.lower():
                    print("  Clicking 'Image tags' button...")
                    btn.click()
                    time.sleep(button_click_wait)
                    clicked = True
                    break

            if not clicked:
                print("  Warning: Could not find 'Image tags' button")
                return []

            # Extract tags from table rows
            print("  Extracting tags from table...")
            rows = driver.find_elements(By.TAG_NAME, "tr")

            tags = []
            tag_pattern = re.compile(tag_pattern_str)

            for row in rows:
                text = row.text.strip()
                first_line = text.split("\n")[0] if text else ""

                if tag_pattern.match(first_line):
                    if any(kw in first_line for kw in filter_keywords):
                        if first_line not in tags:
                            tags.append(first_line)

            print(f"  Found {len(tags)} tags")
            return tags

        finally:
            driver.quit()

    except Exception as e:
        print(f"  Error scraping ECR Gallery: {e}")
        return []


def get_ecr_public_tags(repository, tag_regex, count=1, registry_config=None):
    """Get latest tags from ECR Public matching regex using Selenium."""
    if registry_config is None:
        registry_config = {}

    gallery_url = registry_config.get("gallery_url", "https://gallery.ecr.aws")

    try:
        pattern = re.compile(tag_regex)

        scraped_tags = scrape_ecr_gallery_tags_selenium(repository, registry_config)

        if not scraped_tags:
            repo_path = repository.replace("public.ecr.aws/", "").replace("gallery.ecr.aws/", "")
            print(f"  Error: Could not scrape tags from {repository}")
            print(f"  Ensure Chrome/Chromium is installed and visit: {gallery_url}/{repo_path}")
            return []

        print(f"  Scraped {len(scraped_tags)} tags from ECR Gallery")
        matching_tags = [tag for tag in scraped_tags if pattern.match(tag)]

        if not matching_tags:
            print(f"  Warning: No tags matching pattern '{tag_regex}'")
            return []

        # Sort by version
        def extract_version(tag):
            version_match = re.search(r"(\d+\.\d+\.\d+)", tag)
            if version_match:
                return version.parse(version_match.group(1))
            return version.parse("0.0.0")

        matching_tags.sort(key=extract_version, reverse=True)
        return matching_tags[:count]

    except Exception as e:
        print(f"  Error processing ECR tags for {repository}: {e}")
        return []


def get_container_tags(container_config, registries_config=None):
    """Get tags for a container based on its config."""
    if registries_config is None:
        registries_config = {}

    repository = container_config["repository"]
    tag_regex = container_config["tag_regex"]
    registry = container_config.get("registry", "docker.io")
    count = container_config.get("count", 1)

    registry_config = registries_config.get(registry, {})

    if registry == "ecr-public":
        return get_ecr_public_tags(repository, tag_regex, count, registry_config)
    else:
        return get_dockerhub_tags(repository, tag_regex, count, registry_config)
