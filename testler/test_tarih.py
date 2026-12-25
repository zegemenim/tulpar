"""Tarih/saat: modelin verdiği değerler denetlenir, bugünün tarihi doğru biçimde verilir."""
import datetime

import db
import pytest
import uygulama
from conftest import mesaj


def test_bugun_bicimi(servis, monkeypatch):
    class Sabit(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2030, 5, 6, 9, 7)
    monkeypatch.setattr(servis, "datetime", Sabit)
    assert servis.bugun() == "2030-05-06 Pazartesi 09:07"


@pytest.mark.parametrize("tarih,saat,beklenen", [
    ("2030-05-06", "18:00", {"tarih": "2030-05-06", "saat": "18:00"}),
    ("2030-05-06", "9.05", {"tarih": "2030-05-06", "saat": "09:05"}),
    ("null", "null", {"tarih": None, "saat": None}),
    (None, None, {"tarih": None, "saat": None}),
    ("2030-02-30", "25:00", {"tarih": None, "saat": None}),
    ("yarın", "akşam", {"tarih": None, "saat": None}),
])
def test_takvim_karti_yalniz_gercek_tarih_tasir(istemci, tarih, saat, beklenen):
    uygulama.elemeden_onay(mesaj("toplantı"), {"aksiyon": "takvim", "onem": "yuksek", "ozet": "Toplantı", "tarih": tarih, "saat": saat})
    (o,) = istemci.get("/onaylar").json()
    assert o["veri"] == beklenen


def test_tarihi_olmayan_kart_onaylaninca_gorev_zamansiz_olur(istemci):
    uygulama.elemeden_onay(mesaj("toplantı"), {"aksiyon": "takvim", "onem": "yuksek", "ozet": "Toplantı", "tarih": "null", "saat": "null"})
    (o,) = istemci.get("/onaylar").json()
    istemci.post(f"/onay/{o['id']}", json={"karar": "onay"})
    assert db.oku("SELECT metin, zaman FROM gorevler") == [{"metin": "Toplantı", "zaman": None}]


@pytest.mark.parametrize("p,zaman", [
    ({"baslik": "Dişçi", "tarih": "2030-05-06", "saat": "15:00"}, "2030-05-06 15:00"),
    ({"baslik": "Dişçi", "tarih": "null", "saat": "null"}, None),
    ({"metin": "Su al", "zaman": "null"}, None),
    ({"metin": "Su al", "zaman": "2030-05-06 10:00"}, "2030-05-06 10:00"),
])
def test_konusmadan_eklenen_gorevin_zamani(servis, model, p, zaman):
    model.cevap = {"arac": "takvim_ekle", "parametreler": p}
    uygulama._arac_uygula("görev ekle", dogrudan=True)
    assert db.oku("SELECT zaman FROM gorevler")[0]["zaman"] == zaman


def test_ayni_etkinlik_guncellenir_yenisi_acilmaz(istemci, model):
    s = {"aksiyon": "takvim", "onem": "yuksek", "ozet": "Toplantı", "tarih": "2030-05-06", "saat": "18:00"}
    uygulama.elemeden_onay(mesaj("toplantı 18:00"), s)
    model.cevap = {"ayni": 0, "baslik": "Toplantı", "tarih": "2030-05-06", "saat": "19:00"}
    uygulama.elemeden_onay(mesaj("19:00'a alındı"), {**s, "saat": "19:00"})
    (o,) = istemci.get("/onaylar").json()
    assert o["veri"]["saat"] == "19:00"
