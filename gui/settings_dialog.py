from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QCheckBox, QGroupBox, QFormLayout,
    QTabWidget, QWidget, QMessageBox,
)
from PySide6.QtCore import Qt

from utils.config import load_config, save_config


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setMinimumWidth(520)
        self.resize(560, 500)
        self.config = load_config()

        self._setup_ui()
        self._load_config()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        tabs = QTabWidget()

        # AI Tab
        ai_tab = QWidget()
        ai_layout = QVBoxLayout(ai_tab)

        # Provider
        provider_group = QGroupBox("AI 服务商")
        provider_form = QFormLayout()
        self.provider_combo = QComboBox()
        self.provider_combo.addItem("DeepSeek (推荐)", "deepseek")
        self.provider_combo.addItem("OpenAI / 兼容接口", "openai")
        self.provider_combo.addItem("Anthropic Claude", "anthropic")
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        provider_form.addRow("服务商:", self.provider_combo)
        provider_group.setLayout(provider_form)
        ai_layout.addWidget(provider_group)

        # DeepSeek settings
        self.deepseek_group = QGroupBox("DeepSeek 设置")
        deepseek_form = QFormLayout()
        self.deepseek_key = QLineEdit()
        self.deepseek_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.deepseek_key.setPlaceholderText("sk-...")
        deepseek_form.addRow("API Key:", self.deepseek_key)
        self.deepseek_url = QLineEdit()
        self.deepseek_url.setPlaceholderText("https://api.deepseek.com/v1")
        deepseek_form.addRow("API URL:", self.deepseek_url)
        self.deepseek_model = QComboBox()
        self.deepseek_model.addItem("deepseek-v4-pro (推荐)", "deepseek-v4-pro")
        self.deepseek_model.addItem("deepseek-v4-flash", "deepseek-v4-flash")
        self.deepseek_model.setEditable(True)
        deepseek_form.addRow("模型:", self.deepseek_model)
        self.deepseek_group.setLayout(deepseek_form)
        ai_layout.addWidget(self.deepseek_group)

        # OpenAI settings
        self.openai_group = QGroupBox("OpenAI 设置")
        openai_form = QFormLayout()
        self.openai_key = QLineEdit()
        self.openai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_key.setPlaceholderText("sk-...")
        openai_form.addRow("API Key:", self.openai_key)
        self.openai_url = QLineEdit()
        self.openai_url.setPlaceholderText("https://api.openai.com/v1")
        openai_form.addRow("API URL:", self.openai_url)
        self.openai_model = QLineEdit()
        self.openai_model.setPlaceholderText("gpt-4o")
        openai_form.addRow("模型:", self.openai_model)
        self.openai_group.setLayout(openai_form)
        ai_layout.addWidget(self.openai_group)

        # Anthropic settings
        self.anthropic_group = QGroupBox("Anthropic 设置")
        anthropic_form = QFormLayout()
        self.anthropic_key = QLineEdit()
        self.anthropic_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.anthropic_key.setPlaceholderText("sk-ant-...")
        anthropic_form.addRow("API Key:", self.anthropic_key)
        self.anthropic_model = QLineEdit()
        self.anthropic_model.setPlaceholderText("claude-sonnet-4-20250514")
        anthropic_form.addRow("模型:", self.anthropic_model)
        self.anthropic_group.setLayout(anthropic_form)
        ai_layout.addWidget(self.anthropic_group)

        # AI enable
        ai_options_layout = QHBoxLayout()
        self.enable_ai = QCheckBox("启用 AI 自动分析")
        self.enable_ai.setToolTip("开启后，分析报告将包含 AI 深度诊断结果")
        ai_options_layout.addWidget(self.enable_ai)
        ai_options_layout.addStretch()
        ai_layout.addLayout(ai_options_layout)
        ai_layout.addStretch()

        tabs.addTab(ai_tab, "🤖 AI 设置")

        # General Tab
        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)

        search_group = QGroupBox("联网搜索")
        search_layout = QVBoxLayout()
        self.enable_web = QCheckBox("启用联网搜索")
        self.enable_web.setToolTip("自动从 GitHub 等平台搜索 Mod 相关已知问题")
        search_layout.addWidget(self.enable_web)
        search_group.setLayout(search_layout)
        general_layout.addWidget(search_group)

        general_layout.addStretch()
        tabs.addTab(general_tab, "⚙ 通用")

        layout.addWidget(tabs)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        save_btn = QPushButton("💾 保存")
        save_btn.clicked.connect(self._save_config)
        save_btn.setMinimumWidth(100)
        btn_layout.addWidget(save_btn)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

    def _load_config(self):
        provider = self.config.get("ai_provider", "deepseek")
        idx = self.provider_combo.findData(provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)

        self.deepseek_key.setText(self.config.get("deepseek_api_key", ""))
        self.deepseek_url.setText(self.config.get("deepseek_base_url", "https://api.deepseek.com/v1"))
        deepseek_model = self.config.get("deepseek_model", "deepseek-v4-pro")
        model_idx = self.deepseek_model.findData(deepseek_model)
        if model_idx >= 0:
            self.deepseek_model.setCurrentIndex(model_idx)
        else:
            self.deepseek_model.setCurrentText(deepseek_model)

        self.openai_key.setText(self.config.get("openai_api_key", ""))
        self.openai_url.setText(self.config.get("openai_base_url", "https://api.openai.com/v1"))
        self.openai_model.setText(self.config.get("openai_model", "gpt-4o"))
        self.anthropic_key.setText(self.config.get("anthropic_api_key", ""))
        self.anthropic_model.setText(self.config.get("anthropic_model", "claude-sonnet-4-20250514"))
        self.enable_ai.setChecked(self.config.get("enable_ai_analysis", False))
        self.enable_web.setChecked(self.config.get("enable_web_search", True))

        self._on_provider_changed()

    def _on_provider_changed(self):
        provider = self.provider_combo.currentData()
        self.deepseek_group.setVisible(provider == "deepseek")
        self.openai_group.setVisible(provider == "openai")
        self.anthropic_group.setVisible(provider == "anthropic")

    def _save_config(self):
        self.config["ai_provider"] = self.provider_combo.currentData()
        self.config["deepseek_api_key"] = self.deepseek_key.text().strip()
        self.config["deepseek_base_url"] = self.deepseek_url.text().strip()
        self.config["deepseek_model"] = self.deepseek_model.currentData().strip()
        self.config["openai_api_key"] = self.openai_key.text().strip()
        self.config["openai_base_url"] = self.openai_url.text().strip()
        self.config["openai_model"] = self.openai_model.text().strip()
        self.config["anthropic_api_key"] = self.anthropic_key.text().strip()
        self.config["anthropic_model"] = self.anthropic_model.text().strip()
        self.config["enable_ai_analysis"] = self.enable_ai.isChecked()
        self.config["enable_web_search"] = self.enable_web.isChecked()

        save_config(self.config)
        QMessageBox.information(self, "保存成功", "设置已保存")
        self.accept()
