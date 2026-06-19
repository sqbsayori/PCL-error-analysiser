from typing import Optional

from utils.config import get_ai_config


class AIClient:
    def __init__(self):
        self.config = get_ai_config()

    def refresh_config(self):
        self.config = get_ai_config()

    def analyze(self, crash_text: str = "", pre_crash_output: str = "", hs_err_log: str = "") -> Optional[str]:
        provider = self.config.get("provider", "openai")
        if provider == "anthropic":
            return self._call_anthropic(crash_text, pre_crash_output, hs_err_log)
        return self._call_openai_compatible(crash_text, pre_crash_output, hs_err_log)

    def _call_openai_compatible(self, crash_text: str, pre_crash: str, hs_err: str) -> Optional[str]:
        api_key = self.config.get("api_key", "")
        if not api_key:
            return None
        try:
            from openai import OpenAI
        except ImportError:
            return None

        base_url = self.config.get("base_url", "https://api.openai.com/v1")
        model = self.config.get("model", "gpt-4o")
        client = OpenAI(api_key=api_key, base_url=base_url)

        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": self._user_prompt(crash_text, pre_crash, hs_err)},
                ],
                temperature=0.3,
                max_tokens=3000,
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"[AI 分析失败] {e}"

    def _call_anthropic(self, crash_text: str, pre_crash: str, hs_err: str) -> Optional[str]:
        api_key = self.config.get("api_key", "")
        if not api_key:
            return None
        try:
            import anthropic
        except ImportError:
            return None

        model = self.config.get("model", "claude-sonnet-4-20250514")
        client = anthropic.Anthropic(api_key=api_key)

        try:
            response = client.messages.create(
                model=model,
                max_tokens=3000,
                system=self._system_prompt(),
                messages=[{"role": "user", "content": self._user_prompt(crash_text, pre_crash, hs_err)}],
            )
            return response.content[0].text
        except Exception as e:
            return f"[AI 分析失败] {e}"

    def _system_prompt(self) -> str:
        return (
            "你是一个专业的 Minecraft 崩溃分析专家（PCL2 启动器）。玩家提供了完整的游戏崩溃日志文件内容。"
            "请仔细阅读所有文本，找出导致游戏崩溃（Crash）的根本原因，并提供可执行的解决方案。\n\n"
            "请按以下结构回复（使用 Markdown 格式）：\n\n"
            "## 🔍 崩溃原因分析\n"
            "- **崩溃类型**：[Mod 冲突 / 内存不足 / Mixin 注入失败 / Java 版本不匹配 / 显卡驱动问题 / 注册表级联失败 等]\n"
            "- **核心报错**：[提取最关键的那一行 Caused by 或 Exception 报错]\n"
            "- **涉事组件/Mod**：[明确指出是哪个 Mod 或系统组件引发了问题，附带文件名或 Mod ID]\n\n"
            "## 💡 解决方案\n"
            "1. [具体可执行的修复步骤]\n"
            "2. [如果涉及 Java 版本，给出明确版本号建议]\n"
            "3. [其他建议]\n\n"
            "注意：\n"
            "- 如果日志中有多个 Mod 报错，重点关注第一个异常（通常是根因），后续的 'Registry Object not present' 往往是级联失败的受害者。\n"
            "- 永远不要凭空猜测不存在的 Mod 名称。\n"
            "- 请保持回答专业、准确、通俗易懂，让不懂技术的玩家也能照着步骤修复。"
        )

    def _user_prompt(self, crash_text: str, pre_crash: str, hs_err: str) -> str:
        parts = []

        if crash_text:
            c = crash_text[:12000] if len(crash_text) > 12000 else crash_text
            parts.append(f"## 崩溃报告 (crash-report)\n\n```\n{c}\n```")

        if pre_crash:
            p = pre_crash[:6000] if len(pre_crash) > 6000 else pre_crash
            parts.append(f"## 游戏崩溃前控制台输出\n\n```\n{p}\n```")

        if hs_err:
            h = hs_err[:4000] if len(hs_err) > 4000 else hs_err
            parts.append(f"## JVM 原生崩溃日志 (hs_err_pid)\n\n```\n{h}\n```")

        parts.append("请分析以上全部日志文件，找出崩溃根本原因并给出解决方案。")
        return "\n\n".join(parts)
