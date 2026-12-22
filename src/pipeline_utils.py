"""Functions for extracting PGHD-related content from medical literature."""

import re
from pathlib import Path
import pandas as pd
from tqdm import tqdm

# (pdf_id, disease_main_topic, disease_sub_topic, matched_paragraph, matched_terms)
ExtractionResult = tuple[str, str, str | None, str | None, list[str] | None]

# Metadata comments written by convert_pdfs_to_markdown
PDF_ID_RE = re.compile(r'<!-- PDF_ID: (.+?) -->')
MAIN_TOPIC_RE = re.compile(r'<!-- DISEASE_MAIN_TOPIC: (.+?) -->')
SUB_TOPIC_RE = re.compile(r'<!-- DISEASE_SUB_TOPIC: (.+?) -->')
COMMENT_RE = re.compile(r'<!-- .+? -->\n*')
PARAGRAPH_SPLIT_RE = re.compile(r'\n\s*\n')

REFERENCE_SECTION_MARKERS = [
    'references',
    'bibliography',
    'works cited',
    '## references',
    '# references',
]

# Bibliography entry patterns (see _is_excluded_paragraph)
NUMBERED_REF_RE = re.compile(r'^\s*[-•]\s*(\[\d+\]|\d+\.)\s+')
YEAR_PUNCT_RE = re.compile(r'\d{4}[;,\.]')
BULLET_REF_RE = re.compile(r'^\s*[-•]\s+\[?\w+')
YEAR_PAREN_RE = re.compile(r'\d{4}\)')
URL_DOI_RE = re.compile(r'(http://|https://|doi:|DOI:)')
AUTHOR_YEAR_RE = re.compile(r'^\s*\w+,\s+\w+\..*\(\d{4}\)')
PAGE_RANGE_RE = re.compile(r'(\d+:\d+[-–]\d+|pp?\.\s*\d+[-–]\d+)')
NUMBERED_ITEM_RE = re.compile(r'[-•]\s*\d+\.')


def convert_pdfs_to_markdown(
    raw_pdf_base_path: Path,
    output_markdown_path: Path
) -> None:
    """
    Convert all PDFs in the disease folders to markdown files.
    
    Args:
        raw_pdf_base_path: Base path containing disease folders
        output_markdown_path: Path to save converted markdown files
    """
    # Imported here so extraction/analysis don't pay for loading marker and torch
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered

    # Create output directory
    output_markdown_path.mkdir(parents=True, exist_ok=True)

    # Initialize marker model
    model_dict = create_model_dict()
    converter = PdfConverter(artifact_dict=model_dict)
    
    # Find all PDF files recursively in any subfolder
    pdf_files = list(raw_pdf_base_path.rglob('*.pdf'))
    
    print(f"Found {len(pdf_files)} PDF files to convert")
    
    # Convert each PDF to markdown
    for pdf_path in tqdm(pdf_files, desc="Converting PDFs", unit="file"):
        try:
            # Disease folders are relative to the selected input root.
            path_parts = pdf_path.relative_to(raw_pdf_base_path).parts
            disease_main_topic = path_parts[0] if len(path_parts) > 1 else "Unknown"
            
            # Determine if there's a sub-topic (excluding FT-related folders)
            disease_sub_topic = None
            if len(path_parts) > 2:
                potential_sub = path_parts[1]
                # Exclude FT-related folders and the PDF filename itself
                if (potential_sub != pdf_path.name and 
                    'FT' not in potential_sub.upper()):
                    disease_sub_topic = potential_sub
            
            # Create output filename
            pdf_id = pdf_path.stem
            output_file = output_markdown_path / f"{pdf_id}.md"
            
            # Skip if already converted
            if output_file.exists():
                tqdm.write(f"Skipping {pdf_id} (already converted)")
                continue
            
            tqdm.write(f"Converting {pdf_id}...")
            
            # Convert PDF to markdown
            rendered = converter(str(pdf_path))
            markdown_text, _, _ = text_from_rendered(rendered)
            
            # Save markdown file with metadata header
            with open(output_file, 'x', encoding='utf-8') as f:
                f.write(f"<!-- PDF_ID: {pdf_id} -->\n")
                f.write(f"<!-- DISEASE_MAIN_TOPIC: {disease_main_topic} -->\n")
                f.write(f"<!-- DISEASE_SUB_TOPIC: {disease_sub_topic if disease_sub_topic else 'NA'} -->\n\n")
                f.write(markdown_text)
            
            tqdm.write(f"✓ Converted {pdf_id}")
            
        except Exception as e:
            tqdm.write(f"✗ Error converting {pdf_path.name}: {e}")
            continue


