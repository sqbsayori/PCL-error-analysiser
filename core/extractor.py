import os
import shutil
import zipfile
import tempfile
from pathlib import Path
from typing import Optional


class Extractor:
    def __init__(self, temp_base: Optional[str] = None):
        self.temp_base = temp_base or tempfile.gettempdir()
        self._extracted_path: Optional[Path] = None

    @property
    def extracted_path(self) -> Optional[Path]:
        return self._extracted_path

    def extract(self, archive_path: str) -> Path:
        archive = Path(archive_path)
        if not archive.exists():
            raise FileNotFoundError(f"文件不存在: {archive_path}")

        suffix = archive.suffix.lower()
        dest = Path(self.temp_base) / "mc-analyzer" / archive.stem
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        dest.mkdir(parents=True, exist_ok=True)

        if suffix in (".zip",):
            self._extract_zip(archive, dest)
        else:
            raise ValueError(f"不支持的压缩格式: {suffix}，仅支持 .zip")

        self._extracted_path = dest
        return dest

    def _extract_zip(self, archive: Path, dest: Path):
        with zipfile.ZipFile(archive, "r") as zf:
            zf.extractall(dest)

    def cleanup(self):
        if self._extracted_path and self._extracted_path.exists():
            shutil.rmtree(self._extracted_path, ignore_errors=True)
        self._extracted_path = None
