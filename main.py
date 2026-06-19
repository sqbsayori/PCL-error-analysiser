import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont

from gui.main_window import MainWindow
from utils.config import ensure_dirs


def main():
    ensure_dirs()

    app = QApplication(sys.argv)
    app.setApplicationName("MC Crash Analyzer")
    app.setOrganizationName("mc-crash-analyzer")

    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
