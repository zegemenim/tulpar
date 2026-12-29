"""Onaysız hiçbir şey gönderilmez; onaylanan taslak doğru sohbete, bir kez gider."""
import json
import threading

import db
from conftest import bekle_kadar, eleme, mesaj

SECENEK = [{"etiket": "Gelirim", "mesajlar": [{"yanit_id": None, "metin": "gelirim"}, {"yanit_id": None, "metin": "8'de oradayım"}]},
           {"etiket": "Gelemem", "mesajlar": [{"yanit_id": None, "metin": "gelemem"}]}]


def taslak(secenekler=SECENEK, sohbet="kisi@s.whatsapp.net"):
    return db.taslak_ekle(sohbet, "Uydurma Kişi", [], "özet", secenekler, [])


def test_mesaj_gelince_taslak_hazirlanir_ama_gonderilmez(istemci, servis, model, zamanlayici, kopru):
    def cevap(sistem, kullanici):
        if "CEVAPLANACAK" in kullanici:
            return {"ozet": "davet", "secenekler": SECENEK}
        if "Kişi adı" in kullanici:
            return {"iliski": "arkadas"}
        return {"onem": "dusuk", "tur": "soru", "aksiyon": "cevap_taslagi", "cevap_ihtimali": 9, "ozet": "davet"}
    model.cevap = cevap
    m = mesaj("akşam geliyor musun")
    assert istemci.post("/mesaj", json=m).json() == {"tamam": True}
    servis._grup[m["sohbet_id"]]["son"] = 0
    zamanlayici.pop().fn(m["sohbet_id"])
    servis._sohbet[m["sohbet_id"]]["son"] = 0
    is_ = zamanlayici.pop()
    is_.fn(*is_.args)
    (t,) = db.taslaklar("bekliyor")
    assert [s["etiket"] for s in t["mesajlar"]] == ["Gelirim", "Gelemem"]
    assert kopru == []


def test_onaylanan_secenek_sirayla_gider(istemci, kopru):
    tid = taslak()
    assert istemci.post(f"/taslak/{tid}/gonder", json={"secenek": 0}).status_code == 200
    assert [g["metin"] for g in kopru] == ["gelirim", "8'de oradayım"]
    assert {g["sohbet_id"] for g in kopru} == {"kisi@s.whatsapp.net"}
    assert [t["id"] for t in db.taslaklar("gonderildi")] == [tid]


def test_gonderilmis_reddedilmis_veya_olmayan_taslak_gitmez(istemci, kopru):
    a, b = taslak(), taslak()
    istemci.post(f"/taslak/{a}/gonder", json={"secenek": 1})
    istemci.post(f"/taslak/{b}/reddet", json={})
    kopru.clear()
    for tid in (a, b, 99999):
        assert istemci.post(f"/taslak/{tid}/gonder", json={}).status_code == 404
    assert kopru == []


def test_doldurulmamis_bosluk_gitmez(istemci, kopru):
    tid = taslak([{"etiket": "Var", "mesajlar": [{"yanit_id": None, "metin": "var: [hangisi]"}]}])
    assert istemci.post(f"/taslak/{tid}/gonder", json={}).status_code == 400
    assert kopru == [] and len(db.taslaklar("bekliyor")) == 1


def test_supheli_mesaja_taslak_hazirlanmaz(istemci, servis, model, zamanlayici, kopru):
    model.cevap = {"onem": "yok", "tur": "soru", "aksiyon": "cevap_taslagi", "cevap_ihtimali": 10, "ozet": "borç istiyor"}
    m = mesaj("acil 2000 TL lazım, yarın geri veririm")
    istemci.post("/mesaj", json=m)
    bekle_kadar(lambda: eleme(m["id"]) and db.oku("SELECT 1 FROM onaylar WHERE tur='uyari'") and servis._sohbet[m["sohbet_id"]]["eleme"] == 0)
    assert zamanlayici == [] and db.taslaklar("bekliyor") == [] and kopru == []


def test_tepki_de_onay_bekler(istemci, kopru):
    m = mesaj("fotoğraflar çıktı")
    db.mesaj_kaydet(m)
    tid = istemci.post(f"/mesaj/{m['id']}/tepki", json={"emoji": "👍"}).json()["taslak"]
    assert kopru == []
    istemci.post(f"/taslak/{tid}/gonder", json={})
    assert kopru[0]["tepki"] == "👍" and kopru[0]["alinti"]["id"] == m["id"]


