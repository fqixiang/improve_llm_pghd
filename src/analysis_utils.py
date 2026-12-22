"""Analysis utilities for rule-based PGHD extraction results."""

from pathlib import Path
import pandas as pd


def _load_results(results_file: Path) -> pd.DataFrame:
    """Read extraction results from a parquet or csv file."""
    if results_file.suffix == '.parquet':
        return pd.read_parquet(results_file)
    return pd.read_csv(results_file)


def _explode_terms(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row per (matched row, term), dropping rows with no matches."""
    df_matched = df[df['matched_terms'].notna()]
    exploded = df_matched.assign(term=df_matched['matched_terms'].str.split(',')).explode('term')
    exploded['term'] = exploded['term'].str.strip()
    return exploded


def _term_frequencies(
    df: pd.DataFrame,
    keywords: list[str] | None = None
) -> pd.DataFrame:
    """Count term frequencies in an already loaded results DataFrame."""
    term_df = _explode_terms(df)

    # Group by term and calculate counts
    term_counts = term_df.groupby('term').agg(
        unique_papers=('paper_pdf_id', 'nunique'),
        paragraph_count=('paper_pdf_id', 'count')
    ).reset_index()

    # Sort by unique_papers descending
    term_counts = term_counts.sort_values('unique_papers', ascending=False)

    # Filter to specific keywords if provided
    if keywords:
        # Convert keywords to lowercase for case-insensitive matching
        keywords_lower = [k.lower() for k in keywords]
        term_counts = term_counts[term_counts['term'].str.lower().isin(keywords_lower)]

    return term_counts


def count_term_frequencies(
    results_file: Path,
    keywords: list[str] | None = None
) -> pd.DataFrame:
    """
    Count the frequency of each matched term in the extraction results.

    Args:
        results_file: Path to the extraction results (parquet or csv)
        keywords: Optional list of specific keywords to count. If None, counts all terms.

    Returns:
        DataFrame with columns: term, unique_papers, paragraph_count, sorted by unique_papers descending
    """
    return _term_frequencies(_load_results(results_file), keywords)


def filter_by_keywords(
    results_file: Path,
    keywords: list[str],
    output_file: Path | None = None
) -> pd.DataFrame:
    """
    Filter extraction results to rows containing any of the specified keywords.

    Args:
        results_file: Path to the extraction results (parquet or csv)
        keywords: List of keywords to filter by
        output_file: Optional path to save filtered results (parquet or csv)

    Returns:
        Filtered DataFrame containing only rows with matching keywords
    """
    df = _load_results(results_file)

    # Filter out rows with no matches
    df_matched = df[df['matched_terms'].notna()]

    # Keep rows where any matched term is one of the keywords (case-insensitive)
    keywords_lower = {k.lower() for k in keywords}
    exploded = _explode_terms(df_matched)
    has_keyword = exploded['term'].str.lower().isin(keywords_lower).groupby(level=0).any()
    filtered_df = df_matched[has_keyword]

    # Save to file if output path provided
    if output_file:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        if output_file.suffix == '.parquet':
            filtered_df.to_parquet(output_file, index=False)
        else:
            filtered_df.to_csv(output_file, index=False)
        print(f"✓ Saved filtered results to {output_file}")

    return filtered_df


def get_term_statistics(
    results_file: Path,
    keywords: list[str] | None = None
) -> dict:
    """
    Get comprehensive statistics about matched terms.

    Args:
        results_file: Path to the extraction results (parquet or csv)
        keywords: Optional list of specific keywords to analyze

    Returns:
        Dictionary with statistics including:
        - total_papers: total number of papers
        - papers_with_matches: papers with any matches
        - total_paragraphs: total matched paragraphs
        - unique_terms: number of unique terms matched
        - term_frequencies: DataFrame of term counts
    """
    df = _load_results(results_file)
    term_freq = _term_frequencies(df, keywords)

    # Calculate statistics
    stats = {
        'total_papers': df['paper_pdf_id'].nunique(),
        'papers_with_matches': df[df['matched_terms'].notna()]['paper_pdf_id'].nunique(),
        'total_paragraphs': df['matched_paragraph'].notna().sum(),
        'unique_terms': len(term_freq),
        'term_frequencies': term_freq
    }

    return stats
