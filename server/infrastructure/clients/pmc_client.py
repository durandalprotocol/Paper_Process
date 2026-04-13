from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlencode, urljoin
import urllib.request
import xml.etree.ElementTree as ET


class PmcContentClient:
    def __init__(self, *, tool_name: str = "paper_process") -> None:
        self.tool_name = tool_name

    def resolve_record(
        self,
        *,
        pmid: str | None = None,
        pmcid: str | None = None,
        doi: str | None = None,
    ) -> dict[str, Any]:
        identifier = (pmcid or pmid or doi or "").strip()
        if not identifier:
            return {}
        url = "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/?" + urlencode(
            {
                "ids": identifier,
                "format": "json",
                "tool": self.tool_name,
            }
        )
        with urllib.request.urlopen(url, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
        records = payload.get("records")
        if not isinstance(records, list) or not records:
            return {}
        record = records[0]
        return dict(record) if isinstance(record, dict) else {}

    def fetch_pdf(self, pmcid: str) -> bytes:
        candidate_urls = [f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/pdf/"]
        article_pdf_url = self._discover_article_pdf_url(pmcid)
        if article_pdf_url:
            candidate_urls.append(article_pdf_url)
        candidate_urls.extend(self._discover_oa_pdf_urls(pmcid))
        last_error: Exception | None = None
        for url in dict.fromkeys(candidate_urls):
            try:
                request = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": f"{self.tool_name}/1.0",
                    },
                )
                with urllib.request.urlopen(request, timeout=60) as response:
                    payload = response.read()
                    content_type = str(
                        response.headers.get("content-type") or ""
                    ).lower()
                if "pdf" in content_type or payload.startswith(b"%PDF"):
                    return payload
                last_error = ValueError(
                    "PMC PDF response was not a PDF "
                    f"(content-type={content_type or 'unknown'}, url={url})"
                )
            except Exception as exc:  # noqa: BLE001
                last_error = exc
        if last_error is not None:
            raise last_error
        raise ValueError(f"PMC PDF could not be resolved for {pmcid}")

    def _discover_article_pdf_url(self, pmcid: str) -> str | None:
        article_url = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
        request = urllib.request.Request(
            article_url,
            headers={
                "User-Agent": f"{self.tool_name}/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            html_text = response.read().decode("utf-8", errors="ignore")
        meta_match = re.search(
            r'citation_pdf_url"\s+content="([^"]+)"',
            html_text,
            flags=re.I,
        )
        if meta_match:
            return meta_match.group(1)
        href_match = re.search(r'href="([^"]+\.pdf[^"]*)"', html_text, flags=re.I)
        if href_match:
            return urljoin(article_url, href_match.group(1))
        return None

    def _discover_oa_pdf_urls(self, pmcid: str) -> list[str]:
        url = f"https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi?id={pmcid}"
        with urllib.request.urlopen(url, timeout=30) as response:
            xml_text = response.read().decode("utf-8", errors="ignore")
        root = ET.fromstring(xml_text)
        urls: list[str] = []
        for element in root.iter():
            href = element.attrib.get("href")
            if not href:
                continue
            format_value = str(element.attrib.get("format") or "").lower()
            if format_value == "pdf" or href.lower().endswith(".pdf"):
                urls.append(self._normalize_oa_href(href))
        return urls

    @staticmethod
    def _normalize_oa_href(href: str) -> str:
        if href.startswith("ftp://ftp.ncbi.nlm.nih.gov/"):
            return href.replace(
                "ftp://ftp.ncbi.nlm.nih.gov/", "https://ftp.ncbi.nlm.nih.gov/", 1
            )
        if href.startswith("/pub/pmc/"):
            return urljoin("https://ftp.ncbi.nlm.nih.gov", href)
        return href
