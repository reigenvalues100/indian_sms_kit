"""
Main pipeline orchestration for BSNL DLT data processing.

Chains: download → parse → normalize → classify → validate → publish
"""

import logging
from pathlib import Path
from datetime import datetime
import pandas as pd

from .parse_pdf import parse_pdf, parse_multiple_pdfs
from .parse_csv import parse_csv
from .normalize import normalize
from .classify import classify
from .validate import validate

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_pipeline(
    input_path: str,
    output_dir: str = "datasets/processed",
    file_type: str = "pdf"
) -> dict:
    """
    Run complete data processing pipeline.

    Args:
        input_path: Path to input PDF, PDF directory, or CSV
        output_dir: Directory to save output
        file_type: "pdf", "pdf_dir", or "csv"

    Returns:
        Pipeline result dict with status and stats
    """

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("🚀 SMSKit Backend Pipeline Started")
    logger.info("=" * 60)

    result = {
        "status": "success",
        "steps": {},
        "errors": [],
        "stats": {},
    }

    try:
        # Step 1: Parse
        logger.info("\n📥 Step 1: Parsing data...")
        try:
            if file_type == "pdf":
                df = parse_pdf(input_path)
            elif file_type == "pdf_dir":
                df = parse_multiple_pdfs(input_path)
            elif file_type == "csv":
                df = parse_csv(input_path)
            else:
                raise ValueError(f"Unknown file type: {file_type}")

            result["steps"]["parse"] = "✅ PASS"
            result["stats"]["rows_parsed"] = len(df)
        except Exception as e:
            logger.error(f"Parse failed: {e}")
            result["status"] = "failed"
            result["errors"].append(str(e))
            return result

        # Step 2: Normalize
        logger.info("\n🧹 Step 2: Normalizing data...")
        try:
            df = normalize(df)
            result["steps"]["normalize"] = "✅ PASS"
            result["stats"]["rows_normalized"] = len(df)
        except Exception as e:
            logger.error(f"Normalize failed: {e}")
            result["status"] = "failed"
            result["errors"].append(str(e))
            return result

        # Step 3: Classify
        logger.info("\n🏷️  Step 3: Classifying entities...")
        try:
            df = classify(df)
            result["steps"]["classify"] = "✅ PASS"
            result["stats"]["categories"] = df["category"].nunique()
        except Exception as e:
            logger.error(f"Classify failed: {e}")
            result["status"] = "failed"
            result["errors"].append(str(e))
            return result

        # Step 4: Validate
        logger.info("\n✅ Step 4: Validating data...")
        try:
            is_valid, validation_report = validate(df)
            result["steps"]["validate"] = "✅ PASS" if is_valid else "❌ FAIL"
            result["stats"]["hash"] = validation_report["stats"]["hash"]
            result["validation_report"] = validation_report

            if not is_valid:
                result["status"] = "failed"
                result["errors"].extend(validation_report["errors"])
                logger.error("Validation failed, aborting pipeline")
                return result

        except Exception as e:
            logger.error(f"Validation failed: {e}")
            result["status"] = "failed"
            result["errors"].append(str(e))
            return result

        # Step 5: Save output
        logger.info("\n💾 Step 5: Saving output...")
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d")
            parquet_path = output_dir / f"headers_{timestamp}.parquet"
            metadata_path = output_dir / f"metadata_{timestamp}.json"

            # Save parquet
            df.to_parquet(parquet_path, index=False)
            logger.info(f"✅ Saved parquet: {parquet_path}")

            # Save metadata
            import json
            metadata = {
                "version": timestamp,
                "rows": len(df),
                "hash": result["stats"]["hash"],
                "categories": int(result["stats"]["categories"]),
                "timestamp": datetime.now().isoformat(),
            }
            with open(metadata_path, "w") as f:
                json.dump(metadata, f, indent=2)
            logger.info(f"✅ Saved metadata: {metadata_path}")

            result["steps"]["save"] = "✅ PASS"
            result["output"] = {
                "parquet": str(parquet_path),
                "metadata": str(metadata_path),
            }

        except Exception as e:
            logger.error(f"Save failed: {e}")
            result["status"] = "failed"
            result["errors"].append(str(e))
            return result

        # Success
        logger.info("\n" + "=" * 60)
        logger.info("✅ Pipeline Complete - All Steps Successful")
        logger.info("=" * 60)
        logger.info(f"📊 Statistics:")
        logger.info(f"   Rows processed: {len(df):,}")
        logger.info(f"   Categories: {result['stats']['categories']}")
        logger.info(f"   Output: {result['output']}")

        return result

    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        result["status"] = "failed"
        result["errors"].append(str(e))
        return result


if __name__ == "__main__":
    # Test with reference files
    result = run_pipeline(
        "reference_files/excels/header_10.xlsx",
        file_type="csv"
    )
    print(f"\nPipeline Result: {result}")
