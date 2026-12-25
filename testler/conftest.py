"""Ortak test düzeni. Gerçek model, WhatsApp, ağ ve kişisel veri kullanılmaz:

- HOME, core/ modülleri yüklenmeden ÖNCE boş bir geçici klasöre çevrilir; gerçek ~/tulpar/veri'ye hiç dokunulmaz.
- Dışarı bağlantı ve sistem komutu (systemctl vb.) çalıştırmak testi düşürür.
- Model yerine `model` düzeneği, zamanlayıcı yerine `zamanlayici` düzeneği kullanılır (beklemeden ilerletilir).
"""
import atexit
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import syslog
import tempfile
import threading
import time

import pytest

KOK = pathlib.Path(__file__).resolve().parent.parent
EV = pathlib.Path(tempfile.mkdtemp(prefix="tulpar-test-"))
atexit.register(shutil.rmtree, EV, ignore_errors=True)
os.environ["HOME"] = str(EV)
VERI = EV / "tulpar/veri"
VERI.mkdir(parents=True)
(VERI / "sahip.json").write_text(json.dumps({"ad": "Deniz", "tam_ad": "Deniz Örnek", "adlar": ["deniz"]}))
sys.path.insert(0, str(KOK / "core"))
syslog.syslog = lambda *a: None  # test satırları makinenin günlüğüne karışmasın

_gercek_baglan = socket.socket.connect
izinli_portlar = set()  # sadece testin kendi açtığı yerel portlar


def _baglan(self, adres):
    if isinstance(adres, tuple) and adres[0] == "127.0.0.1" and adres[1] in izinli_portlar:
        return _gercek_baglan(self, adres)
    raise AssertionError(f"test dışarı bağlanmaya çalıştı: {adres}")


socket.socket.connect = _baglan


def bekle_kadar(kosul, sn=5):
    """Arka plan iş parçacığı bitene kadar kısa kısa bekler."""
    bitis = time.time() + sn
    while time.time() < bitis:
        if kosul():
            return
        time.sleep(0.01)
    raise AssertionError("beklenen durum oluşmadı")


@pytest.fixture(autouse=True)
def _komut_yasak(monkeypatch):
    def yasak(*a, **k):
        raise AssertionError(f"test sistem komutu çalıştırdı: {a}")
    monkeypatch.setattr(subprocess, "run", yasak)


class Model:
    """Sahte model: `cevap` sabit değer ya da (sistem, kullanici) alan fonksiyon olabilir."""

    def __init__(self):
        self.cevap = {"onem": "dusuk", "aksiyon": "yok", "tur": "sohbet", "ozet": "özet"}
        self.istekler = []

    def sor(self, model, sistem, kullanici, *a, **k):
        self.istekler.append(kullanici)
        c = self.cevap(sistem, kullanici) if callable(self.cevap) else self.cevap
        if isinstance(c, Exception):
            raise c
        return dict(c) if isinstance(c, dict) else c


@pytest.fixture
def model(monkeypatch):
    import llm
    m = Model()
    monkeypatch.setattr(llm, "sor", m.sor)
    monkeypatch.setattr(llm, "akis", lambda *a, **k: iter(["Tamam."]))
    return m


@pytest.fixture
def zamanlayici(monkeypatch):
    """threading.Timer yerine: kurulan işler listede durur, test istediğinde çalıştırır."""
    class Sahte:
        isler = []

        def __init__(self, sure, fn, args=(), kwargs=None):
            self.sure, self.fn, self.args = sure, fn, args

        def start(self):
            Sahte.isler.append(self)

    Sahte.isler = []
    monkeypatch.setattr(threading, "Timer", Sahte)
    return Sahte.isler


@pytest.fixture
def servis(model, zamanlayici, monkeypatch):
    """Ana servis; her testte boş hafıza ve boş kuyrukla."""
    import benzer
    import db
    import tulpar
    for t in ("mesajlar", "taslaklar", "onaylar", "gorevler", "kisiler", "geri_bildirim", "asistan_sohbet", "asistan_mesaj", "hafiza"):
        db.yaz(f"DELETE FROM {t}")
    for f in ("haric.json", "sohbet-modlari.json", "ayarlar.json"):
        (VERI / f).unlink(missing_ok=True)
    tulpar._sohbet.clear()
    tulpar._grup.clear()
    benzer._onbellek.update(zaman=0.0, ciftler=[])
    monkeypatch.setattr(tulpar.time, "sleep", _kisa_uyku)
    yield tulpar
    bekle_kadar(tulpar.kuyruk.hizli.empty)


_uyku = time.sleep


def _kisa_uyku(sn):
    _uyku(min(sn, 0.01))


@pytest.fixture
def istemci(servis):
    from fastapi.testclient import TestClient
    return TestClient(servis.app, client=("127.0.0.1", 50000), headers={"x-tulpar-anahtar": servis.ANAHTAR})


@pytest.fixture
def kopru(servis, monkeypatch):
    """Sahte WhatsApp köprüsü: gönderilmek istenen her şey listeye düşer, hiçbir yere gitmez."""
    giden = []

    def ac(istek, timeout=None):
        assert istek.full_url == servis.KOPRU + "/gonder"
        giden.append(json.loads(istek.data))
    monkeypatch.setattr(servis.urllib.request, "urlopen", ac)
    return giden


_no = iter(range(1, 10**9))


def mesaj(metin="selam", **k):
    n = next(_no)
    return {"id": f"M{n}", "sohbet_id": "kisi@s.whatsapp.net", "sohbet_adi": "Uydurma Kişi", "gonderen_adi": "Uydurma Kişi",
            "gonderen_id": "kisi@s.whatsapp.net", "grup": False, "benden": False, "zaman": time.time(), "metin": metin, **k}


def eleme(mid):
    import db
    r = db.oku("SELECT eleme FROM mesajlar WHERE id=?", mid)
    return json.loads(r[0]["eleme"]) if r and r[0]["eleme"] else None
