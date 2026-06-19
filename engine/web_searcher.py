import re
import time
import requests
from typing import Optional
from urllib.parse import quote


class WebSearcher:
    SEARCH_URLS = {
        "github": "https://api.github.com/search/issues",
        "bing": None,
    }

    MC_WIKI_URLS = [
        "https://minecraft.fandom.com/wiki/",
        "https://ftbwiki.org/",
    ]

    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self._cache = {}
        self._last_request = 0
        self._min_interval = 1.0

    def _rate_limit(self):
        elapsed = time.time() - self._last_request
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request = time.time()

    def search_github_issues(self, query: str, repo: str = "") -> Optional[str]:
        cache_key = f"gh:{repo}:{query}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        self._rate_limit()

        if repo:
            search_url = f"https://api.github.com/search/issues?q={quote(query)}+repo:{repo}&sort=updated&order=desc&per_page=3"
        else:
            search_url = f"https://api.github.com/search/issues?q={quote(query)}+language:java&sort=updated&order=desc&per_page=3"

        try:
            headers = {"Accept": "application/vnd.github.v3+json"}
            resp = requests.get(search_url, headers=headers, timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json()
                items = data.get("items", [])
                if items:
                    results = []
                    for item in items[:3]:
                        title = item.get("title", "")
                        html_url = item.get("html_url", "")
                        state = item.get("state", "")
                        results.append(f"- [{state}] {title}\n  {html_url}")
                    result = "\n".join(results)
                    self._cache[cache_key] = result
                    return result
        except Exception:
            pass

        self._cache[cache_key] = None
        return None

    def search_mod_issues(self, mod_name: str, error_keyword: str) -> Optional[str]:
        query = f"{mod_name} {error_keyword} crash"
        return self.search_github_issues(query)

    def extract_error_excerpt(self, content: str) -> tuple[str, str]:
        description_match = re.search(
            r"Description[:\s]*(.*?)(?:\n\n|\n[A-Z])",
            content,
            re.IGNORECASE | re.DOTALL,
        )
        description = description_match.group(1).strip() if description_match else ""

        caused_by_match = re.search(
            r"Caused by:\s*(.*?)(?:\n\tat|\n\n|\Z)",
            content,
            re.IGNORECASE | re.DOTALL,
        )
        caused_by = caused_by_match.group(1).strip() if caused_by_match else ""

        if not caused_by:
            exception_match = re.search(
                r"(?:java\.|net\.minecraft\.|com\.)\S+?(?:Exception|Error|Crash)[^\n]*",
                content,
                re.IGNORECASE,
            )
            caused_by = exception_match.group(0).strip() if exception_match else ""

        return description, caused_by

    def extract_mod_names_from_stacktrace(self, content: str) -> list[str]:
        mod_classes = set()
        for m in re.finditer(r"at\s+(com\.\w+\.\w+)", content):
            parts = m.group(1).split(".")
            if len(parts) >= 3:
                mod_classes.add(parts[1])

        for m in re.finditer(r"Mod[:\s]+([A-Za-z][A-Za-z0-9 _-]+)", content):
            name = m.group(1).strip()
            if len(name) > 2:
                mod_classes.add(name)

        return sorted(mod_classes)
