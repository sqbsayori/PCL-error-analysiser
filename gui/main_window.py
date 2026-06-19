from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QTextBrowser, QFileDialog,
    QMessageBox, QFrame, QSplitter, QComboBox,
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QIcon

from core.analyzer import Analyzer, AnalysisResult
from gui.settings_dialog import SettingsDialog
from utils.config import load_config


class AnalysisWorker(QThread):
    progress = Signal(str, int)
    finished = Signal(object)
    error = Signal(str)

    def __init__(self, archive_path: str, use_ai: bool = True):
        super().__init__()
        self.archive_path = archive_path
        self.use_ai = use_ai

    def run(self):
        try:
            analyzer = Analyzer(progress_callback=lambda msg, pct: self.progress.emit(msg, pct))
            result = analyzer.analyze(self.archive_path, self.use_ai)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class DropFrame(QFrame):
    file_dropped = Signal(str)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setMinimumHeight(120)
        self.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Sunken)
        self.setStyleSheet("""
            DropFrame {
                border: 3px dashed #888;
                border-radius: 12px;
                background-color: #2b2b2b;
            }
            DropFrame:hover {
                border-color: #4a9eff;
                background-color: #333333;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.icon_label = QLabel("📂")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 36px; border: none;")

        self.text_label = QLabel("拖拽崩溃报告压缩包到此处")
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text_label.setStyleSheet("font-size: 14px; color: #ccc; border: none;")

        self.sub_label = QLabel("或点击下方按钮选择文件 (.zip)")
        self.sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub_label.setStyleSheet("font-size: 11px; color: #888; border: none;")

        layout.addWidget(self.icon_label)
        layout.addWidget(self.text_label)
        layout.addWidget(self.sub_label)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet(self.styleSheet().replace("#888", "#4a9eff").replace("#2b2b2b", "#333333"))

    def dragLeaveEvent(self, event):
        self.setStyleSheet(self.styleSheet().replace("#4a9eff", "#888").replace("#333333", "#2b2b2b"))

    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet(self.styleSheet().replace("#4a9eff", "#888").replace("#333333", "#2b2b2b"))
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path.endswith(".zip"):
                self.file_dropped.emit(path)
            else:
                self.text_label.setText("⚠ 请拖入 .zip 格式的压缩包")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MC Crash Analyzer - Minecraft 崩溃分析工具")
        self.setMinimumSize(900, 700)
        self.resize(1000, 750)

        self._current_result: AnalysisResult | None = None
        self._worker: AnalysisWorker | None = None

        self._setup_ui()
        self._apply_theme()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 12, 16, 12)
        main_layout.setSpacing(10)

        # Title bar
        title_layout = QHBoxLayout()
        title = QLabel("🎮 MC Crash Analyzer")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #4a9eff;")
        title_layout.addWidget(title)
        title_layout.addStretch()

        self.mode_combo = QComboBox()
        self.mode_combo.setFixedWidth(140)
        self.mode_combo.addItem("🤖 AI 分析", "ai")
        self.mode_combo.addItem("🔍 本地规则", "local")
        self.mode_combo.setToolTip("选择分析模式：AI 深度诊断 / 本地规则快速匹配")
        title_layout.addWidget(self.mode_combo)

        self.settings_btn = QPushButton("⚙ 设置")
        self.settings_btn.setFixedWidth(90)
        self.settings_btn.clicked.connect(self._open_settings)
        title_layout.addWidget(self.settings_btn)

        main_layout.addLayout(title_layout)

        # Drop frame
        self.drop_frame = DropFrame()
        self.drop_frame.file_dropped.connect(self._start_analysis)
        main_layout.addWidget(self.drop_frame)

        # Button row
        btn_layout = QHBoxLayout()
        self.select_btn = QPushButton("📁 选择文件")
        self.select_btn.clicked.connect(self._select_file)
        self.select_btn.setMinimumHeight(36)
        btn_layout.addWidget(self.select_btn)

        self.clear_btn = QPushButton("🗑 清除结果")
        self.clear_btn.clicked.connect(self._clear_results)
        self.clear_btn.setMinimumHeight(36)
        self.clear_btn.setEnabled(False)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addStretch()
        main_layout.addLayout(btn_layout)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #888; font-size: 12px;")
        main_layout.addWidget(self.status_label)

        # Report view
        self.report_view = QTextBrowser()
        self.report_view.setOpenExternalLinks(True)
        self.report_view.setPlaceholderText("分析结果将显示在这里...")
        self.report_view.setStyleSheet("""
            QTextBrowser {
                background-color: #1e1e1e;
                border: 1px solid #444;
                border-radius: 6px;
                padding: 12px;
                font-size: 13px;
            }
        """)
        main_layout.addWidget(self.report_view, stretch=1)

    def _apply_theme(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a1a;
            }
            QWidget {
                background-color: #1a1a1a;
                color: #e0e0e0;
            }
            QPushButton {
                background-color: #333;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 13px;
                color: #e0e0e0;
            }
            QPushButton:hover {
                background-color: #444;
                border-color: #4a9eff;
            }
            QPushButton:disabled {
                background-color: #252525;
                color: #666;
            }
            QProgressBar {
                border: 1px solid #444;
                border-radius: 4px;
                text-align: center;
                background-color: #2b2b2b;
                color: #e0e0e0;
            }
            QProgressBar::chunk {
                background-color: #4a9eff;
                border-radius: 3px;
            }
            QLabel {
                background-color: transparent;
            }
            QTextBrowser {
                background-color: #1e1e1e;
            }
            QComboBox {
                background-color: #333;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 4px 10px;
                color: #e0e0e0;
            }
            QComboBox:hover {
                border-color: #4a9eff;
            }
            QComboBox QAbstractItemView {
                background-color: #333;
                color: #e0e0e0;
                selection-background-color: #444;
            }
        """)

    def _select_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择崩溃报告压缩包", "", "ZIP 压缩包 (*.zip);;所有文件 (*)"
        )
        if path:
            self._start_analysis(path)

    def _start_analysis(self, archive_path: str):
        self._clear_results()
        self.drop_frame.text_label.setText(f"📦 {archive_path.split('/')[-1].split(chr(92))[-1]}")
        self.drop_frame.setEnabled(False)
        self.select_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("正在分析...")

        use_ai = self.mode_combo.currentData() == "ai"
        self._worker = AnalysisWorker(archive_path, use_ai)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_progress(self, message: str, percent: int):
        self.status_label.setText(message)
        self.progress_bar.setValue(percent)

    def _on_finished(self, result: AnalysisResult):
        self._current_result = result
        self.progress_bar.setValue(100)
        self.progress_bar.setVisible(False)
        self.status_label.setText("分析完成 ✓")
        self.drop_frame.setEnabled(True)
        self.select_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)

        html = self._render_markdown_to_html(result.final_report)
        self.report_view.setHtml(html)

    def _on_error(self, error_msg: str):
        self.progress_bar.setVisible(False)
        self.status_label.setText(f"分析失败: {error_msg}")
        self.drop_frame.setEnabled(True)
        self.select_btn.setEnabled(True)
        QMessageBox.critical(self, "分析失败", f"发生错误:\n{error_msg}")

    def _clear_results(self):
        self._current_result = None
        self.report_view.clear()
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("")
        self.clear_btn.setEnabled(False)
        self.drop_frame.text_label.setText("拖拽崩溃报告压缩包到此处")
        self.drop_frame.setEnabled(True)
        self.select_btn.setEnabled(True)

    def _open_settings(self):
        dialog = SettingsDialog(self)
        dialog.exec()

    def _render_markdown_to_html(self, md_text: str) -> str:
        try:
            import markdown
            html_body = markdown.markdown(
                md_text,
                extensions=["fenced_code", "tables", "codehilite"],
            )
        except ImportError:
            html_body = md_text.replace("\n", "<br>")

        return f"""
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
            ul, ol {{ padding-left: 24px; }}
            li {{ margin: 4px 0; }}
        </style>
        </head>
        <body>
        {html_body}
        </body>
        </html>
        """
