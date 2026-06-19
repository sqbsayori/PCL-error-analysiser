import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Callable

from core.extractor import Extractor
from core.log_finder import LogFinder
from engine.ai_client import AIClient
from engine.rule_engine import RuleEngine
from engine.knowledge_base import KnowledgeBase
from engine.web_searcher import WebSearcher
from core.report_builder import ReportBuilder
from utils.config import load_config


@dataclass
class AnalysisResult:
    log_path: str = ""
    log_files: list[str] = field(default_factory=list)
    crash_text: str = ""
    env_info: str = ""
    hs_err_log: str = ""
    pre_crash_output: str = ""
    ai_analysis: str = ""
    final_report: str = ""
    local_analysis: dict = field(default_factory=dict)


class Analyzer:
    def __init__(self, progress_callback: Optional[Callable[[str, int], None]] = None):
        self.extractor = Extractor()
        self.log_finder = LogFinder()
        self.ai_client = AIClient()
        self.rule_engine = RuleEngine()
        self.knowledge_base = KnowledgeBase()
        self.web_searcher = WebSearcher()
        self.report_builder = ReportBuilder()
        self.config = load_config()
        self.progress = progress_callback or (lambda msg, pct: None)

    def analyze(self, archive_path: str, use_ai: bool = True) -> AnalysisResult:
        result = AnalysisResult()

        # Step 0: Extract ZIP
        self.progress("正在解压压缩包...", 5)
        extracted = self.extractor.extract(archive_path)

        # Step 1: Find the primary crash log
        self.progress("正在定位崩溃日志...", 15)
        log_file = self.log_finder.find_crash_log(str(extracted))
        if not log_file:
            result.final_report = self.report_builder.build_error(
                "未在压缩包中找到任何崩溃日志文件。"
            )
            self.extractor.cleanup()
            return result

        result.log_path = str(log_file)
        result.log_files.append(log_file.name)

        # Step 2: Read all relevant files as raw text
        self.progress("正在读取文件内容...", 30)
        result.crash_text = self._read_file(log_file)

        # Step 3: Read supplementary files
        supp = self.log_finder.find_supplementary(str(extracted))
        for key, path in supp.items():
            if key == "env_info":
                result.env_info = self._read_file(path)
            elif key == "pre_crash_output":
                result.pre_crash_output = self._read_file(path)
                result.log_files.append(path.name)
            elif key == "hs_err":
                result.hs_err_log = self._read_file(path)
                result.log_files.append(path.name)

        # Step 4: Analysis (AI or Local)
        if use_ai:
            self.progress("正在调用 AI 分析...", 70)
            self.ai_client.refresh_config()
            result.ai_analysis = self.ai_client.analyze(
                result.crash_text,
                result.pre_crash_output,
                result.hs_err_log,
            )
            self.progress("正在生成分析报告...", 90)
            if result.ai_analysis and "[AI 分析失败]" not in result.ai_analysis:
                result.final_report = self.report_builder.build_from_ai(result)
            else:
                # AI failed, fall back to local
                self._run_local_analysis(result)
                result.final_report = self.report_builder.build_local(result)
        else:
            self.progress("正在运行本地规则分析...", 60)
            self._run_local_analysis(result)
            self.progress("正在生成分析报告...", 85)
            result.final_report = self.report_builder.build_local(result)

        self.progress("分析完成", 100)
        self.extractor.cleanup()
        return result

    def _run_local_analysis(self, result: AnalysisResult):
        """Run rule engine + knowledge base on the crash text."""
        full_text = result.crash_text
        if result.pre_crash_output:
            full_text += "\n" + result.pre_crash_output

        # Rule engine matches
        rule_matches = self.rule_engine.analyze(full_text)

        # Quick regex parsing for key info
        info = {
            "exception_type": self._quick_find_exception(full_text),
            "description": self._quick_find(
                full_text,
                r"Description[:\s]+(.+?)(?:\n\n|\n[A-Z])",
                re.DOTALL | re.IGNORECASE,
            ),
            "caused_by": self._quick_find(
                full_text,
                r"Caused by:\s*(.+?)(?:\n\tat|\n\n|\n[A-Z]|\Z)",
                re.DOTALL,
            ),
            "java_version": self._quick_find(
                full_text,
                r"Java(?: VM)? Version[:\s]*([^\n,]+)",
            ),
            "mc_version": self._quick_find(
                full_text,
                r"Minecraft Version[:\s]*([^\n]+)",
            ),
            "first_suppressed_mod": self._quick_find(
                full_text,
                r"Suppressed:.*?ModLoadingException:\s*(.+?)\s+encountered",
            ),
        }

        # Extract mod names from crash report's Mod List section
        mod_names = []
        mod_list_match = re.search(
            r"Mod List:\s*\n((?:\s*\|[^\n]*\n)+)",
            full_text, re.IGNORECASE,
        )
        if mod_list_match:
            for line in mod_list_match.group(1).split("\n"):
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 3 and parts[1] not in ("Name", "-", "---", ""):
                    mod_names.append(parts[1])

        # Knowledge base search for matching solutions
        kb_matches = []
        if info["exception_type"]:
            kb_matches = self.knowledge_base.search(info["exception_type"])
        if not kb_matches and rule_matches:
            for rm in rule_matches[:2]:
                kb_matches.extend(self.knowledge_base.search(rm.pattern, rm.category))

        # Web search: GitHub issues for the root mod
        web_results = ""
        if mod_names and self.config.get("enable_web_search", True):
            self.progress("正在联网搜索...", 75)
            first_mod = mod_names[0] if mod_names else ""
            error_keyword = info.get("caused_by", "").split(":")[0] if info.get("caused_by") else "crash"
            if first_mod and error_keyword:
                web_results = self.web_searcher.search_mod_issues(first_mod, error_keyword) or ""

        result.local_analysis = {
            "info": info,
            "rule_matches": rule_matches,
            "mod_names": mod_names,
            "kb_matches": kb_matches[:5],
            "web_results": web_results,
        }

    def _quick_find(self, text: str, pattern: str, flags: int = 0) -> str:
        m = re.search(pattern, text, flags)
        if m:
            return m.group(1).strip().replace("\n", " ")[:200]
        return ""

    def _quick_find_exception(self, text: str) -> str:
        """Find the most relevant exception, skipping generic wrappers."""
        # Priority: first Suppressed Caused by (root cause in cascades)
        m = re.search(
            r"Suppressed:.*?\n.*?Caused by:\s*((?:java\.\w+\.|net\.minecraft\.)\w+(?:Exception|Error))",
            text[:8000], re.DOTALL | re.IGNORECASE,
        )
        if m:
            return m.group(1).strip()

        # Priority: first non-RuntimeException Caused by
        for match in re.finditer(
            r"Caused by:\s*((?:java\.\w+\.|net\.minecraft\.)\w+(?:Exception|Error))",
            text[:8000], re.IGNORECASE,
        ):
            exc = match.group(1).strip()
            if "RuntimeException" not in exc:
                return exc

        # Fallback: any Exception
        m = re.search(
            r"((?:java\.\w+\.|net\.minecraft\.)\w+(?:Exception|Error))",
            text[:3000], re.IGNORECASE,
        )
        return m.group(1).strip() if m else ""

    def _read_file(self, file_path) -> str:
        path = Path(str(file_path))
        if not path.exists():
            return ""
        for encoding in ("utf-8", "gbk", "latin-1"):
            try:
                return path.read_text(encoding=encoding, errors="replace")
            except Exception:
                continue
        return ""