def test_sahibi_kendisi_yazinca_bekleyen_taslak_kalkar(istemci, kopru):
    taslak()
    istemci.post("/mesaj", json=mesaj("ben yazdım", benden=True))
    assert db.taslaklar("bekliyor") == [] and kopru == []


def test_kapali_sohbete_tepki_acilmaz(istemci):
    m = mesaj("selam")
    db.mesaj_kaydet(m)
    istemci.post(f"/sohbet/{m['sohbet_id']}/mod", json={"mod": "kapali"})
    assert istemci.post(f"/mesaj/{m['id']}/tepki", json={"emoji": "👍"}).status_code == 403


def test_onay_karari_gorev_acar_ama_mesaj_gondermez(istemci, kopru):
    import uygulama
    oid = uygulama.onay_ekle("takvim", "Takvime ekle: Toplantı", "x", mesaj(), {"tarih": "2030-05-06", "saat": "18:00"})
    istemci.post(f"/onay/{oid}", json={"karar": "onay"})
    assert [(g["metin"], g["zaman"]) for g in istemci.get("/gorevler").json()] == [("Toplantı", "2030-05-06 18:00")]
    assert kopru == []


def test_cift_dokunus_mesaji_iki_kez_gondermez(istemci, servis, monkeypatch):
    tid, giden, devam = taslak(), [], threading.Event()

    def yavas(istek, timeout=None):
        giden.append(json.loads(istek.data)["metin"])
        devam.wait(5)
    monkeypatch.setattr(servis.urllib.request, "urlopen", yavas)
    ilk = threading.Thread(target=lambda: istemci.post(f"/taslak/{tid}/gonder", json={"secenek": 1}))
    ilk.start()
    bekle_kadar(lambda: giden)
    ikinci = {}
    t = threading.Thread(target=lambda: ikinci.update(kod=istemci.post(f"/taslak/{tid}/gonder", json={"secenek": 1}).status_code))
    t.start()
    t.join(1)
    devam.set()
    ilk.join(5)
    t.join(5)
    assert giden == ["gelemem"] and ikinci["kod"] == 409


def test_olmayan_secenek_baska_secenegi_gondermez(istemci, kopru):
    tid = taslak()
    for sira in (-1, 2, "0"):
        assert istemci.post(f"/taslak/{tid}/gonder", json={"secenek": sira}).status_code == 400
    assert kopru == [] and len(db.taslaklar("bekliyor")) == 1


def _kopru_hatasi(servis, monkeypatch, kacinci, hata):
    say = []

    def ac(istek, timeout=None):
        say.append(1)
        if len(say) == kacinci:
            raise hata
    monkeypatch.setattr(servis.urllib.request, "urlopen", ac)


def test_kopru_kapaliyken_onaylanan_taslak_kaybolmaz(istemci, servis, monkeypatch):
    from urllib.error import HTTPError, URLError
    tid = taslak()
    for hata in (URLError(ConnectionRefusedError()), HTTPError("u", 500, "x", {}, None)):
        _kopru_hatasi(servis, monkeypatch, 1, hata)
        assert istemci.post(f"/taslak/{tid}/gonder", json={}).status_code == 502
        assert [t["id"] for t in db.taslaklar("bekliyor")] == [tid]


def test_gitmis_olabilecek_taslak_yeniden_gonderilebilir_gorunmez(istemci, servis, monkeypatch):
    from urllib.error import URLError
    for kacinci, hata in ((2, URLError(ConnectionRefusedError())), (1, TimeoutError())):
        tid = taslak()
        _kopru_hatasi(servis, monkeypatch, kacinci, hata)
        assert istemci.post(f"/taslak/{tid}/gonder", json={}).status_code == 502
        assert db.taslaklar("bekliyor") == []


def test_modelin_tuhaf_cevabi_sohbeti_taslaksiz_birakmaz(servis, model):
    m = mesaj("selam")
    db.mesaj_kaydet(m)
    model.cevap = {"onem": "dusuk", "aksiyon": "yok", "ozet": 5, "tepki": ["x"]}
    servis._sohbet[m["sohbet_id"]] = {"son": 0, "eleme": 1, "gelenler": [], "zamanlayici": False}
    servis.ele(m)
    assert servis._sohbet[m["sohbet_id"]]["eleme"] == 0


def test_gonderim_surerken_reddetmek_tamam_demez(istemci, servis):
    tid = taslak()
    servis._gonderiliyor.add(tid)
    try:
        assert istemci.post(f"/taslak/{tid}/reddet", json={}).status_code == 409
    finally:
        servis._gonderiliyor.discard(tid)
