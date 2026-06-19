import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class RuleMatch:
    category: str
    pattern: str
    description: str
    solution: str
    mod_names: str = ""
    severity: str = "medium"
    confidence: float = 0.0
    matched_lines: list = field(default_factory=list)


class RuleEngine:
    def __init__(self, seed_data_path: Optional[Path] = None):
        self.rules = []
        self.exit_codes = {}
        self.mod_conflicts = []
        if seed_data_path is None:
            seed_data_path = Path(__file__).parent.parent / "knowledge" / "seed_data.json"
        self._load_seed_data(seed_data_path)

    def _load_seed_data(self, path: Path):
        if not path.exists():
            return
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.rules = data.get("known_crashes", [])
        for item in data.get("exit_codes", []):
            self.exit_codes[item["code"]] = {
                "meaning": item["meaning"],
                "suggestion": item["suggestion"],
            }
        self.mod_conflicts = data.get("mod_conflicts", [])

    def analyze(self, log_content: str) -> list[RuleMatch]:
        matches = []

        # Check exit codes in the first 20 lines
        head = "\n".join(log_content.splitlines()[:30])
        exit_match = self._check_exit_codes(head)
        if exit_match:
            matches.append(exit_match)

        for rule in self.rules:
            primary = rule.get("pattern", "")
            if not primary:
                continue

            match_result = self._match_rule(log_content, rule)
            if match_result:
                matches.append(match_result)

        # Check mod conflicts
        mod_list = self._extract_mod_list(log_content)
        conflict_matches = self._check_mod_conflicts(mod_list)
        matches.extend(conflict_matches)

        matches.sort(key=lambda m: m.confidence, reverse=True)
        return matches

    def _match_rule(self, content: str, rule: dict) -> Optional[RuleMatch]:
        primary = rule.get("pattern", "")
        compiled = re.compile(primary, re.IGNORECASE | re.MULTILINE)

        main_matches = list(compiled.finditer(content))
        if not main_matches:
            return None

        confidence = 0.4
        matched_lines = []
        for m in main_matches:
            line_start = max(0, m.start() - 200)
            line_end = min(len(content), m.end() + 200)
            snippet = content[line_start:line_end].strip()
            matched_lines.append(snippet)

        # Boost confidence if sub-patterns are found
        sub_patterns = rule.get("sub_patterns", [])
        sub_hits = 0
        for sp in sub_patterns:
            if re.search(sp, content, re.IGNORECASE):
                sub_hits += 1

        if sub_patterns:
            confidence += 0.3 * (sub_hits / len(sub_patterns))

        # Boost if the pattern is in a "Caused by" line
        caused_by_match = re.search(
            rf"Caused by:.*{re.escape(primary[:30])}",
            content,
            re.IGNORECASE,
        )
        if caused_by_match:
            confidence += 0.2

        # Boost if pattern appears multiple times or in key sections
        if len(main_matches) > 2:
            confidence += 0.1

        # Boost for exit code matches
        if "Exit code" in primary or "exit code" in primary.lower():
            confidence += 0.2

        confidence = min(confidence, 1.0)

        return RuleMatch(
            category=rule.get("category", "UNKNOWN"),
            pattern=primary,
            description=rule.get("description", ""),
            solution=rule.get("solution", ""),
            mod_names=rule.get("mod_names", ""),
            severity=rule.get("severity", "medium"),
            confidence=confidence,
            matched_lines=matched_lines[:3],
        )

    def _check_exit_codes(self, head_content: str) -> Optional[RuleMatch]:
        exit_code_pat = re.compile(
            r"(?:Process crashed with |exit code[:\s]*|exited with code[:\s]*)(-?\d+)",
            re.IGNORECASE,
        )

        for m in exit_code_pat.finditer(head_content):
            code = m.group(1)
            if code in self.exit_codes:
                info = self.exit_codes[code]
                return RuleMatch(
                    category="NATIVE_CRASH",
                    pattern=f"Exit code {code}",
                    description=f"进程退出码 {code}: {info['meaning']}",
                    solution=info["suggestion"],
                    severity="high" if code != "0" else "low",
                    confidence=0.85,
                    matched_lines=[m.group(0)],
                )

        return None

    def _extract_mod_list(self, content: str) -> list[str]:
        mods = set()

        patterns = [
            r"Mod List:\s*\n((?:\s*\|.*\n?)+)",
            r"Mods:\s*\[([^\]]+)\]",
            r"\bmodid\s*=\s*['\"]?(\w+)['\"]?",
            r"com\.([a-zA-Z0-9_]+)\.[a-zA-Z]+.*?(?:Exception|Error|at )",
        ]

        for pat in patterns:
            for m in re.finditer(pat, content, re.IGNORECASE):
                text = m.group(0)
                words = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,}", text)
                for w in words:
                    if len(w) > 3 and w.lower() not in ("java", "net", "com", "org", "mod", "minecraft"):
                        mods.add(w)

        return sorted(mods)

    def _check_mod_conflicts(self, mod_list: list[str]) -> list[RuleMatch]:
        matches = []
        mod_set = {m.lower() for m in mod_list}

        for conflict in self.mod_conflicts:
            a = conflict["mod_a"].lower()
            b = conflict["mod_b"].lower()
            if a in mod_set and b in mod_set:
                if conflict["status"] in ("conflict", "known_issue"):
                    matches.append(RuleMatch(
                        category="MOD_CONFLICT",
                        pattern=f"{conflict['mod_a']} + {conflict['mod_b']}",
                        description=f"已知不兼容: {conflict['mod_a']} 与 {conflict['mod_b']} - {conflict['description']}",
                        solution=conflict.get("fix_version", conflict["description"]),
                        mod_names=f"{conflict['mod_a']}, {conflict['mod_b']}",
                        severity="high" if conflict["status"] == "conflict" else "medium",
                        confidence=0.9,
                    ))

        return matches

    def get_exit_code_info(self, code: str) -> Optional[dict]:
        return self.exit_codes.get(code)
