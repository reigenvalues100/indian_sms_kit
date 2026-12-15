"""
Complete SMSKit pipeline: Download → Extract → Process → Publish

This is the main entry point that handles the complete workflow:
1. Download latest BSNL DLT data from website
2. Extract ZIP file
3. Parse PDFs/CSVs
4. Normalize data
5. Classify entities
6. Validate quality
7. Save output
"""

import logging
import shutil
from pathlib import Path
from datetime import datetime

from .download_dlt import download_latest_dlt
from .extract_zip import extract_zip, find_pdf_files
from .parse_pdf import parse_multiple_pdfs
from .parse_csv import parse_csv
from .normalize import normalize
from .classify import classify
from .validate import validate
from .rebuild_dataset import clean, file_sha256

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_complete_pipeline(
    output_dir: str = "datasets/processed",
    use_local_zip: str = None,
    skip_download: bool = False
) -> dict:
    """
    Run complete pipeline from download to processed data.

    Args:
        output_dir: Where to save processed data
        use_local_zip: Use existing zip file instead of downloading
        skip_download: Skip download, parse reference files

    Returns:
        Pipeline result dict with status and stats
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 70)
    logger.info("🚀 SMSKit Complete Pipeline Started")
    logger.info("=" * 70)

    result = {
        "status": "success",
        "steps": {},
        "errors": [],
        "stats": {},
    }

    zip_file = None
    extracted_dir = None

    try:
        # Step 1: Download
        logger.info("\n📥 Step 1: Downloading BSNL DLT data...")
        try:
            if skip_download:
                logger.info("⏭️  Skipping download (using reference files)")
                result["steps"]["download"] = "⏭️  SKIPPED"
            elif use_local_zip:
                logger.info(f"Using local zip: {use_local_zip}")
                zip_file = Path(use_local_zip)
                if not zip_file.exists():
                    raise FileNotFoundError(f"Zip file not found: {use_local_zip}")
                result["steps"]["download"] = "✅ LOCAL"
            else:
                zip_file = download_latest_dlt("datasets/raw")
                result["steps"]["download"] = "✅ SUCCESS"

        except Exception as e:
            logger.error(f"Download failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Download: {str(e)}")
            return result

        # Step 2: Extract
        if zip_file and zip_file.exists():
            logger.info("\n📦 Step 2: Extracting ZIP file...")
            try:
                extracted_dir = extract_zip(str(zip_file), "datasets/extracted")
                result["steps"]["extract"] = "✅ SUCCESS"
                logger.info(f"Extracted to: {extracted_dir}")
            except Exception as e:
                logger.error(f"Extraction failed: {e}")
                result["status"] = "failed"
                result["errors"].append(f"Extract: {str(e)}")
                return result
        else:
            logger.info("No zip file to extract")
            extracted_dir = Path("datasets/extracted")

        # Step 3: Find PDF files
        logger.info("\n📄 Step 3: Locating PDF files...")
        try:
            if extracted_dir.exists():
                pdf_files = find_pdf_files(str(extracted_dir))
            else:
                # Fallback to reference files
                logger.info("Using reference files")
                pdf_files = find_pdf_files("reference_files/DLT_HEADERS_05-01-2026_split_10_parts")

            if not pdf_files:
                raise ValueError("No PDF files found")

            result["stats"]["pdf_files_found"] = len(pdf_files)
            result["steps"]["locate_pdfs"] = f"✅ FOUND {len(pdf_files)} files"

        except Exception as e:
            logger.error(f"PDF location failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Locate PDFs: {str(e)}")
            return result

        # Step 4: Parse
        logger.info("\n🔍 Step 4: Parsing PDF files...")
        try:
            logger.info(f"Parsing {len(pdf_files)} PDF files...")
            df = parse_multiple_pdfs(str(extracted_dir if extracted_dir.exists() else "reference_files/DLT_HEADERS_05-01-2026_split_10_parts"))

            result["steps"]["parse"] = "✅ SUCCESS"
            result["stats"]["rows_parsed"] = len(df)
            logger.info(f"Extracted {len(df)} rows")

        except Exception as e:
            logger.error(f"Parse failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Parse: {str(e)}")
            return result

        # Step 5: Normalize
        logger.info("\n🧹 Step 5: Normalizing data...")
        try:
            df = clean(normalize(df))
            result["steps"]["normalize"] = "✅ SUCCESS"
            result["stats"]["rows_normalized"] = len(df)

        except Exception as e:
            logger.error(f"Normalize failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Normalize: {str(e)}")
            return result

        # Step 6: Classify
        logger.info("\n🏷️  Step 6: Classifying entities...")
        try:
            df = classify(df)
            result["steps"]["classify"] = "✅ SUCCESS"
            result["stats"]["categories"] = df["category"].nunique()

        except Exception as e:
            logger.error(f"Classify failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Classify: {str(e)}")
            return result

        # Step 7: Validate
        logger.info("\n✅ Step 7: Validating data...")
        try:
            is_valid, validation_report = validate(df)
            result["steps"]["validate"] = "✅ PASS" if is_valid else "⚠️  WARNINGS"
            result["stats"]["hash"] = validation_report["stats"]["hash"]
            result["validation_report"] = validation_report

            if not is_valid:
                logger.warning("Validation had issues but continuing...")

        except Exception as e:
            logger.error(f"Validation failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Validate: {str(e)}")
            return result

        # Step 8: Save
        logger.info("\n💾 Step 8: Saving output...")
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d")
            parquet_path = output_dir / f"headers_{timestamp}.parquet"
            metadata_path = output_dir / f"metadata_{timestamp}.json"

            # Save parquet
            df.to_parquet(parquet_path, index=False)
            logger.info(f"✅ Saved: {parquet_path}")

            # Save metadata
            import json
            metadata = {
                "version": timestamp,
                "rows": len(df),
                "sha256": file_sha256(parquet_path),
                "categories": {k: int(v) for k, v in df["category"].value_counts().items()},
                "timestamp": datetime.now().isoformat(),
                "pdf_files_processed": result["stats"].get("pdf_files_found", 0),
            }
            with open(metadata_path, "w") as f:
                json.dump(metadata, f, indent=2)

            logger.info(f"✅ Saved: {metadata_path}")

            result["steps"]["save"] = "✅ SUCCESS"
            result["output"] = {
                "parquet": str(parquet_path),
                "metadata": str(metadata_path),
            }

        except Exception as e:
            logger.error(f"Save failed: {e}")
            result["status"] = "failed"
            result["errors"].append(f"Save: {str(e)}")
            return result

        # Success!
        logger.info("\n" + "=" * 70)
        logger.info("✅ Pipeline Complete - All Steps Successful")
        logger.info("=" * 70)
        logger.info(f"📊 Statistics:")
        logger.info(f"   PDF Files: {result['stats'].get('pdf_files_found', 'N/A')}")
        logger.info(f"   Rows Processed: {len(df):,}")
        logger.info(f"   Categories: {result['stats']['categories']}")
        logger.info(f"   Data Hash: {result['stats']['hash']}")
        logger.info(f"   Output: {result['output']}")

        return result

    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        result["status"] = "failed"
        result["errors"].append(str(e))
        return result

    finally:
        # Cleanup temporary extracted files (optional)
        if extracted_dir and extracted_dir.exists() and False:  # Set to True to auto-cleanup
            logger.info(f"Cleaning up: {extracted_dir}")
            shutil.rmtree(extracted_dir)


if __name__ == "__main__":
    # Run complete pipeline with download
    result = run_complete_pipeline(
        skip_download=False,  # Set to True to skip download and use reference files
        output_dir="datasets/processed"
    )

    print(f"\nFinal Status: {result['status']}")
    if result['errors']:
        print(f"Errors: {result['errors']}")