def define_pghd_terms() -> list[str]:
    """
    Define a comprehensive list of terms associated with PGHD 
    (patient-generated health data).
    
    Returns:
        List of search terms (lowercase for case-insensitive matching)
    """
    return [
        "patient-generated health data",
        "patient generated health data",
        "pghd",
        "patient-reported outcome",
        "patient reported outcome",
        "patient-reported outcome measure",
        "patient reported outcome measure",
        "pro",
        "proms",
        "prom",
        "patient-reported data",
        "patient reported data",
        "patient preference information",
        "ppi",
        "patient-reported experience measure",
        "patient reported experience measure",
        "prems",
        "prem",
        "self-reported data",
        "self reported data",
        "patient-collected data",
        "patient collected data",
        "wearable data",
        "wearable device",
        "fitness tracker",
        "activity tracker",
        "smartwatch",
        "patient diary",
        "health diary",
        "symptom diary",
        "mobile health",
        "mhealth",
        "m-health",
        "digital health",
        "remote monitoring",
        "remote patient monitoring",
        "rpm",
        "patient portal",
        "health app",
        "patient app",
        "self-monitoring",
        "self monitoring",
        "home monitoring",
    ]


def _is_excluded_paragraph(paragraph: str) -> bool:
    """Return True if a paragraph is a table, reference heading or bibliography entry."""
    # Skip tables (markdown tables contain pipes |)
    if '|' in paragraph and paragraph.count('|') > 2:
        return True
    
    # Skip reference sections (common patterns)
    lower_para = paragraph.lower()
    if any(ref_marker in lower_para[:50] for ref_marker in REFERENCE_SECTION_MARKERS):
        return True
    
    # Skip individual bibliography entries (NOT in-text citations)
    # These are full reference entries that appear in reference lists
    
    # Pattern 1: Numbered references with "- 1." or "- [1]" format (common in markdown)
    if NUMBERED_REF_RE.match(paragraph):
        return True
    
    # Pattern 2: References with HTML span tags (from PDF conversion)
    if '<span id=' in paragraph and YEAR_PUNCT_RE.search(paragraph):
        return True
    
    # Pattern 3: Bullet point references starting with "- [Author" or "- Author"
    if BULLET_REF_RE.match(paragraph) and YEAR_PAREN_RE.search(paragraph):
        return True
    
    # Pattern 4: References with URLs/DOIs and multiple commas (typical of full citations)
    if URL_DOI_RE.search(paragraph) and paragraph.count(',') > 3:
        return True
    
    # Pattern 5: Author-year with journal info (volume:page or pp.)
    # e.g., "Smith, J. (2020). Title. Journal 26:593-607"
    if AUTHOR_YEAR_RE.match(paragraph) and PAGE_RANGE_RE.search(paragraph):
        return True
    
    # Pattern 6: Multiple consecutive numbered references (reference lists have multiple)
    # If 3 or more numbered items, likely a reference list
    if len(NUMBERED_ITEM_RE.findall(paragraph)) >= 3:
        return True
    
    return False


