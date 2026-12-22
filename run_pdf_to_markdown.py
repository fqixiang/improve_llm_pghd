"""
Convert scientific paper PDFs to markdown files.

This script converts all PDFs in the disease folders to markdown format
using the marker package, preserving metadata about disease categories.
"""

import argparse
import sys
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from pipeline_utils import convert_pdfs_to_markdown


def main():
    """Convert PDFs to markdown."""
    project_root = Path(__file__).parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir", type=Path,
        default=project_root / "data" / "raw" / "PDFs_update",
        help="PDF folder to scan recursively (default: data/raw/PDFs_update).",
    )
    parser.add_argument(
        "--output-dir", type=Path,
        default=project_root / "data" / "processed" / "markdown",
        help="Destination for Markdown; existing files are skipped.",
    )
    args = parser.parse_args()
    raw_pdf_path = args.input_dir.resolve()
    markdown_path = args.output_dir.resolve()
    if not raw_pdf_path.is_dir():
        parser.error(f"Input directory does not exist: {raw_pdf_path}")
    
    print("=" * 60)
    print("PDF to Markdown Conversion")
    print("=" * 60)
    print(f"Input: {raw_pdf_path}")
    print(f"Output: {markdown_path} (existing files are skipped)")
    
    # Convert PDFs to markdown
    print("\nConverting PDFs to markdown...")
    convert_pdfs_to_markdown(raw_pdf_path, markdown_path)
    
    print("\n" + "=" * 60)
    print("Conversion completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
