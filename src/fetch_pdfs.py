"""Resolve and download source PDFs for the papers in data/sources.csv.

Three tiers, cheapest and most legal first:

1. Open access. OpenAlex + Unpaywall return a legal PDF URL for a large share of
   this field (RSC Chemical Science, Nature Communications, MDPI, ACS Omega and
   Frontiers are fully open; many RSC/ACS hybrids too). No credentials needed.

2. Institutional text-and-data-mining (TDM) APIs for paywalled content. These are
   the sanctioned programmatic route and use a token rather than browser SSO:
     - Elsevier  ELSEVIER_API_KEY (+ optional ELSEVIER_INSTTOKEN)   -> ScienceDirect
     - Wiley     WILEY_TDM_TOKEN                                    -> Wiley Online
     - Springer  SPRINGER_API_KEY                                   -> SpringerLink (OA)
   Imperial library issues these to institutional users on request.

3. Everything left is written to a manual-download worklist with the publisher and
   an EZproxy hint, so you grab those few in-browser while logged in via Imperial.

This tool never scrapes publisher HTML at scale. Reading via VPN/EZproxy is fine,
but bulk HTML scraping breaches publisher terms and gets you blocked; the TDM APIs
exist precisely so you do not have to.

Usage:
    python -m src.fetch_pdfs --sources data/sources.csv --out data/raw
    python -m src.fetch_pdfs --oa-only            # skip the credentialed tiers

Environment:
    CONTACT_EMAIL        polite-pool contact for OpenAlex/Unpaywall (recommended)
    ELSEVIER_API_KEY, ELSEVIER_INSTTOKEN, WILEY_TDM_TOKEN, SPRINGER_API_KEY
    EZPROXY_HOST         e.g. iclibezproxy.imperial.ac.uk (for the manual worklist hint)
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_EMAIL = os.environ.get("CONTACT_EMAIL", "qinglun.qin24@imperial.ac.uk")
USER_AGENT = f"hard-carbon-spp/0.1 (research; mailto:{DEFAULT_EMAIL})"
TIMEOUT = 30

# DOI registrant prefix -> publisher. Used to pick the right TDM route and to give
# a useful hint for the manual worklist.
PUBLISHER_BY_PREFIX = {
    "10.1039": "RSC",
    "10.1021": "ACS",
    "10.1016": "Elsevier",
    "10.1002": "Wiley",
    "10.1007": "Springer",
    "10.1038": "Springer Nature",
    "10.3390": "MDPI",
    "10.3389": "Frontiers",
    "10.1149": "IOP/ECS",
    "10.1088": "IOP",
    "10.1126": "AAAS",
    "10.1186": "Springer (BMC)",
    "10.1149": "ECS",
}


def _get(url: str, headers: dict | None = None, binary: bool = False, retries: int = 2):
    """GET with a couple of retries on transient errors (dropped connections,
    timeouts). Raises the last error if all attempts fail."""
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = r.read()
                return data if binary else json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError:
            raise                         # a real HTTP status; let the caller decide
        except Exception as e:            # dropped connection, timeout, JSON error
            last = e
            time.sleep(0.7 * (attempt + 1))
    raise last


def publisher_for(doi: str) -> str:
    prefix = doi.split("/")[0].strip().lower()
    return PUBLISHER_BY_PREFIX.get(prefix, "unknown")


# Hosts that serve OA PDFs to scripts (preferred) vs those that bot-block them.
FRIENDLY_HOST_HINTS = ("ncbi.nlm.nih.gov", "europepmc", "nature.com", "mdpi.com",
                       "rsc.org", "frontiersin", "oae", "ssrn", "arxiv", "repository",
                       "springeropen", "research-collection", "spiral.imperial")
BLOCKED_HOST_HINTS = ("onlinelibrary.wiley.com", "pubs.acs.org", "sciencedirect.com",
                      "link.springer.com/content")


def _host_score(url: str) -> int:
    u = (url or "").lower()
    if any(h in u for h in FRIENDLY_HOST_HINTS):
        return 2
    if any(h in u for h in BLOCKED_HOST_HINTS):
        return 0
    return 1


def resolve_oa(doi: str, email: str = DEFAULT_EMAIL) -> dict:
    """Return {pdf_url, landing, oa_status, title, year, publisher}.

    Considers every OA location OpenAlex knows about and prefers a host that
    actually serves PDFs to scripts (PubMed Central, repositories, Nature, RSC,
    MDPI) over one that bot-blocks them (Wiley, ACS, Elsevier). Falls back to
    Unpaywall. Missing fields come back as None."""
    out = {"pdf_url": None, "landing": None, "oa_status": None,
           "title": None, "year": None, "publisher": publisher_for(doi)}

    try:
        d = _get(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}"
                 f"?mailto={email}")
        out["title"] = d.get("title")
        out["year"] = d.get("publication_year")
        out["oa_status"] = (d.get("open_access") or {}).get("oa_status")
        best = d.get("best_oa_location") or d.get("primary_location") or {}
        out["landing"] = best.get("landing_page_url")
        src = (best.get("source") or {})
        if src.get("host_organization_name"):
            out["publisher"] = src["host_organization_name"]
        # Pick the friendliest-host pdf_url across all locations.
        candidates = [l.get("pdf_url") for l in d.get("locations", []) if l.get("pdf_url")]
        if best.get("pdf_url"):
            candidates.append(best["pdf_url"])
        if candidates:
            out["pdf_url"] = sorted(set(candidates), key=_host_score, reverse=True)[0]
    except Exception:
        pass

    # Unpaywall: independent OA index, often finds a PDF OpenAlex misses.
    if not out["pdf_url"]:
        try:
            d = _get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}?email={email}")
            loc = d.get("best_oa_location") or {}
            out["pdf_url"] = loc.get("url_for_pdf") or out["pdf_url"]
            out["landing"] = out["landing"] or loc.get("url_for_landing_page")
            if out["oa_status"] is None:
                out["oa_status"] = d.get("oa_status")
        except (urllib.error.URLError, json.JSONDecodeError, ValueError):
            pass

    return out


def fetch_elsevier(doi: str, dest: Path) -> bool:
    key = os.environ.get("ELSEVIER_API_KEY")
    if not key:
        return False
    headers = {"X-ELS-APIKey": key, "Accept": "application/pdf"}
    if os.environ.get("ELSEVIER_INSTTOKEN"):
        headers["X-ELS-Insttoken"] = os.environ["ELSEVIER_INSTTOKEN"]
    url = f"https://api.elsevier.com/content/article/doi/{doi}?httpAccept=application/pdf"
    try:
        data = _get(url, headers=headers, binary=True)
        if data[:4] == b"%PDF":
            dest.write_bytes(data)
            return True
    except urllib.error.URLError:
        pass
    return False


def fetch_wiley(doi: str, dest: Path) -> bool:
    token = os.environ.get("WILEY_TDM_TOKEN")
    if not token:
        return False
    url = f"https://api.wiley.com/onlinelibrary/tdm/v1/articles/{urllib.parse.quote(doi)}"
    # Wiley TDM rate-limits to ~3 req/s; back off and retry on transient failures.
    for attempt in range(4):
        try:
            data = _get(url, headers={"Wiley-TDM-Client-Token": token}, binary=True)
            if data[:4] == b"%PDF":
                dest.write_bytes(data)
                return True
            return False  # got a non-PDF (e.g. not entitled); no point retrying
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):       # throttled; wait and retry
                time.sleep(2 * (attempt + 1))
                continue
            return False
        except urllib.error.URLError:
            time.sleep(1.5)
    return False


def download(url: str, dest: Path) -> bool:
    try:
        data = _get(url, binary=True)
    except Exception:
        return False
    # Guard against landing-page HTML served instead of a PDF.
    if data[:4] != b"%PDF" and not url.lower().endswith(".pdf"):
        if b"<html" in data[:2000].lower():
            return False
    dest.write_bytes(data)
    return True


def slug(doi: str) -> str:
    return doi.replace("/", "_").replace(".", "_")


def fetch_all(sources_csv: Path, out_dir: Path, oa_only: bool = False) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ezproxy = os.environ.get("EZPROXY_HOST", "<set EZPROXY_HOST>")

    with open(sources_csv, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("doi", "").strip()]

    log = []
    for i, r in enumerate(rows, 1):
        doi = r["doi"].strip()
        dest = out_dir / f"{slug(doi)}.pdf"
        rec = {"doi": doi, "publisher": publisher_for(doi),
               "status": "", "path": "", "pdf_url": "", "note": ""}

        if dest.exists() and dest.stat().st_size > 1024:
            rec.update(status="already_have", path=str(dest))
            log.append(rec)
            continue

        # One bad response must not kill a run over hundreds of papers.
        try:
            info = resolve_oa(doi)
            rec["publisher"] = info["publisher"] or rec["publisher"]
            rec["pdf_url"] = info["pdf_url"] or ""

            if info["pdf_url"] and download(info["pdf_url"], dest):
                rec.update(status="oa_downloaded", path=str(dest))
            elif oa_only:
                rec.update(status="manual_needed",
                           note=f"no OA pdf; get via {rec['publisher']} on Imperial VPN/"
                                f"EZproxy ({ezproxy})")
            elif rec["publisher"] == "Elsevier" and fetch_elsevier(doi, dest):
                rec.update(status="elsevier_api", path=str(dest))
            elif rec["publisher"] == "Wiley" and fetch_wiley(doi, dest):
                rec.update(status="wiley_tdm", path=str(dest))
            else:
                hint = info["landing"] or f"https://doi.org/{doi}"
                rec.update(status="manual_needed",
                           note=f"{rec['publisher']}: open {hint} on Imperial VPN/EZproxy "
                                f"({ezproxy}) and save to {dest}")
        except Exception as e:
            rec.update(status="error", note=str(e)[:120])

        log.append(rec)
        if i % 25 == 0:
            got = sum(1 for x in log if x["path"])
            print(f"  [{i}/{len(rows)}] resolved, {got} downloaded so far", flush=True)
        time.sleep(0.25)  # be polite to the APIs

    log_path = sources_csv.parent / "pdf_fetch_log.csv"
    with open(log_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["doi", "publisher", "status", "path",
                                          "pdf_url", "note"])
        w.writeheader()
        w.writerows(log)

    got = sum(1 for r in log if r["path"])
    manual = sum(1 for r in log if r["status"] == "manual_needed")
    print(f"Resolved {len(log)} DOIs: {got} downloaded, {manual} need manual/credentialed access.")
    print(f"Log written to {log_path}")
    return log


def main():
    from .config import load_dotenv
    load_dotenv()  # pull ELSEVIER_API_KEY / WILEY_TDM_TOKEN etc. from a local .env
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sources", default="data/sources.csv", type=Path)
    ap.add_argument("--out", default="data/raw", type=Path)
    ap.add_argument("--oa-only", action="store_true",
                    help="only try open access; skip credentialed TDM tiers")
    args = ap.parse_args()
    fetch_all(args.sources, args.out, oa_only=args.oa_only)


if __name__ == "__main__":
    main()