def extract_paragraphs_with_terms(
    markdown_path: Path,
    pghd_terms: list[str]
) -> list[ExtractionResult]:
    """
    Extract paragraphs containing PGHD terms from markdown files.
    
    Args:
        markdown_path: Path to markdown files
        pghd_terms: List of search terms
    
    Returns:
        List of tuples: (pdf_id, disease_main_topic, disease_sub_topic, 
                        matched_paragraph, matched_terms)
    """
    results = []
    
    # Compile term patterns once (word boundaries for better matching)
    term_patterns = [
        (term, re.compile(r'\b' + re.escape(term.lower()) + r'\b'))
        for term in pghd_terms
    ]
    
    # Get all markdown files
    markdown_files = list(markdown_path.glob("*.md"))
    print(f"\nProcessing {len(markdown_files)} markdown files...")
    
    for md_file in tqdm(markdown_files, desc="Processing markdown files", unit="file"):
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract metadata from comments
            pdf_id_match = PDF_ID_RE.search(content)
            main_topic_match = MAIN_TOPIC_RE.search(content)
            sub_topic_match = SUB_TOPIC_RE.search(content)
            
            pdf_id = pdf_id_match.group(1) if pdf_id_match else md_file.stem
            disease_main_topic = main_topic_match.group(1) if main_topic_match else "Unknown"
            disease_sub_topic = sub_topic_match.group(1) if sub_topic_match else None
            if disease_sub_topic == "NA":
                disease_sub_topic = None
            
            # Remove metadata comments
            content = COMMENT_RE.sub('', content)
            
            # Split into paragraphs (split by double newlines or more)
            paragraphs = [p.strip() for p in PARAGRAPH_SPLIT_RE.split(content) if p.strip()]
            
            # Filter out tables and references
            filtered_paragraphs = [p for p in paragraphs if not _is_excluded_paragraph(p)]
            
            # Check each paragraph for PGHD terms
            found_matches = False
            for paragraph in filtered_paragraphs:
                paragraph_lower = paragraph.lower()
                matched_terms = [
                    term for term, pattern in term_patterns
                    if pattern.search(paragraph_lower)
                ]
                
                if matched_terms:
                    # Remove duplicates and sort
                    matched_terms = sorted(set(matched_terms))
                    results.append((
                        pdf_id,
                        disease_main_topic,
                        disease_sub_topic,
                        paragraph,
                        matched_terms
                    ))
                    found_matches = True
            
            # If no matches found, add one row with NAs
            if not found_matches:
                results.append((
                    pdf_id,
                    disease_main_topic,
                    disease_sub_topic,
                    None,
                    None
                ))
            
            tqdm.write(f"✓ Processed {pdf_id}")
            
        except Exception as e:
            tqdm.write(f"✗ Error processing {md_file.name}: {e}")
            continue
    
    return results


def create_and_save_dataframe(
    results: list[ExtractionResult],
    output_path: Path
) -> pd.DataFrame:
    """
    Create a dataframe from extraction results and save to files.
    
    Args:
        results: List of extraction results
        output_path: Path to save output files
    
    Returns:
        DataFrame with results
    """
    # Create output directory
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Create dataframe
    df = pd.DataFrame(results, columns=[
        'paper_pdf_id',
        'disease_main_topic',
        'disease_sub_topic',
        'matched_paragraph',
        'matched_terms'
    ])
    
    # Convert matched_terms list to string for easier reading
    df['matched_terms'] = df['matched_terms'].apply(
        lambda x: ', '.join(x) if x is not None else None
    )
    
    # Save to parquet
    parquet_file = output_path / 'pghd_extraction_results.parquet'
    df.to_parquet(parquet_file, index=False)
    print(f"\n✓ Saved results to {parquet_file}")
    
    # Save to CSV
    csv_file = output_path / 'pghd_extraction_results.csv'
    df.to_csv(csv_file, index=False)
    print(f"✓ Saved results to {csv_file}")
    
    # Print summary statistics
    print(f"\nSummary:")
    print(f"Total rows: {len(df)}")
    print(f"Unique papers: {df['paper_pdf_id'].nunique()}")
    print(f"Papers with matches: {df[df['matched_paragraph'].notna()]['paper_pdf_id'].nunique()}")
    print(f"Papers without matches: {df[df['matched_paragraph'].isna()]['paper_pdf_id'].nunique()}")
    print(f"Total matched paragraphs: {df['matched_paragraph'].notna().sum()}")
    
    return df
