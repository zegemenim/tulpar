"""core/ içindeki modelsiz deneme betikleri de aynı komutla çalışsın (her biri kendi boş HOME'unda)."""
import os
import subprocess
import sys

import pytest
from conftest import KOK


@pytest.mark.parametrize("ad", ["test_kurallar", "test_bildirim", "test_para", "test_claude_kod"])
def test_betik(ad, tmp_path):
    (tmp_path / "tulpar/veri").mkdir(parents=True)
    p = subprocess.Popen([sys.executable, f"{ad}.py"], cwd=KOK / "core", env={**os.environ, "HOME": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"},
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    cikti, _ = p.communicate(timeout=60)
    assert p.returncode == 0, cikti
    assert cikti.rstrip().endswith(("tamam", "hata: 0")), cikti
