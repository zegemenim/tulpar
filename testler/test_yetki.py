"""API anahtarı ve ağ denetimi."""
import os
import subprocess
import sys

import pytest
from conftest import KOK
from fastapi.testclient import TestClient

YOLLAR = [("get", "/durum"), ("get", "/taslaklar"), ("get", "/onemli"), ("get", "/ana"), ("get", "/sohbetler"), ("get", "/pano"),
          ("get", "/bildirim"), ("get", "/para"), ("get", "/hafiza"), ("get", "/terminal"), ("get", "/ekran"),
          ("post", "/mesaj"), ("post", "/konus"), ("post", "/taslak/1/gonder"), ("post", "/onay/1"), ("post", "/cihaz/komut")]


@pytest.mark.parametrize("yontem,yol", YOLLAR)
@pytest.mark.parametrize("baslik", [{}, {"x-tulpar-anahtar": "yanlis"}, {"x-tulpar-anahtar": ""}])
def test_anahtarsiz_istek_reddedilir(servis, yontem, yol, baslik):
    i = TestClient(servis.app, client=("127.0.0.1", 1))
    assert getattr(i, yontem)(yol, headers=baslik).status_code == 401


@pytest.mark.parametrize("ip,kod", [("127.0.0.1", 200), ("100.64.0.9", 200), ("192.168.1.9", 200), ("8.8.8.8", 403), ("10.0.0.5", 403)])
def test_yalniz_izinli_aglar(servis, ip, kod):
    i = TestClient(servis.app, client=(ip, 1), headers={"x-tulpar-anahtar": servis.ANAHTAR})
    assert i.get("/durum").status_code == kod


def test_her_uc_anahtar_ister(servis):
    """Yeni eklenen bir uç anahtarsız kalırsa burada yakalanır. Tek istisna herkese açık ses modeli."""
    i = TestClient(servis.app, client=("127.0.0.1", 1))
    acik = set()
    for yol, islemler in servis.app.openapi()["paths"].items():
        for yontem in islemler:
            y = i.request(yontem, yol.replace("{", "").replace("}", "") if "id}" not in yol else yol.replace("{tid}", "1").replace("{oid}", "1")
                          .replace("{gid}", "1").replace("{sid}", "1").replace("{hid}", "1").replace("{mid}", "x").replace("{kid}", "x"))
            if y.status_code not in (401,):
                acik.add((yol, y.status_code))
    assert acik == {("/uygulama/vosk-tr.zip", 404)}


def test_harf_disi_karakterli_anahtar_401_alir(servis):
    i = TestClient(servis.app, client=("127.0.0.1", 1))
    assert i.get("/durum", headers={"x-tulpar-anahtar": "şifre".encode()}).status_code == 401


def test_bos_anahtar_dosyasi_kapiyi_acmaz(tmp_path):
    """Dosya boş kaldıysa (disk dolu, yarım yazım) servis açılırken yeni anahtar üretilir."""
    yol = tmp_path / "tulpar/veri/anahtar"
    yol.parent.mkdir(parents=True)
    yol.write_text("\n")
    p = subprocess.Popen([sys.executable, "-c", "import tulpar; assert len(tulpar.ANAHTAR) > 30"], cwd=KOK / "core",
                         env={**os.environ, "HOME": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"}, stderr=subprocess.PIPE, text=True)
    _, hata = p.communicate(timeout=60)
    assert p.returncode == 0, hata
    assert len(yol.read_text()) > 30 and yol.stat().st_mode & 0o777 == 0o600
