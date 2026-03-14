"""
DevScope — LeetCode Service
Fetches and normalizes LeetCode profile data via the public GraphQL API.
Uses httpx for true async HTTP requests.
"""

import logging
from typing import Optional

import httpx

from app.config import settings
from app.utils.helpers import safe_get, extract_username_from_url

logger = logging.getLogger("devscope.leetcode")

# ── LeetCode GraphQL endpoint (public, no auth needed) ────
_LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql"

# ── GraphQL Queries ───────────────────────────────────────

_USER_PROFILE_QUERY = """
query getUserProfile($username: String!) {
    matchedUser(username: $username) {
        username
        profile {
            realName
            ranking
            reputation
            starRating
        }
        submitStatsGlobal: submitStats {
            acSubmissionNum {
                difficulty
                count
                submissions
            }
        }
        badges {
            name
        }
        languageProblemCount {
            languageName
            problemsSolved
        }
    }
}
"""

_USER_CONTEST_QUERY = """
query userContestRankingInfo($username: String!) {
    userContestRanking(username: $username) {
        attendedContestsCount
        rating
        globalRanking
        topPercentage
    }
}
"""

_USER_ACTIVITY_QUERY = """
query userProfileCalendar($username: String!) {
    matchedUser(username: $username) {
        userCalendar {
            activeYears
            totalActiveDays
            streak
        }
        tagProblemCounts {
            advanced {
                tagName
                problemsSolved
            }
            intermediate {
                tagName
                problemsSolved
            }
            fundamental {
                tagName
                problemsSolved
            }
        }
    }
}
"""

_HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com",
}


