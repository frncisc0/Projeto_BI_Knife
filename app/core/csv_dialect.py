"""CSV delimiter detection shared by upload validation and the CSV reader."""
import csv
import re

DELIMITERS = (",", ";", "\t", "|")
_SAMPLE_CHARS = 65536
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")


def sniff_delimiter(text: str) -> tuple[str, bool]:
    """Return ``(delimiter, ambiguous)`` for a decoded CSV text.

    ``ambiguous`` is True when the delimiter was only guessed from character counts.
    """
    sample = text[:_SAMPLE_CHARS]
    try:
        return csv.Sniffer().sniff(sample, delimiters="".join(DELIMITERS)).delimiter, False
    except csv.Error:
        pass
    if _is_single_column_with_decimal_comma(sample):
        # No delimiter character appears in the file: read each line as one field.
        return ";", False
    counts = {candidate: sample.count(candidate) for candidate in DELIMITERS}
    delimiter = max(counts, key=counts.get)
    return (delimiter if counts[delimiter] else ","), True


def _is_single_column_with_decimal_comma(sample: str) -> bool:
    """Excel BR saves a one-column sheet with no delimiter, so its only commas are
    decimal commas ("10,5"). Such a file must not be split on the comma."""
    if any(candidate in sample for candidate in DELIMITERS[1:]):
        return False
    lines = [line for line in sample.splitlines() if line.strip()]
    if not lines or any(line.count(",") > 1 for line in lines):
        return False
    commas = sample.count(",")
    return commas > 0 and commas == len(_DECIMAL_COMMA.findall(sample))
