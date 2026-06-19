import os
import re
from pathlib import Path
from typing import Optional, List


class LogFinder:
    # PCL2 exports put crash reports in these subdirs (if .minecraft was packed)
    CRASH_REPORT_DIRS = [
        "crash-reports",
        "crash_reports",
        "crashreports",
    ]

    # Root-level crash files from PCL2 export
    ROOT_CRASH_FILES = [
        "crash-current.txt",
        "crash.txt",
    ]

    # Log files that may contain crash traces
    LOG_NAMES = [
        "latest.log",
        "fml-client-latest.log",
        "debug.log",
        "fml-server-latest.log",
    ]

    # JVM crash logs
    HS_ERR_PATTERN = "hs_err_pid*.log"

    # PCL2 metadata files to EXCLUDE from crash detection
    NON_CRASH_FILES = {
        "PCL启动器日志.txt",
        "环境与启动信息.txt",
        "启动脚本.bat",
        "游戏崩溃前的输出.txt",
        "游戏崩溃前输出.txt",
    }

    # Files that end with .json, .bat, .xml etc are not crash logs
    NON_CRASH_EXTENSIONS = {".json", ".bat", ".xml", ".cfg", ".properties", ".toml"}

    # PCL2 supplementary files that provide context but aren't crash logs
    SUPPLEMENTARY_FILES = {
        "环境与启动信息.txt": "env_info",
        "PCL启动器日志.txt": "pcl_log",
        "启动脚本.bat": "launch_script",
        "游戏崩溃前的输出.txt": "pre_crash_output",
        "游戏崩溃前输出.txt": "pre_crash_output",
    }

    @staticmethod
    def find_crash_log(root_dir: str) -> Optional[Path]:
        root = Path(root_dir)
        if not root.exists():
            return None

        for search_root in [root] + LogFinder._find_minecraft_dirs(root):
            result = LogFinder._search_in_tree(search_root)
            if result:
                return result

        return None

    @staticmethod
    def _search_in_tree(root: Path) -> Optional[Path]:
        # 1. Crash report directory (best source)
        for d in LogFinder.CRASH_REPORT_DIRS:
            crash_dir = root / d
            if crash_dir.exists():
                result = LogFinder._find_in_crash_reports(crash_dir)
                if result:
                    return result

        # 2. Root-level crash files
        for name in LogFinder.ROOT_CRASH_FILES:
            candidate = root / name
            if candidate.exists():
                return candidate

        # 3. Root-level latest.log (PCL2 exports it here, not in logs/)
        for name in LogFinder.LOG_NAMES:
            candidate = root / name
            if candidate.exists() and not LogFinder._is_metadata(candidate):
                return candidate

        # 4. logs/ subdirectory
        for log_dir_name in ("logs", "log"):
            logs_dir = root / log_dir_name
            if logs_dir.exists():
                for name in LogFinder.LOG_NAMES:
                    candidate = logs_dir / name
                    if candidate.exists():
                        return candidate
                log_files = sorted(
                    logs_dir.glob("*.log"),
                    key=lambda f: f.stat().st_size,
                    reverse=True,
                )
                if log_files:
                    return log_files[0]

        # 5. hs_err_pid JVM crash log (exceptional, very useful)
        for f in sorted(root.glob(LogFinder.HS_ERR_PATTERN), key=lambda x: x.stat().st_mtime, reverse=True):
            return f

        # 6. Any other .log file at root (excluding metadata)
        log_files = sorted(
            [f for f in root.glob("*.log") if not LogFinder._is_metadata(f)],
            key=lambda f: f.stat().st_size,
            reverse=True,
        )
        if log_files:
            return log_files[0]

        # 7. Any .txt that looks like a crash report (not PCL metadata)
        for f in sorted(root.glob("*.txt"), key=lambda f: f.stat().st_mtime, reverse=True):
            if LogFinder._is_metadata(f):
                continue
            if LogFinder._looks_like_crash(f):
                return f

        return None

    @staticmethod
    def _find_in_crash_reports(crash_dir: Path) -> Optional[Path]:
        crash_files = list(crash_dir.glob("crash-*.txt"))
        if not crash_files:
            crash_files = list(crash_dir.glob("*.txt"))

        if not crash_files:
            return None

        dated = []
        for f in crash_files:
            ts = LogFinder._parse_timestamp_from_filename(f.name)
            if ts:
                dated.append((ts, f))

        if dated:
            dated.sort(key=lambda x: x[0], reverse=True)
            return dated[0][1]

        crash_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        return crash_files[0]

    @staticmethod
    def _parse_timestamp_from_filename(filename: str) -> Optional[str]:
        m = re.search(r"crash-(\d{4}-\d{2}-\d{2}[_ ]\d{2}\.\d{2}\.\d{2})", filename)
        if m:
            return m.group(1).replace("_", " ")
        return None

    @staticmethod
    def _find_minecraft_dirs(root: Path) -> list[Path]:
        results = []
        for d in root.iterdir():
            if d.is_dir():
                if d.name == ".minecraft":
                    results.append(d)
                elif (d / ".minecraft").exists():
                    results.append(d / ".minecraft")
                elif (d / "crash-reports").exists():
                    results.append(d)
                elif (d / "logs").exists():
                    results.append(d)
        return results

    @staticmethod
    def _is_metadata(file_path: Path) -> bool:
        if file_path.name in LogFinder.NON_CRASH_FILES:
            return True
        if file_path.suffix.lower() in LogFinder.NON_CRASH_EXTENSIONS:
            return True
        return False

    @staticmethod
    def _looks_like_crash(file_path: Path) -> bool:
        """Quick check if a text file looks like a crash report."""
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                head = f.read(2000)
        except Exception:
            return False
        patterns = [
            r"---- Minecraft Crash Report ----",
            r"java\.lang\.\w+(?:Exception|Error)",
            r"Caused by:",
            r"Description[:\s]",
            r"at\s+net\.minecraft",
            r"Stacktrace",
        ]
        return any(re.search(p, head, re.IGNORECASE) for p in patterns)

    @staticmethod
    def find_all_logs(root_dir: str) -> List[Path]:
        root = Path(root_dir)
        results = []

        for name in LogFinder.ROOT_CRASH_FILES:
            candidate = root / name
            if candidate.exists():
                results.append(candidate)

        for d in LogFinder.CRASH_REPORT_DIRS:
            crash_dir = root / d
            if crash_dir.exists():
                results.extend(crash_dir.glob("*.txt"))

        for d in ("logs", "log"):
            logs_dir = root / d
            if logs_dir.exists():
                results.extend(logs_dir.glob("*.log"))

        results.extend(root.glob(LogFinder.HS_ERR_PATTERN))

        for pattern in ("*.txt", "*.log"):
            for f in root.glob(pattern):
                if not LogFinder._is_metadata(f):
                    results.append(f)

        seen = set()
        unique = []
        for f in results:
            resolved = f.resolve()
            if resolved not in seen:
                seen.add(resolved)
                unique.append(f)

        unique.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        return unique

    @staticmethod
    def find_supplementary(root_dir: str) -> dict[str, Optional[Path]]:
        """Find PCL2 supplementary files for extra context."""
        root = Path(root_dir)
        result = {}
        for search_root in [root] + LogFinder._find_minecraft_dirs(root):
            for filename, key in LogFinder.SUPPLEMENTARY_FILES.items():
                if key not in result:
                    candidate = search_root / filename
                    if candidate.exists():
                        result[key] = candidate

            # hs_err_pid logs (may appear at root)
            if "hs_err" not in result:
                hs_files = sorted(
                    search_root.glob(LogFinder.HS_ERR_PATTERN),
                    key=lambda x: x.stat().st_mtime, reverse=True,
                )
                if hs_files:
                    result["hs_err"] = hs_files[0]
        return result
