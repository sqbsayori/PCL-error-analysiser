from PySide6.QtWidgets import QTextBrowser


class ReportView(QTextBrowser):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOpenExternalLinks(True)
        self.setPlaceholderText("分析结果将显示在这里...")
        self.setStyleSheet("""
            QTextBrowser {
                background-color: #1e1e1e;
                border: 1px solid #444;
                border-radius: 6px;
                padding: 12px;
                font-size: 13px;
            }
        """)

    def display_report(self, markdown_text: str):
        try:
            import markdown
            html_body = markdown.markdown(
                markdown_text,
                extensions=["fenced_code", "tables", "codehilite"],
            )
        except ImportError:
            html_body = markdown_text.replace("\n", "<br>")

        html = f"""
        <html>
        <head>
        <style>
            body {{
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 14px;
                color: #e0e0e0;
                background-color: #1e1e1e;
                line-height: 1.7;
            }}
            h1 {{ color: #4a9eff; font-size: 20px; border-bottom: 2px solid #4a9eff; padding-bottom: 8px; }}
            h2 {{ color: #c586c0; font-size: 17px; margin-top: 20px; }}
            h3 {{ color: #9cdcfe; font-size: 15px; }}
            table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
            th, td {{ border: 1px solid #444; padding: 8px 12px; text-align: left; }}
            th {{ background-color: #333; color: #4a9eff; }}
            td {{ background-color: #252525; }}
            code {{ background-color: #333; color: #ce9178; padding: 2px 6px; border-radius: 3px; font-family: "Consolas", monospace; }}
            pre {{ background-color: #252525; border: 1px solid #444; border-radius: 6px; padding: 12px; overflow-x: auto; }}
            pre code {{ background-color: transparent; padding: 0; }}
            strong {{ color: #dcdcaa; }}
            a {{ color: #4a9eff; }}
            hr {{ border: none; border-top: 1px solid #444; margin: 16px 0; }}
            blockquote {{ border-left: 3px solid #4a9eff; padding-left: 12px; color: #aaa; margin: 10px 0; }}
        </style>
        </head>
        <body>
        {html_body}
        </body>
        </html>
        """
        self.setHtml(html)
