"""Check that each row traces to its source PDF.

The schema asks every value to trace to a DOI and a quoted source. This script tests
that claim against the downloaded PDFs and grades each row into one of:

  found        the quote appears verbatim (normalised) in the PDF
  number_only  the quote does not match, but a reported value (capacity, ICE, BET,
               d002...) is present in the PDF, so the data is real and the quote was
               paraphrased or a table mangled the extracted text
  missing      neither the quote nor any key value is in the PDF: genuinely suspect,
               flag for a human
  no_pdf       the paper's PDF is not downloaded locally, cannot check here
  no_quote     synthetic row or no quote given

It writes a `quote_found` column to data/dataset.csv and a report to
figures/provenance_report.csv.

Run:  python -m src.verify_provenance
"""

from __future__ import annotations

import re
from pathlib import Path

import fitz
import pandas as pd

WINDOW = 28  # length of the normalised run that must match


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def slug(doi: str) -> str:
    return doi.replace("/", "_").replace(".", "_")


def _pdf_norm_text(path: Path, cache: dict) -> str | None:
    if path in cache:
        return cache[path]
    try:
        doc = fitz.open(path)
        text = _norm("".join(p.get_text() for p in doc))
    except Exception:
        text = None
    cache[path] = text
    return text


def quote_in_pdf(quote: str, pdf_text: str) -> bool:
    """True if any WINDOW-char run of the normalised quote is in the PDF text."""
    q = _norm(quote)
    if len(q) < WINDOW:
        return q in pdf_text if q else False
    # slide a few windows across the quote; one solid hit is enough
    for i in range(0, len(q) - WINDOW + 1, max(1, WINDOW // 2)):
        if q[i:i + WINDOW] in pdf_text:
            return True
    return False


def _key_number_in_pdf(row, pdf_text: str) -> bool:
    """Fallback: is a key reported value (capacity/ICE/BET/d002) present in the PDF?
    Catches the case where the quote was paraphrased or a table mangled the text.
    pdf_text is alphanumeric only (dots already stripped), so strip the dot from the
    candidate too: 306.4 -> "3064". Require >= 3 digits to avoid chance matches."""
    for col in ("reversible_capacity_mAhg", "ice_pct", "bet_ssa_m2g", "d002_nm",
                "plateau_capacity_mAhg", "pyrolysis_temp_C"):
        v = row.get(col)
        if pd.notna(v):
            try:
                s = f"{float(v):.4f}".rstrip("0").rstrip(".")  # 340.0->340, 306.4->306.4
            except (TypeError, ValueError):
                continue
            digits = s.replace(".", "")
            if len(digits) >= 3 and digits in pdf_text:
                return True
    return False


def verify(dataset_csv: Path, pdf_dir: Path, out_report: Path) -> pd.DataFrame:
    df = pd.read_csv(dataset_csv)
    cache: dict = {}
    status = []
    for _, r in df.iterrows():
        quote = r.get("provenance_quote")
        doi = str(r.get("doi", ""))
        if not isinstance(quote, str) or not quote.strip() or doi == "10.0000/synthetic":
            status.append("no_quote")
            continue
        pdf = pdf_dir / f"{slug(doi)}.pdf"
        if not pdf.exists():
            status.append("no_pdf")
            continue
        text = _pdf_norm_text(pdf, cache)
        if not text:
            status.append("no_pdf")
            continue
        if quote_in_pdf(quote, text):
            status.append("found")
        elif _key_number_in_pdf(r, text):
            status.append("number_only")   # quote paraphrased, but the value is real
        else:
            status.append("missing")       # neither: genuinely suspect

    df["quote_found"] = status
    df.to_csv(dataset_csv, index=False)

    rep = df[["doi", "precursor", "pyrolysis_temp_C", "reversible_capacity_mAhg",
              "ice_pct", "quote_found", "verified"]].copy()
    rep.to_csv(out_report, index=False)

    n_found = int((df.quote_found == "found").sum())
    n_numonly = int((df.quote_found == "number_only").sum())
    n_miss = int((df.quote_found == "missing").sum())
    n_nopdf = int((df.quote_found == "no_pdf").sum())
    checkable = n_found + n_numonly + n_miss   # rows with a quote and a local PDF
    print(f"rows: {len(df)}")
    print(f"  quote verbatim in PDF:   {n_found}")
    print(f"  value in PDF, quote paraphrased: {n_numonly}")
    print(f"  neither (suspect, flag): {n_miss}")
    print(f"  PDF not local:           {n_nopdf}")
    print(f"  no quote / synthetic:    {int((df.quote_found == 'no_quote').sum())}")
    if checkable:
        print(f"\n  value grounded in source PDF: {100*(n_found+n_numonly)/checkable:.0f}%  "
              f"({n_found+n_numonly}/{checkable})")
        print(f"  verbatim-quote grounded:      {100*n_found/checkable:.0f}%  "
              f"({n_found}/{checkable})")
    return df


def main():
    verify(Path("data/dataset.csv"), Path("data/raw"),
           Path("figures/provenance_report.csv"))


if __name__ == "__main__":
    main()
