"""
Download BSNL DLT data from official portal.

Scrapes https://www.ucc-bsnl.co.in/ for latest DLT headers file.
"""

import logging
import requests
from pathlib import Path
from datetime import datetime
import time

logger = logging.getLogger(__name__)


def get_download_url() -> str:
    """
    Get download URL from BSNL UCC portal.

    Returns:
        URL to download DLT headers file

    Raises:
        RuntimeError: If URL cannot be found
    """

    try:
        from bs4 import BeautifulSoup
    except ImportError:
        raise ImportError("beautifulsoup4 required. Run: pip install beautifulsoup4")

    logger.info("Fetching BSNL UCC portal...")

    try:
        response = requests.get(
            "https://www.ucc-bsnl.co.in/",
            timeout=10,
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # Look for download links to zip files
        links = soup.find_all('a', href=True)

        download_url = None
        for link in links:
            href = link.get('href', '')
            # Look for DLT headers file (usually zip)
            if 'DLT' in href.upper() or 'header' in href.lower():
                if '.zip' in href.lower():
                    if href.startswith('http'):
                        download_url = href
                    else:
                        # Relative URL
                        base = "https://www.ucc-bsnl.co.in"
                        download_url = base + href if href.startswith('/') else base + '/' + href
                    logger.info(f"Found download link: {download_url}")
                    break

        if not download_url:
            # Fallback - try common URL patterns
            logger.warning("Could not find link, trying common URL patterns...")

            patterns = [
                "https://www.ucc-bsnl.co.in/download/DLT_HEADERS.zip",
                "https://www.ucc-bsnl.co.in/downloads/DLT_HEADERS.zip",
                "https://www.ucc-bsnl.co.in/DLT_HEADERS.zip",
            ]

            for pattern in patterns:
                logger.info(f"Trying: {pattern}")
                try:
                    head = requests.head(pattern, timeout=5)
                    if head.status_code == 200:
                        download_url = pattern
                        logger.info(f"✅ Found: {pattern}")
                        break
                except:
                    continue

        if not download_url:
            raise RuntimeError("Could not find DLT headers download link")

        return download_url

    except Exception as e:
        logger.error(f"Error fetching portal: {e}")
        raise


def download_file(url: str, output_path: str, max_retries: int = 3) -> Path:
    """
    Download file from URL with retry logic.

    Args:
        url: Download URL
        output_path: Where to save file
        max_retries: Number of retry attempts

    Returns:
        Path to downloaded file

    Raises:
        RuntimeError: If download fails after all retries
    """

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(f"Downloading from: {url}")
    logger.info(f"Saving to: {output_path}")

    for attempt in range(max_retries):
        try:
            response = requests.get(
                url,
                timeout=60,
                headers={'User-Agent': 'Mozilla/5.0'},
                stream=True
            )
            response.raise_for_status()

            # Get file size
            total_size = int(response.headers.get('content-length', 0))

            # Download with progress
            downloaded = 0
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)

                        if total_size:
                            percent = (downloaded / total_size) * 100
                            logger.info(f"Downloaded: {percent:.1f}% ({downloaded/1024/1024:.1f} MB)")

            logger.info(f"✅ Download complete: {output_path} ({output_path.stat().st_size / 1024 / 1024:.1f} MB)")
            return output_path

        except Exception as e:
            logger.warning(f"Attempt {attempt + 1}/{max_retries} failed: {e}")

            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                logger.info(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                raise RuntimeError(f"Download failed after {max_retries} attempts: {e}")


def download_latest_dlt(output_dir: str = "datasets/raw") -> Path:
    """
    Download latest DLT data from BSNL portal.

    Args:
        output_dir: Directory to save downloaded file

    Returns:
        Path to downloaded zip file
    """

    logger.info("=" * 60)
    logger.info("Downloading latest BSNL DLT data")
    logger.info("=" * 60)

    try:
        # Get download URL
        url = get_download_url()
        logger.info(f"Download URL: {url}\n")

        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d")
        output_file = Path(output_dir) / f"DLT_HEADERS_{timestamp}.zip"

        # Download file
        downloaded_path = download_file(url, str(output_file))

        logger.info("\n" + "=" * 60)
        logger.info("✅ Download successful!")
        logger.info("=" * 60)

        return downloaded_path

    except Exception as e:
        logger.error(f"\n❌ Download failed: {e}")
        logger.error("Fallback: Use reference_files/DLT_HEADERS_05-01-2026_split_10_parts/")
        raise


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    download_latest_dlt()
