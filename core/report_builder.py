import re
from engine.rule_engine import RuleMatch


class ReportBuilder:

    def build_from_ai(self, result) -> str:
        files = "、".join(result.log_files)
        return (
            f"# 🎮 Minecraft 崩溃分析报告\n\n"
            f"---\n\n"
            f"**分析文件：** {files}\n\n"
            f"---\n\n"
            f"{result.ai_analysis}\n\n"
            f"---\n\n"
            f"*报告由 MC Crash Analyzer 自动生成 — AI 深度分析*"
        )

    def build_local(self, result) -> str:
        files = "、".join(result.log_files)
        la = result.local_analysis
        info = la.get("info", {})
        rule_matches = la.get("rule_matches", [])
        mod_names = la.get("mod_names", [])
        kb_matches = la.get("kb_matches", [])

        parts = [f"# 🎮 Minecraft 崩溃分析报告\n"]
        parts.append(f"**分析文件：** {files}  |  **模式：** 本地规则分析\n")
        parts.append("---\n")

        # Basic info
        parts.append("## 📋 基本信息\n")
        rows = []
        if info.get("mc_version"):
            rows.append(f"| Minecraft 版本 | {info['mc_version']} |")
        if info.get("java_version"):
            rows.append(f"| Java 版本 | {info['java_version']} |")
        if rows:
            parts.append("| 项目 | 详情 |")
            parts.append("|------|------|")
            parts.extend(rows)
            parts.append("")

        # Environment summary
        env_summary = self._env_summary(result.env_info)
        if env_summary:
            parts.append(env_summary)

        # Key error info
        parts.append("## 🔍 崩溃原因分析\n")

        if info.get("exception_type"):
            parts.append(f"- **异常类型：** `{info['exception_type']}`")
        if info.get("caused_by"):
            parts.append(f"- **根因：** `{info['caused_by']}`")
        if info.get("description"):
            parts.append(f"- **崩溃描述：** {info['description']}")
        if info.get("first_suppressed_mod"):
            parts.append(f"- **首个失败 Mod：** {info['first_suppressed_mod']}（若有多条 ModLoadingException，此 Mod 可能为级联失败的根因）")

        parts.append("")

        # Rule engine matches
        if rule_matches:
            parts.append("### 规则引擎诊断\n")
            for i, rm in enumerate(rule_matches[:4], 1):
                confidence_bar = "█" * int(rm.confidence * 10) + "░" * (10 - int(rm.confidence * 10))
                parts.append(f"**{i}. [{rm.category}] {rm.description}**")
                parts.append(f"   置信度: `{confidence_bar}` {rm.confidence:.0%}")
                if rm.solution:
                    parts.append(f"   建议: {rm.solution[:200]}")
                parts.append("")
        elif info.get("exception_type"):
            parts.append("### 关键堆栈\n")
            stack = result.crash_text[:2000]
            if len(result.crash_text) > 2000:
                stack += "\n... (已截断，完整内容见原始日志)"
            parts.append(f"```\n{stack}\n```\n")

        # Solutions
        parts.append("## 💡 解决方案\n")

        solutions_added = False
        if rule_matches:
            for rm in rule_matches[:3]:
                if rm.solution:
                    parts.append(f"- {rm.solution}")
                    solutions_added = True

        if kb_matches:
            for kb in kb_matches[:3]:
                sol = kb.get("solution", "")
                if sol and sol not in parts[-3:]:
                    parts.append(f"- {sol}")
                    solutions_added = True

        if not solutions_added:
            if info.get("first_suppressed_mod"):
                parts.append(f"1. 检查并更新 `{info['first_suppressed_mod']}`，该 Mod 可能是级联失败的根因")
            parts.append("2. 逐个移除最近安装的 Mod 进行二分法排查")
            parts.append("3. 在 PCL2 中点击「验证游戏完整性」后重试")

        parts.append("")

        # Mod list
        if mod_names:
            parts.append(f"## 📦 已加载 Mod ({len(mod_names)} 个)\n")
            for m in mod_names:
                parts.append(f"- {m}")
            parts.append("")

        # Web search results
        web_results = la.get("web_results", "")
        if web_results:
            parts.append("## 🌐 联网搜索结果\n")
            parts.append(web_results)
            parts.append("")

        parts.append("---\n")
        parts.append("*提示：切换到「AI 分析」模式可获得更精准的诊断建议。*\n")
        parts.append("*报告由 MC Crash Analyzer 自动生成*")

        return "\n".join(parts)

    def build_error(self, message: str) -> str:
        return (
            f"# ⚠ 分析失败\n\n---\n\n{message}\n\n"
            f"常见原因：\n"
            f"1. 压缩包不包含 crash-reports 或 latest.log\n"
            f"2. 文件编码无法识别\n"
            f"3. 压缩包结构异常"
        )

    def _env_summary(self, env_info: str) -> str:
        if not env_info:
            return ""
        lines = []
        for line in env_info.split("\n")[:20]:
            stripped = line.strip()
            if not stripped:
                continue
            for kw in ("操作系统", "CPU", "内存分配", "显卡"):
                if kw in stripped:
                    lines.append(f"- {stripped}")
                    break
        if lines:
            return "### 🖥 系统环境\n\n" + "\n".join(lines) + "\n\n"
        return ""
