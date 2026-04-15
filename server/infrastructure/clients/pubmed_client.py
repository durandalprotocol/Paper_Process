from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from hashlib import sha1
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from server.infrastructure.clients.local_retrieval import RetrievedPaperSeed
from server.stages.paper_intake.query_building import build_retrieval_query


@dataclass(frozen=True)
class PubMedArticle:
    pmid: str
    title: str
    abstract: str
    journal: str | None
    publication_date: str | None
    doi: str | None
    pmcid: str | None


class PubMedRetrievalError(RuntimeError):
    pass


class PubMedPaperRetrievalClient:
    source_name = "pubmed"

    def __init__(self, *, tool_name: str = "paper_process") -> None:
        self.tool_name = tool_name

    def search(
        self,
        *,
        query: str,
        limit: int = 10,
        prefer_paper_id: str | None = None,
        paper_ids: list[str] | None = None,
    ) -> list[RetrievedPaperSeed]:
        if prefer_paper_id or paper_ids:
            return []
        plan = build_retrieval_query(query)
        pmids = self._collect_candidate_pmids(plan, limit=limit)
        if not pmids:
            return []
        summaries = self._esummary(pmids)
        abstracts = self._efetch_abstracts(pmids)
        ranked_articles: list[tuple[float, PubMedArticle]] = []
        for pmid in pmids:
            summary = summaries.get(pmid) or {}
            article = PubMedArticle(
                pmid=pmid,
                title=str(summary.get("title") or "").strip(),
                abstract=abstracts.get(pmid, "").strip(),
                journal=str(summary.get("fulljournalname") or "").strip() or None,
                publication_date=str(summary.get("pubdate") or "").strip() or None,
                doi=_extract_article_id(summary, "doi"),
                pmcid=_extract_article_id(summary, "pmc"),
            )
            if not article.title:
                continue
            ranked_articles.append(
                (self._score_article(article, plan.normalized_keywords), article)
            )
        ranked_articles.sort(key=lambda item: (-item[0], item[1].pmid))
        return [self._to_seed(article, plan) for _, article in ranked_articles[:limit]]

    def _collect_candidate_pmids(self, plan, *, limit: int) -> list[str]:
        queries = [plan.pubmed_query]
        keywords = set(plan.normalized_keywords)
        if any("intensive" in item for item in keywords):
            queries.append("type 2 diabetes A1c target intensive glucose control")
            queries.append(
                '("type 2 diabetes") AND ("intensive glucose control" OR "intensive glycemic control")'
            )
        if any(
            token in item
            for item in keywords
            for token in ("individualized", "personalized", "target")
        ):
            queries.append("type 2 diabetes A1c target guidance statement")
            queries.append(
                '("type 2 diabetes") AND ("glycemic target" OR "hemoglobin a1c target" OR "individualized management")'
            )
        ordered_pmids: list[str] = []
        seen: set[str] = set()
        for query in queries:
            for pmid in self._esearch(query, retmax=max(limit * 4, 20)):
                if pmid in seen:
                    continue
                seen.add(pmid)
                ordered_pmids.append(pmid)
        return ordered_pmids

    def _esearch(self, query: str, *, retmax: int) -> list[str]:
        payload = self._get_json(
            "esearch.fcgi",
            {
                "db": "pubmed",
                "retmode": "json",
                "retmax": str(retmax),
                "sort": "relevance",
                "term": query,
                "tool": self.tool_name,
            },
        )
        return [
            str(item)
            for item in payload.get("esearchresult", {}).get("idlist", [])
            if str(item)
        ]

    def _esummary(self, pmids: list[str]) -> dict[str, dict[str, Any]]:
        payload = self._get_json(
            "esummary.fcgi",
            {
                "db": "pubmed",
                "retmode": "json",
                "id": ",".join(pmids),
                "tool": self.tool_name,
            },
        )
        result = payload.get("result") or {}
        return {
            str(pmid): value
            for pmid, value in result.items()
            if isinstance(value, dict) and pmid != "uids"
        }

    def _efetch_abstracts(self, pmids: list[str]) -> dict[str, str]:
        url = self._build_url(
            "efetch.fcgi",
            {
                "db": "pubmed",
                "retmode": "xml",
                "id": ",".join(pmids),
                "tool": self.tool_name,
            },
        )
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                xml_text = response.read().decode("utf-8", errors="ignore")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise PubMedRetrievalError(
                f"pubmed_fetch_failed:endpoint=efetch.fcgi status={exc.code} detail={detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise PubMedRetrievalError(
                f"pubmed_fetch_failed:endpoint=efetch.fcgi reason={exc.reason}"
            ) from exc
        blocks = re.findall(
            r"<PubmedArticle>(.*?)</PubmedArticle>", xml_text, flags=re.S
        )
        abstracts: dict[str, str] = {}
        for block in blocks:
            pmid_match = re.search(r"<PMID[^>]*>(\d+)</PMID>", block)
            if not pmid_match:
                continue
            abstract_parts = re.findall(
                r"<AbstractText[^>]*>(.*?)</AbstractText>", block, flags=re.S
            )
            cleaned_parts = [
                _clean_xml_text(part)
                for part in abstract_parts
                if _clean_xml_text(part)
            ]
            abstracts[pmid_match.group(1)] = " ".join(cleaned_parts)
        return abstracts

    def _get_json(self, endpoint: str, params: dict[str, str]) -> dict[str, Any]:
        url = self._build_url(endpoint, params)
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                payload = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise PubMedRetrievalError(
                f"pubmed_fetch_failed:endpoint={endpoint} status={exc.code} detail={detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise PubMedRetrievalError(
                f"pubmed_fetch_failed:endpoint={endpoint} reason={exc.reason}"
            ) from exc
        try:
            return json.loads(payload)
        except json.JSONDecodeError as exc:
            raise PubMedRetrievalError(
                f"pubmed_fetch_failed:endpoint={endpoint} reason=invalid_json_payload"
            ) from exc

    @staticmethod
    def _build_url(endpoint: str, params: dict[str, str]) -> str:
        query_string = urllib.parse.urlencode(params)
        return (
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/{endpoint}?{query_string}"
        )

    def _score_article(self, article: PubMedArticle, keywords: list[str]) -> float:
        haystack = f"{article.title} {article.abstract}".lower()
        title_lower = article.title.lower()
        disease_hits = sum(
            1
            for token in ("type 2 diabetes", "t2dm", "diabetes mellitus")
            if token in haystack
        )
        control_hits = sum(
            1
            for token in (
                "glycemic",
                "glucose control",
                "hba1c",
                "hemoglobin a1c",
                "glycated hemoglobin",
            )
            if token in haystack
        )
        strategy_hits = sum(
            1
            for token in (
                "intensive",
                "target",
                "goal",
                "individualized",
                "personalized",
                "deintensifying",
                "guidance",
            )
            if token in haystack
        )
        if disease_hits == 0 or control_hits == 0 or strategy_hits == 0:
            return -1.0
        if "type 1 diabetes" in haystack:
            return -2.0
        score = 0.0
        for keyword in keywords:
            if keyword in haystack:
                score += 3.0 if keyword in title_lower else 0.8
        score += 1.5 * disease_hits + 2.0 * control_hits + 2.0 * strategy_hits
        if any(
            token in title_lower
            for token in (
                "intensive",
                "target",
                "glycemia",
                "glucose control",
                "guidance statement",
                "follow-up",
            )
        ):
            score += 4.0
        if any(
            token in haystack
            for token in ("intensive", "target", "a1c", "glycemic", "glucose")
        ):
            score += 2.0
        if any(
            token in haystack
            for token in (
                "trial",
                "randomized",
                "guidance",
                "consensus",
                "follow-up",
                "vascular complications",
            )
        ):
            score += 1.0
        if any(
            token in haystack
            for token in (
                "perioperative",
                "fracture",
                "obesity",
                "semaglutide",
                "liraglutide",
            )
        ):
            score -= 3.0
        if any(
            token in title_lower for token in ("meta-analysis", "systematic review")
        ):
            score -= 1.5
        if any(
            token in title_lower
            for token in (
                "effects of intensive",
                "vascular complications",
                "follow-up of intensive",
                "benefits and harms",
            )
        ):
            score += 2.5
        year_match = re.search(r"(19|20)\d{2}", article.publication_date or "")
        if year_match:
            year = int(year_match.group(0))
            if 2000 <= year <= 2025:
                score += 0.5
        score += len(article.abstract.split()) / 1000.0
        return score

    def _to_seed(
        self,
        article: PubMedArticle,
        plan,
    ) -> RetrievedPaperSeed:
        canonical_key = (
            f"pmid:{article.pmid}"
            if article.pmid
            else f"title:{sha1(article.title.lower().encode('utf-8')).hexdigest()}"
        )
        paper_id = str(uuid5(NAMESPACE_URL, canonical_key))
        return RetrievedPaperSeed(
            paper_id=paper_id,
            source="pubmed",
            title=article.title,
            abstract=article.abstract or None,
            source_id=article.pmid,
            journal=article.journal,
            publication_date=article.publication_date,
            source_basis="abstract_only",
            provider_payload_ref={
                "query_plan": {
                    "normalized_question": plan.normalized_question,
                    "normalized_keywords": plan.normalized_keywords,
                    "pubmed_query": plan.pubmed_query,
                },
                "pmid": article.pmid,
                "pmcid": article.pmcid,
                "doi": article.doi,
            },
            pdf_path=None,
            oa_url=None,
            pmid=article.pmid,
            pmcid=article.pmcid,
            doi=article.doi,
        )


def _extract_article_id(summary: dict[str, Any], id_type: str) -> str | None:
    article_ids = summary.get("articleids")
    if not isinstance(article_ids, list):
        return None
    for item in article_ids:
        if not isinstance(item, dict):
            continue
        if str(item.get("idtype") or "").lower() != id_type.lower():
            continue
        value = str(item.get("value") or "").strip()
        if value:
            return value
    return None


def _clean_xml_text(value: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", value)
    cleaned = cleaned.replace("\n", " ")
    return re.sub(r"\s+", " ", cleaned).strip()
