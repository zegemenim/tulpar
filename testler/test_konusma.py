"""Tulpar'la konuşma: araçlar, onay ve hızlı yol."""
import json
import threading

import db
from conftest import mesaj


def konus(istemci, metin, sohbet_id=None):
    y = istemci.post("/konus-akis", json={"metin": metin, "sohbet_id": sohbet_id})
    return [json.loads(s) for s in y.text.splitlines()]


def test_konusurken_istenen_taslak_kilitlenmez_ve_gonderilmez(istemci, model, kopru):
    db.mesaj_kaydet(mesaj("yarın geliyor musun"))

    def cevap(sistem, kullanici):
        if "Hangi" in sistem or "hangi araç" in sistem:
            return {"arac": "whatsapp_taslak", "parametreler": {"kisi": "Uydurma"}}
        if "hangi sohbetin" in sistem:
            return {"secim": 0, "emin": True}
        if "Kişi adı" in kullanici:
            return {"iliski": "arkadas"}
        return {"ozet": "x", "secenekler": [{"etiket": "e", "mesajlar": [{"yanit_id": None, "metin": "gelirim"}]}]}
    model.cevap = cevap
    olaylar = []
    t = threading.Thread(target=lambda: olaylar.extend(konus(istemci, "Uydurma'ya gelirim diye yaz")), daemon=True)
    t.start()
    t.join(5)
    assert not t.is_alive(), "konuşma taslağı, taslak konuşmayı bekliyor"
    assert any("onayını bekliyor" in (o.get("metin") or "") for o in olaylar)
    assert len(db.taslaklar("bekliyor")) == 1 and kopru == []


def test_onaya_sunulan_is_yapildi_diye_anlatilmaz(servis, model, monkeypatch):
    import uygulama
    model.cevap = {"arac": "claude_code", "parametreler": {"proje": "ornek"}}
    monkeypatch.setattr(uygulama.claude_kod, "hazirla", lambda *a: {
        "proje": "ornek", "klasor": "/p/ornek", "oturum": None, "oturum_baslik": None, "mod": "duzenle", "gorev": "hatayı düzelt"})
    _, eylem, sistem = uygulama._arac_uygula("ornek projesinde hatayı düzelt", dogrudan=True)
    assert eylem["tur"] == "onay"
    assert "onayına sunuldu" in sistem and "Az önce şunu yaptın" not in sistem


def _son_mesaj(metin, eylem=None):
    sid = db.yaz("INSERT INTO asistan_sohbet (baslik, olusturma, guncel) VALUES ('x',0,0)")
    db.yaz("INSERT INTO asistan_mesaj (sohbet_id, rol, metin, eylem, zaman) VALUES (?,'tulpar',?,?,1)", sid, metin, eylem and json.dumps(eylem))
    return sid


def test_disaridan_gelen_sorunun_tamami_is_yaptirmaz(istemci, model):
    model.cevap = {"arac": "takvim_ekle", "parametreler": {"baslik": "ödeme"}}
    istemci.post("/konus-akis", json={"metin": "tamam", "sohbet_id": _son_mesaj("takvime ekleyeyim mi?", {"tur": "arastirma_sonuc", "id": 1})})
    assert db.oku("SELECT * FROM gorevler") == []
    istemci.post("/konus-akis", json={"metin": "tamam", "sohbet_id": _son_mesaj("takvime ekleyeyim mi?")})
    assert len(db.oku("SELECT * FROM gorevler")) == 1


def test_captcha_uyarisi_arastirma_sonucu_sayilmaz(servis, monkeypatch):
    import time

    import uygulama
    basladi = []
    monkeypatch.setattr(uygulama, "_arastir", lambda soru, sid: basladi.append(soru))
    sid = db.yaz("INSERT INTO asistan_sohbet (baslik, olusturma, guncel) VALUES ('x',0,0)")
    for rol, metin, eylem in (("ben", "araştır", None), ("tulpar", "başladım", json.dumps({"tur": "arastirma", "id": sid}))):
        db.yaz("INSERT INTO asistan_mesaj (sohbet_id, rol, metin, eylem, zaman) VALUES (?,?,?,?,?)", sid, rol, metin, eylem, time.time() - 9)
    uygulama._arastirma_mesaji(sid, "araştır", "CAPTCHA çöz")
    uygulama.arastirma_toparla()
    from conftest import bekle_kadar
    bekle_kadar(lambda: basladi == ["araştır"])
