from __future__ import annotations

import re
from typing import Any
from urllib.parse import urljoin
import urllib.request


class OpenAccessPdfClient:
    def __init__(self, *, tool_name: str = "paper_process") -> None:
        self.tool_name = tool_name

    def fetch_pdf(
        self,
        *,
        doi: str | None = None,
        oa_url: str | None = None,
    ) -> tuple[bytes, dict[str, Any]]:
        attempts: list[dict[str, str]] = []
        for landing_url, source in self._candidate_landing_urls(doi=doi, oa_url=oa_url):
            try:
                html_text, resolved_url = self._fetch_html(landing_url)
            except Exception as exc:  # noqa: BLE001
                attempts.append(
                    {
                        "stage": "landing_page",
                        "source": source,
                        "url": landing_url,
                        "error": f"{type(exc).__name__}:{exc}",
                    }
                )
                continue
            pdf_urls = self._extract_pdf_urls(html_text, resolved_url)
            if not pdf_urls and resolved_url.lower().endswith(".pdf"):
                pdf_urls = [resolved_url]
            for pdf_url in pdf_urls:
                try:
                    pdf_bytes = self._fetch_binary(pdf_url)
                    return (
                        pdf_bytes,
                        {
                            "mode": "landing_page_pdf_scrape",
                            "landing_url": resolved_url,
                            "pdf_url": pdf_url,
                            "discovery_source": source,
                            "attempts": attempts,
                        },
                    )
                except Exception as exc:  # noqa: BLE001
                    attempts.append(
                        {
                            "stage": "pdf_fetch",
                            "source": source,
                            "landing_url": resolved_url,
                            "pdf_url": pdf_url,
                            "error": f"{type(exc).__name__}:{exc}",
                        }
                    )
        raise ValueError("open_access_pdf_unavailable")

    def _candidate_landing_urls(
        self, *, doi: str | None, oa_url: str | None
    ) -> list[tuple[str, str]]:
        candidates: list[tuple[str, str]] = []
        if oa_url:
            candidates.append((oa_url, "oa_url"))
        if doi:
            candidates.append((f"https://doi.org/{doi}", "doi_landing"))
        deduped: list[tuple[str, str]] = []
        seen: set[str] = set()
        for url, source in candidates:
            normalized = url.strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            deduped.append((normalized, source))
        return deduped

    def _request(self, url: str) -> urllib.request.Request:
        return urllib.request.Request(
            url,
            headers={
                "User-Agent": f"{self.tool_name}/1.0",
                "Accept": "text/html,application/pdf,application/xhtml+xml",
            },
        )

    def _fetch_html(self, url: str) -> tuple[str, str]:
        with urllib.request.urlopen(self._request(url), timeout=60) as response:
            payload = response.read()
            content_type = str(response.headers.get("content-type") or "").lower()
            if "pdf" in content_type or payload.startswith(b"%PDF"):
                raise ValueError("landing_url_resolved_to_pdf_without_html")
            return payload.decode("utf-8", errors="ignore"), response.geturl()

    def _fetch_binary(self, url: str) -> bytes:
        with urllib.request.urlopen(self._request(url), timeout=120) as response:
            payload = response.read()
            content_type = str(response.headers.get("content-type") or "").lower()
        if "pdf" in content_type or payload.startswith(b"%PDF"):
            return payload
        raise ValueError(
            f"resolved_pdf_url_not_pdf:content-type={content_type or 'unknown'}"
        )

    @staticmethod
    def _extract_pdf_urls(html_text: str, base_url: str) -> list[str]:
        patterns = [
            r'citation_pdf_url"\s+content="([^"]+)"',
            r'pdf_url"\s+content="([^"]+)"',
            r'href="([^"]+\.pdf[^"]*)"',
            r"href='([^']+\.pdf[^']*)'",
            r'href="([^"]*download[^"<>]*)"',
            r"href='([^']*download[^'<>]*)'",
        ]
        urls: list[str] = []
        seen: set[str] = set()
        for pattern in patterns:
            for match in re.findall(pattern, html_text, flags=re.I):
                candidate = urljoin(base_url, str(match).strip())
                if not candidate or candidate in seen:
                    continue
                seen.add(candidate)
                urls.append(candidate)
        return urls
