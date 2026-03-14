"""
DevScope — HackerRank Service
Fetches and normalizes HackerRank profile data via REST API and HTML scraping.
Uses httpx for true async HTTP requests.

Strategy:
  1. REST API  → /rest/hackers/{user}/badges,  /rest/hackers/{user}
  2. HTML page → BeautifulSoup fallback for badges / certs visible on profile
"""

import logging
import re
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.utils.helpers import safe_get, extract_username_from_url

logger = logging.getLogger("devscope.hackerrank")

# ── Endpoints ─────────────────────────────────────
_HR_BASE = "https://www.hackerrank.com"
_HR_REST_PROFILE = _HR_BASE + "/rest/contests/master/hackers/{username}"
_HR_REST_BADGES = _HR_BASE + "/rest/hackers/{username}/badges"
_HR_REST_SCORES = _HR_BASE + "/rest/hackers/{username}/scores_elo"
_HR_PROFILE_PAGE = _HR_BASE + "/profile/{username}"

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html",
}


class HackerRankService:
    """Handles all HackerRank data retrieval and normalization."""

    def __init__(self):
        self._timeout = settings.REQUEST_TIMEOUT

    # ── Public Interface ──────────────────────────

    async def fetch_profile(self, url: str) -> Optional[dict]:
        """
        Fetch a HackerRank profile by URL.
        Returns a normalized dict or None if the profile cannot be retrieved.
        """
        try:
            username = extract_username_from_url(url)
        except ValueError:
            logger.warning("Could not extract username from URL: %s", url)
            return None

        logger.info("Fetching HackerRank data for '%s'", username)

        async with httpx.AsyncClient(
            headers=_HEADERS,
            timeout=httpx.Timeout(self._timeout),
            follow_redirects=True,
        ) as client:
            # Fetch from multiple sources
            profile_data = await self._fetch_rest_profile(client, username)
            badges_data = await self._fetch_rest_badges(client, username)
            scores_data = await self._fetch_rest_scores(client, username)
            page_data = await self._scrape_profile_page(client, username)

        # If both REST profile and page scraping fail, we have nothing
        if profile_data is None and page_data is None:
            logger.warning("HackerRank profile not found for '%s'", username)
            return None

        return self._normalize(username, profile_data, badges_data, scores_data, page_data)

    # ── REST API Fetchers ─────────────────────────

    async def _fetch_json(self, client: httpx.AsyncClient, url: str) -> Optional[dict]:
        """Generic JSON fetcher with full error handling."""
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()
        except httpx.TimeoutException:
            logger.error("HackerRank request timed out: %s", url)
        except httpx.ConnectError:
            logger.error("Network error connecting to HackerRank: %s", url)
        except httpx.HTTPStatusError as http_err:
            logger.error("HackerRank HTTP error at %s: %s", url, http_err)
        except (ValueError, KeyError) as parse_err:
            logger.error("Failed to parse HackerRank JSON: %s", parse_err)
        return None

    async def _fetch_rest_profile(self, client: httpx.AsyncClient, username: str) -> Optional[dict]:
        """Fetch core profile via REST API."""
        data = await self._fetch_json(client, _HR_REST_PROFILE.format(username=username))
        return safe_get(data, "model") if data else None

    async def _fetch_rest_badges(self, client: httpx.AsyncClient, username: str) -> Optional[list]:
        """Fetch badge list via REST API."""
        data = await self._fetch_json(client, _HR_REST_BADGES.format(username=username))
        return safe_get(data, "models") if data else None

    async def _fetch_rest_scores(self, client: httpx.AsyncClient, username: str) -> Optional[list]:
        """Fetch skill scores via REST API."""
        data = await self._fetch_json(client, _HR_REST_SCORES.format(username=username))
        return safe_get(data, "models") if data else None

    # ── HTML Scraper ──────────────────────────────

    async def _scrape_profile_page(self, client: httpx.AsyncClient, username: str) -> Optional[dict]:
        """
        Scrape the public profile HTML page as a fallback.
        Extracts badges and certificates visible on the page.
        """
        try:
            resp = await client.get(_HR_PROFILE_PAGE.format(username=username))
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.warning("Could not load HackerRank profile page: %s", e)
            return None
        except httpx.RequestError as e:
            logger.warning("Could not load HackerRank profile page: %s", e)
            return None

        try:
            soup = BeautifulSoup(resp.text, "html.parser")
            return {
                "badges_from_page": self._extract_badges_from_html(soup),
                "certificates_from_page": self._extract_certificates_from_html(soup),
                "bio": self._extract_bio_from_html(soup),
            }
        except Exception as parse_err:
            logger.warning("HTML parsing failed for HackerRank profile: %s", parse_err)
            return None

    # ── HTML Extraction Helpers ───────────────────

    @staticmethod
    def _extract_badges_from_html(soup: BeautifulSoup) -> list[dict]:
        """Extract badge info from profile page HTML."""
        badges = []
        try:
            # Look for badge containers — defensive against layout changes
            badge_sections = soup.find_all(
                "div", class_=re.compile(r"badge", re.IGNORECASE)
            )
            for section in badge_sections:
                title_el = section.find(["h2", "h3", "p", "span"], string=True)
                star_els = section.find_all(
                    "svg", class_=re.compile(r"star", re.IGNORECASE)
                )
                if title_el:
                    badges.append({
                        "name": title_el.get_text(strip=True),
                        "stars": len(star_els),
                    })
        except Exception:
            pass  # Never crash on DOM changes
        return badges

    @staticmethod
    def _extract_certificates_from_html(soup: BeautifulSoup) -> list[str]:
        """Extract certificate names from profile page."""
        certs = []
        try:
            cert_sections = soup.find_all(
                "div", class_=re.compile(r"certific", re.IGNORECASE)
            )
            for section in cert_sections:
                title_el = section.find(["h2", "h3", "p", "a", "span"], string=True)
                if title_el:
                    text = title_el.get_text(strip=True)
                    if text and text not in certs:
                        certs.append(text)
        except Exception:
            pass
        return certs

    @staticmethod
    def _extract_bio_from_html(soup: BeautifulSoup) -> str:
        """Extract user bio/about text."""
        try:
            bio_el = soup.find("div", class_=re.compile(r"bio|about", re.IGNORECASE))
            if bio_el:
                return bio_el.get_text(strip=True)
        except Exception:
            pass
        return ""

    # ── Normalization ─────────────────────────────

    def _normalize(
        self,
        username: str,
        profile: Optional[dict],
        badges_list: Optional[list],
        scores_list: Optional[list],
        page_data: Optional[dict],
    ) -> dict:
        """Merge all data sources into a single structured dictionary."""

        # ── Badges from REST API ──────────────────
        parsed_badges = self._parse_rest_badges(badges_list)

        # ── Merge HTML badges as fallback ─────────
        html_badges = safe_get(page_data, "badges_from_page", default=[])
        if not parsed_badges and html_badges:
            parsed_badges = html_badges

        # ── Certificates ──────────────────────────
        certificates = safe_get(page_data, "certificates_from_page", default=[])

        # ── Skill scores ──────────────────────────
        skills = self._parse_skill_scores(scores_list)

        # ── Problem-solving badge level ───────────
        ps_badge = self._find_problem_solving_badge(parsed_badges)

        # ── Language badges ───────────────────────
        language_badges = self._find_language_badges(parsed_badges)

        # ── Total challenges solved (sum across all badges) ──
        total_challenges = sum(
            int(b.get("solved", 0)) for b in parsed_badges if isinstance(b, dict)
        )

        display_name = safe_get(profile, "name", default="")

        return {
            "username": username,
            "name": display_name,
            "profile_display_name": display_name if display_name else username,
            "country": safe_get(profile, "country", default=""),
            "school": safe_get(profile, "school", default=""),
            "bio": safe_get(page_data, "bio", default=""),
            "total_badges": len(parsed_badges),
            "total_challenges_solved": total_challenges,
            "problem_solving_badge_level": ps_badge,
            "language_badges": language_badges,
            "badges": parsed_badges,
            "certificates": certificates,
            "certificates_count": len(certificates),
            "skills": skills,
            "followers_count": safe_get(profile, "followers_count", default=0),
        }

    # ── Badge Parsing ─────────────────────────────

    @staticmethod
    def _parse_rest_badges(badges_list: Optional[list]) -> list[dict]:
        """Parse badge objects from REST API response."""
        if not badges_list:
            return []
        result = []
        for badge in badges_list:
            if not isinstance(badge, dict):
                continue
            result.append({
                "name": badge.get("badge_name", badge.get("name", "Unknown")),
                "stars": int(badge.get("stars", badge.get("current_points", 0))),
                "solved": int(badge.get("solved", 0)),
            })
        return result

    @staticmethod
    def _find_problem_solving_badge(badges: list[dict]) -> int:
        """Find the star-level for the 'Problem Solving' badge. Returns 0 if absent."""
        for badge in badges:
            name = badge.get("name", "").lower()
            if "problem" in name and "solv" in name:
                return int(badge.get("stars", 0))
        return 0

    @staticmethod
    def _find_language_badges(badges: list[dict]) -> list[dict]:
        """
        Extract language-specific badges (e.g., Python, Java, C++).
        Filters out non-language badges like 'Problem Solving', 'SQL', '30 Days'.
        """
        non_language = {"problem solving", "sql", "30 days of code", "10 days of"}
        result = []
        for badge in badges:
            name = badge.get("name", "")
            if not name:
                continue
            name_lower = name.lower()
            if any(skip in name_lower for skip in non_language):
                continue
            result.append({
                "language": name,
                "stars": int(badge.get("stars", 0)),
            })
        return result

    @staticmethod
    def _parse_skill_scores(scores_list: Optional[list]) -> list[dict]:
        """Parse ELO-based skill scores into a clean list."""
        if not scores_list:
            return []
        result = []
        for entry in scores_list:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name", "")
            score = entry.get("practice", {}).get("score", 0) if isinstance(entry.get("practice"), dict) else 0
            if name:
                result.append({
                    "skill": name,
                    "score": float(score) if score else 0.0,
                })
        result.sort(key=lambda x: x["score"], reverse=True)
        return result