class LeetCodeService:
    """Handles all LeetCode data retrieval and normalization."""

    def __init__(self):
        self._timeout = settings.REQUEST_TIMEOUT

    # ── Public Interface ──────────────────────────

    async def fetch_profile(self, url: str) -> Optional[dict]:
        """
        Fetch a LeetCode profile by URL.
        Returns a normalized dict or None if the profile cannot be retrieved.
        """
        try:
            username = extract_username_from_url(url)
        except ValueError:
            logger.warning("Could not extract username from URL: %s", url)
            return None

        logger.info("Fetching LeetCode data for '%s'", username)

        async with httpx.AsyncClient(
            headers=_HEADERS,
            timeout=httpx.Timeout(self._timeout),
        ) as client:
            profile = await self._query_profile(client, username)
            contest = await self._query_contest(client, username)
            activity = await self._query_activity(client, username)

        # If the core profile query failed entirely, return None
        if profile is None:
            logger.warning("LeetCode profile not found for '%s'", username)
            return None

        return self._normalize(username, profile, contest, activity)

    # ── GraphQL Helpers ───────────────────────────

    async def _execute_query(
        self, client: httpx.AsyncClient, query: str, variables: dict
    ) -> Optional[dict]:
        """Execute a GraphQL query and return the data dict, or None on failure."""
        try:
            response = await client.post(
                _LEETCODE_GRAPHQL_URL,
                json={"query": query, "operationName": None, "variables": variables},
            )
            response.raise_for_status()
            body = response.json()

            if "errors" in body:
                logger.warning("LeetCode GraphQL errors: %s", body["errors"])
                return None

            return body.get("data")

        except httpx.TimeoutException:
            logger.error("LeetCode API request timed out")
            return None
        except httpx.ConnectError:
            logger.error("Network error connecting to LeetCode API")
            return None
        except httpx.HTTPStatusError as http_err:
            logger.error("LeetCode API HTTP error: %s", http_err)
            return None
        except (ValueError, KeyError) as parse_err:
            logger.error("Failed to parse LeetCode response: %s", parse_err)
            return None

    async def _query_profile(self, client: httpx.AsyncClient, username: str) -> Optional[dict]:
        """Fetch core profile + submission stats."""
        data = await self._execute_query(client, _USER_PROFILE_QUERY, {"username": username})
        return safe_get(data, "matchedUser") if data else None

    async def _query_contest(self, client: httpx.AsyncClient, username: str) -> Optional[dict]:
        """Fetch contest ranking info."""
        data = await self._execute_query(client, _USER_CONTEST_QUERY, {"username": username})
        return safe_get(data, "userContestRanking") if data else None

    async def _query_activity(self, client: httpx.AsyncClient, username: str) -> Optional[dict]:
        """Fetch calendar activity + tag stats."""
        data = await self._execute_query(client, _USER_ACTIVITY_QUERY, {"username": username})
        return safe_get(data, "matchedUser") if data else None

    # ── Normalization ─────────────────────────────

    def _normalize(
        self,
        username: str,
        profile: dict,
        contest: Optional[dict],
        activity: Optional[dict],
    ) -> dict:
        """Merge raw API fragments into a single structured dictionary."""

        # ── Submission stats by difficulty ─────────
        ac_stats = safe_get(profile, "submitStatsGlobal", "acSubmissionNum", default=[])
        solved_map = self._parse_difficulty_counts(ac_stats)

        # ── Language breakdown ────────────────────
        lang_counts = safe_get(profile, "languageProblemCount", default=[])
        languages = self._parse_languages(lang_counts)

        # ── Badges ────────────────────────────────
        raw_badges = safe_get(profile, "badges", default=[])
        badges = [b.get("name", "") for b in raw_badges if isinstance(b, dict)]

        # ── Skill tags from activity ──────────────
        skill_tags = self._parse_skill_tags(activity)

        # ── Calendar ──────────────────────────────
        calendar = safe_get(activity, "userCalendar", default={})

        real_name = safe_get(profile, "profile", "realName", default="")

        return {
            "username": username,
            "real_name": real_name,
            "profile_display_name": real_name if real_name else username,
            "ranking": safe_get(profile, "profile", "ranking", default=None),
            "reputation": safe_get(profile, "profile", "reputation", default=0),
            "total_solved": solved_map.get("All", 0),
            "easy_solved": solved_map.get("Easy", 0),
            "medium_solved": solved_map.get("Medium", 0),
            "hard_solved": solved_map.get("Hard", 0),
            "acceptance_rate": self._compute_acceptance_rate(ac_stats),
            "contest_rating": safe_get(contest, "rating", default=None),
            "contests_attended": safe_get(contest, "attendedContestsCount", default=0),
            "global_contest_ranking": safe_get(contest, "globalRanking", default=None),
            "top_percentage": safe_get(contest, "topPercentage", default=None),
            "active_days": safe_get(calendar, "totalActiveDays", default=0),
            "max_streak": safe_get(calendar, "streak", default=0),
            "active_years": safe_get(calendar, "activeYears", default=[]),
            "badges": badges,
            "languages": languages,
            "skill_tags": skill_tags,
        }

    # ── Parsing Helpers ───────────────────────────

    @staticmethod
    def _parse_difficulty_counts(ac_stats: list) -> dict:
        """Map difficulty labels to solved counts."""
        result: dict[str, int] = {}
        for entry in ac_stats:
            if isinstance(entry, dict):
                difficulty = entry.get("difficulty", "")
                count = entry.get("count", 0)
                result[difficulty] = int(count) if count else 0
        return result

    @staticmethod
    def _compute_acceptance_rate(ac_stats: list) -> float:
        """Calculate overall acceptance rate from submission stats."""
        total_accepted = 0
        total_submitted = 0
        for entry in ac_stats:
            if isinstance(entry, dict) and entry.get("difficulty") != "All":
                total_accepted += int(entry.get("count", 0))
                total_submitted += int(entry.get("submissions", 0))
        if total_submitted == 0:
            return 0.0
        return round((total_accepted / total_submitted) * 100, 2)

    @staticmethod
    def _parse_languages(lang_counts: list) -> list[dict]:
        """Extract language-level problem counts."""
        languages = []
        for entry in lang_counts:
            if isinstance(entry, dict):
                name = entry.get("languageName", "")
                solved = int(entry.get("problemsSolved", 0))
                if name and solved > 0:
                    languages.append({"language": name, "problems_solved": solved})
        # Sort by problems solved, descending
        languages.sort(key=lambda x: x["problems_solved"], reverse=True)
        return languages

    @staticmethod
    def _parse_skill_tags(activity: Optional[dict]) -> list[dict]:
        """Combine fundamental / intermediate / advanced tag counts."""
        if activity is None:
            return []

        tags: dict[str, int] = {}
        tag_data = safe_get(activity, "tagProblemCounts", default={})

        for tier in ("fundamental", "intermediate", "advanced"):
            entries = tag_data.get(tier, []) if isinstance(tag_data, dict) else []
            for entry in entries:
                if isinstance(entry, dict):
                    name = entry.get("tagName", "")
                    solved = int(entry.get("problemsSolved", 0))
                    if name:
                        tags[name] = tags.get(name, 0) + solved

        # Return as sorted list of dicts
        result = [{"tag": k, "problems_solved": v} for k, v in tags.items() if v > 0]
        result.sort(key=lambda x: x["problems_solved"], reverse=True)
        return result
