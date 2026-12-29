"""Sohbet modları: TAM / ÖNEMLİ / KAPALI."""
import json

import db
from conftest import VERI, eleme, mesaj


def test_secilmemis_grup_uygulamada_gorundugu_gibi_onemli_sayilir(istemci, servis):
    db.mesaj_kaydet(mesaj(sohbet_id="yeni@g.us", grup=True))
    db.mesaj_kaydet(mesaj(sohbet_id="kisi@s.whatsapp.net"))
    uygulamada = {s["sohbet_id"]: s["mod"] for s in istemci.get("/sohbetler").json()}
    assert uygulamada == {"yeni@g.us": "onemli", "kisi@s.whatsapp.net": "tam"}
    assert {k: servis.sohbet_modu(k) for k in uygulamada} == uygulamada


def test_kapali_sohbetin_mesaji_saklanmaz_ve_okunmaz(istemci, servis, model, zamanlayici):
    istemci.post("/sohbet/kapali@g.us/mod", json={"mod": "kapali"})
    m = mesaj("gizli", sohbet_id="kapali@g.us", grup=True)
    istemci.post("/mesaj", json=m)
    assert db.oku("SELECT * FROM mesajlar") == [] and zamanlayici == [] and model.istekler == []


def test_sirada_beklerken_kapatilan_sohbet_modele_gosterilmez(istemci, servis, model, zamanlayici):
    m = mesaj("gizli")
    istemci.post("/mesaj", json=m)
    istemci.post(f"/sohbet/{m['sohbet_id']}/mod", json={"mod": "kapali"})
    servis._grup[m["sohbet_id"]]["son"] = 0
    zamanlayici.pop().fn(m["sohbet_id"])
    assert model.istekler == [] and eleme(m["id"]) == {"atla": "kapali"}


def test_taslak_beklerken_kapatilan_sohbete_taslak_yazilmaz(istemci, servis, model):
    m = mesaj("geliyor musun")
    db.mesaj_kaydet(m)
    servis._sohbet[m["sohbet_id"]] = {"son": 0, "eleme": 0, "gelenler": [m], "zamanlayici": True}
    istemci.post(f"/sohbet/{m['sohbet_id']}/mod", json={"mod": "kapali"})
    servis.taslak_yap(m["sohbet_id"], "x")
    assert model.istekler == [] and db.taslaklar("bekliyor") == []


def test_kapali_liste_okunamiyorsa_hicbir_sohbet_okunmaz(servis):
    (servis.VERI / "haric.json").write_text('{"sohbetler": ["a@')
    assert servis.kapali_mi("kisi@s.whatsapp.net")


def test_terminalden_secim_listede_olmayan_kapali_sohbeti_acmaz(servis):
    import sohbet_sec
    (VERI / "haric.json").write_text(json.dumps({"sohbetler": ["gizli@g.us", "a@g.us"]}))
    (VERI / "sohbet-modlari.json").write_text(json.dumps({"b@g.us": "tam"}))
    sohbet_sec.kaydet([{"id": "a@g.us", "mod": "onemli"}, {"id": "c@g.us", "mod": "kapali"}])
    assert json.loads((VERI / "haric.json").read_text())["sohbetler"] == ["gizli@g.us", "c@g.us"]
    assert json.loads((VERI / "sohbet-modlari.json").read_text()) == {"b@g.us": "tam", "a@g.us": "onemli"}
    (VERI / "haric-onaylandi").unlink()


def test_ayni_anda_kapatilan_sohbetlerin_hepsi_kapali_kalir(istemci):
    import threading
    ids = [f"s{i}@g.us" for i in range(12)]
    isler = [threading.Thread(target=lambda j=j: istemci.post(f"/sohbet/{j}/mod", json={"mod": "kapali"})) for j in ids]
    for i in isler:
        i.start()
    for i in isler:
        i.join()
    assert set(json.loads((VERI / "haric.json").read_text())["sohbetler"]) == set(ids)


def test_yarida_kesilen_yazma_eski_dosyayi_bozmaz(monkeypatch):
    import os

    import dosya
    yol = VERI / "deneme.json"
    dosya.yaz(yol, "eski")
    monkeypatch.setattr(os, "fsync", lambda f: (_ for _ in ()).throw(OSError("disk dolu")))
    try:
        dosya.yaz(yol, "yeni")
    except OSError:
        pass
    assert yol.read_text() == "eski" and not list(VERI.glob(".deneme.json.*"))
    yol.unlink()
