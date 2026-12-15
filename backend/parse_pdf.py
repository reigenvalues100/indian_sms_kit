"""
PDF parser for BSNL DLT data.

Extracts table data from scanned/OCR'd PDF files.
Uses pdfplumber for better handling of OCR'd documents.
"""

import logging
from pathlib import Path
from typing import Optional
import pdfplumber
import pandas as pd

logger = logging.getLogger(__name__)


def parse_pdf(pdf_path: str, start_page: Optional[int] = None, end_page: Optional[int] = None) -> pd.DataFrame:
    """
    Parse BSNL DLT PDF file and extract data.

    Args:
        pdf_path: Path to PDF file
        start_page: Start page (1-indexed, default None = start from page 1)
        end_page: End page (inclusive, default None = go to last page)

    Returns:
        DataFrame with columns: s_no, header, entity_name, purpose

    Raises:
        FileNotFoundError: If PDF not found
        ValueError: If PDF format invalid
    """

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    all_rows = []

    try:
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
            start = (start_page - 1) if start_page else 0
            end = end_page if end_page else total_pages

            page_range_str = f"pages {start + 1}-{end}" if start_page or end_page else f"all {total_pages} pages"
            logger.info(f"Parsing PDF: {pdf_path} ({page_range_str})")

            for page_num, page in enumerate(pdf.pages[start:end], start=start + 1):
                # Extract text
                text = page.extract_text()

                # Try to extract table
                tables = page.extract_tables()

                if tables:
                    for table in tables:
                        for row in table:
                            if row and len(row) >= 3:
                                # Clean row data
                                clean_row = [str(cell).strip() if cell else None for cell in row]

                                # Skip header rows
                                if clean_row[0] and clean_row[0].lower() in ["s.no", "s. no", "s no"]:
                                    continue

                                all_rows.append({
                                    "s_no": clean_row[0] if len(clean_row) > 0 else None,
                                    "header": clean_row[1] if len(clean_row) > 1 else None,
                                    "entity_name": clean_row[2] if len(clean_row) > 2 else None,
                                    "purpose": clean_row[3] if len(clean_row) > 3 else None,
                                })

                if page_num % 100 == 0:
                    logger.info(f"  Processed {page_num} pages, {len(all_rows)} rows extracted")

        logger.info(f"✅ Extracted {len(all_rows)} rows from {pdf_path}")

        if not all_rows:
            raise ValueError(f"No data extracted from PDF: {pdf_path}")

        # Create DataFrame
        df = pd.DataFrame(all_rows)

        # Clean up data types
        df["s_no"] = pd.to_numeric(df["s_no"], errors="coerce")

        return df

    except Exception as e:
        logger.error(f"Error parsing PDF {pdf_path}: {str(e)}")
        raise


def parse_multiple_pdfs(pdf_dir: str) -> pd.DataFrame:
    """
    Parse multiple PDF files and combine results.

    Useful for split PDF files (e.g., 10 parts).

    Args:
        pdf_dir: Directory containing PDF files

    Returns:
        Combined DataFrame from all PDFs
    """

    pdf_dir = Path(pdf_dir)
    pdf_files = sorted(pdf_dir.glob("*.pdf"))

    if not pdf_files:
        raise FileNotFoundError(f"No PDFs found in {pdf_dir}")

    all_dfs = []
    for pdf_file in pdf_files:
        logger.info(f"Processing: {pdf_file.name}")
        try:
            df = parse_pdf(str(pdf_file))
            all_dfs.append(df)
        except Exception as e:
            logger.warning(f"Failed to parse {pdf_file.name}: {str(e)}")
            continue

    if not all_dfs:
        raise ValueError(f"Failed to parse any PDFs from {pdf_dir}")

    # Combine all DataFrames
    combined_df = pd.concat(all_dfs, ignore_index=True)
    logger.info(f"✅ Combined {len(all_dfs)} PDFs: {len(combined_df)} total rows")

    return combined_df
