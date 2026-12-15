"""
Extract ZIP files containing BSNL DLT data.
"""

import logging
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_zip(zip_path: str, extract_to: str = None) -> Path:
    """
    Extract ZIP file containing BSNL DLT data.

    Args:
        zip_path: Path to zip file
        extract_to: Directory to extract to (defaults to zip location)

    Returns:
        Path to extraction directory

    Raises:
        FileNotFoundError: If zip file doesn't exist
        zipfile.BadZipFile: If zip is corrupted
    """

    zip_path = Path(zip_path)

    if not zip_path.exists():
        raise FileNotFoundError(f"Zip file not found: {zip_path}")

    if extract_to is None:
        extract_to = zip_path.parent / zip_path.stem
    else:
        extract_to = Path(extract_to)

    logger.info(f"Extracting: {zip_path}")
    logger.info(f"To: {extract_to}")

    try:
        extract_to.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # List contents
            file_list = zip_ref.namelist()
            logger.info(f"Found {len(file_list)} files in zip")

            # Extract with progress
            for i, file in enumerate(file_list, 1):
                logger.info(f"Extracting {i}/{len(file_list)}: {file}")
                zip_ref.extract(file, extract_to)

        logger.info(f"✅ Extraction complete: {extract_to}")

        return extract_to

    except zipfile.BadZipFile as e:
        logger.error(f"Corrupted zip file: {e}")
        raise
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise


def find_pdf_files(directory: str) -> list:
    """
    Find all PDF files in a directory.

    Args:
        directory: Directory to search

    Returns:
        List of PDF file paths
    """

    directory = Path(directory)
    pdf_files = list(directory.glob("**/*.pdf"))

    logger.info(f"Found {len(pdf_files)} PDF files in {directory}")
    for pdf in sorted(pdf_files):
        logger.info(f"  - {pdf.name}")

    return sorted(pdf_files)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Example usage
    import sys
    if len(sys.argv) > 1:
        extract_zip(sys.argv[1])
