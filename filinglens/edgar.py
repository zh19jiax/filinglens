"""SEC EDGAR client.

Three endpoints we touch:

1. Ticker -> CIK map:  https://www.sec.gov/files/company_tickers.json
2. CIK -> filings:     https://data.sec.gov/submissions/CIK{cik:010d}.json
3. Filing HTML:        https://www.sec.gov/Archives/edgar/data/{cik}/{acc-no-dashes}/{primary}

SEC requires a User-Agent header identifying you (anonymous traffic is 403'd)
and limits to roughly 10 requests/second. We throttle conservatively.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import requests

log = logging.getLogger(__name__)

_TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"
_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
_ARCHIVES_URL = (
    "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_clean}/{primary}"
)


@dataclass(frozen=True)
class Filing:
    ticker: str
    cik: int
    fiscal_year: int
    accession_number: str
    primary_document: str
    filing_date: str
    report_date: str
    url: str


class EdgarClient:
    def __init__(self, user_agent: str, min_interval_sec: float = 0.15):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent,
                "Accept-Encoding": "gzip, deflate",
            }
        )
        self._min_interval = min_interval_sec
        self._last_request = 0.0

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_request
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request = time.time()

    def _get(self, url: str) -> requests.Response:
        self._throttle()
        r = self.session.get(url, timeout=30)
        r.raise_for_status()
        return r

    def ticker_to_cik(self, ticker: str) -> int:
        r = self._get(_TICKER_MAP_URL)
        for entry in r.json().values():
            if entry["ticker"].upper() == ticker.upper():
                return int(entry["cik_str"])
        raise ValueError(f"Ticker {ticker!r} not found in EDGAR ticker map.")

    def find_10k(self, ticker: str, fiscal_year: int) -> Filing:
        cik = self.ticker_to_cik(ticker)
        r = self._get(_SUBMISSIONS_URL.format(cik=cik))
        recent = r.json()["filings"]["recent"]
        for form, accession, primary, fdate, rdate in zip(
            recent["form"],
            recent["accessionNumber"],
            recent["primaryDocument"],
            recent["filingDate"],
            recent["reportDate"],
        ):
            if form != "10-K":
                continue
            if not rdate.startswith(str(fiscal_year)):
                continue
            acc_clean = accession.replace("-", "")
            url = _ARCHIVES_URL.format(cik=cik, acc_clean=acc_clean, primary=primary)
            return Filing(
                ticker=ticker.upper(),
                cik=cik,
                fiscal_year=fiscal_year,
                accession_number=accession,
                primary_document=primary,
                filing_date=fdate,
                report_date=rdate,
                url=url,
            )
        raise ValueError(
            f"No 10-K with report year {fiscal_year} found for {ticker!r} "
            f"in EDGAR's recent submissions."
        )

    def download_filing_html(self, filing: Filing) -> str:
        r = self._get(filing.url)
        return r.text
