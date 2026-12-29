"""Taslak denetimi: uydurma saat, yer tutucu, uygunsuz hitap (model sahte)."""
import benzer
import db
import pytest
import taslak
from conftest import eleme, mesaj


@pytest.mark.parametrize("cevap,baglam,uydurma", [
    ("5'te oradayım", "akşam geliyor musun", ["5'te"]),
    ("9'da gelirim", "akşam geliyor musun", ["9'da"]),
    ("5’te oradayım", "akşam geliyor musun", ["5’te"]),
    ("19:30 uygun", "akşam geliyor musun", ["19:30"]),
    ("5'te oradayım", "saat 5 gibi geliyor musun", []),
    ("5'te oradayım", "17:00'de geliyor musun", []),
    ("19:30 uygun", "19:30 olur mu", []),
    ("tamam geliyorum", "geliyor musun", []),
])
def test_konusmada_gecmeyen_saat_yakalanir(cevap, baglam, uydurma):
    assert benzer.uydurma_var([cevap], baglam) == uydurma


def _secenek(metin):
    return {"ozet": "x", "secenekler": [{"etiket": "e", "mesajlar": [{"yanit_id": "uydurma-id", "metin": metin}]}]}


def test_uydurma_saatli_taslak_bir_kez_daha_yazdirilir(servis, model):
    m = mesaj("akşam geliyor musun")
    db.mesaj_kaydet(m)
    db.kisi_kaydet(m["sohbet_id"], ad="Uydurma Kişi", iliski="arkadas")
    cevaplar = iter([_secenek("5'te oradayım"), _secenek("gelirim")])
    model.cevap = lambda s, k: next(cevaplar)
    taslak.hazirla(servis.kuyruk, m["sohbet_id"], "x", [m])
    (t,) = db.taslaklar()
    assert t["mesajlar"][0]["mesajlar"] == [{"yanit_id": None, "metin": "gelirim"}]  # var olmayan alıntı da kaldırılır


def test_gonderilemeyecek_yer_tutucu_secenek_olmaz(servis, model):
    m = mesaj("selam")
    db.mesaj_kaydet(m)
    db.kisi_kaydet(m["sohbet_id"], iliski="arkadas")
    model.cevap = _secenek("[çıkartma]")
    assert taslak.hazirla(servis.kuyruk, m["sohbet_id"], "x", [m]) is None
    assert db.taslaklar() == []  # gönderilemeyecek boş kart da açılmaz


def test_hocaya_samimi_hitap_uyarilir():
    assert taslak.uslup_kontrol({"iliski": "hoca"}, [{"metin": "tamam kanka"}])
    assert not taslak.uslup_kontrol({"iliski": "arkadas"}, [{"metin": "tamam kanka"}])


def _hazir(servis, m, eleme=1):
    servis._sohbet[m["sohbet_id"]] = {"son": 0, "eleme": eleme, "gelenler": [], "zamanlayici": False}
    db.mesaj_kaydet(m)


def test_model_cevap_veremezse_bos_kart_acilmaz_bir_kez_daha_denenir(servis, model, zamanlayici):
    m = mesaj("geliyor musun")
    _hazir(servis, m, 0)
    servis._sohbet[m["sohbet_id"]]["gelenler"] = [m]
    for bozuk in (RuntimeError("model yok"), [{"secenekler": []}]):
        model.cevap = lambda s, k, bozuk=bozuk: bozuk if "CEVAPLANACAK" in k else {}
        servis.taslak_yap(m["sohbet_id"], "x")
        assert db.taslaklar("bekliyor") == []
    assert len(zamanlayici) == 1 and servis._sohbet[m["sohbet_id"]]["gelenler"] == []


def test_sahibi_degerlendirme_bitmeden_cevap_yazdiysa_taslak_acilmaz(istemci, servis, model, zamanlayici):
    model.cevap = {"onem": "dusuk", "tur": "soru", "aksiyon": "cevap_taslagi", "cevap_ihtimali": 9, "ozet": "x"}
    m = mesaj("akşam geliyor musun")
    istemci.post("/mesaj", json=m)
    istemci.post("/mesaj", json=mesaj("evet geliyorum", benden=True, zaman=m["zaman"] + 5))
    servis._grup[m["sohbet_id"]]["son"] = 0
    zamanlayici.pop().fn(m["sohbet_id"])
    assert servis._sohbet[m["sohbet_id"]]["gelenler"] == [] and zamanlayici == []
    yeni = mesaj("kaçta?", zaman=m["zaman"] + 9)
    istemci.post("/mesaj", json=yeni)
    servis._grup[m["sohbet_id"]]["son"] = 0
    zamanlayici.pop().fn(m["sohbet_id"])
    assert [x["id"] for x in servis._sohbet[m["sohbet_id"]]["gelenler"]] == [yeni["id"]]


def test_modelin_liste_tepkisi_taslagi_dusurmez(servis, model, zamanlayici):
    m = mesaj("geliyor musun")
    _hazir(servis, m)
    model.cevap = {"onem": "dusuk", "tur": "soru", "aksiyon": "cevap_taslagi", "cevap_ihtimali": 9, "ozet": {"a": 1}, "tepki": ["👍"]}
    servis.ele(m)
    assert [x["id"] for x in servis._sohbet[m["sohbet_id"]]["gelenler"]] == [m["id"]]


def test_model_uzun_sure_kapaliysa_mesaj_denenmeye_devam_eder(servis, model, zamanlayici):
    m = mesaj("önemli")
    _hazir(servis, m)
    model.cevap = RuntimeError("model yok")
    servis.ele(m)
    for sure in (120, 300, 900, 1800):
        t = zamanlayici.pop()
        assert t.sure == sure
        t.fn(*t.args)
    model.cevap = {"onem": "dusuk", "aksiyon": "yok"}
    t = zamanlayici.pop()
    t.fn(*t.args)
    assert eleme(m["id"])["onem"] == "dusuk" and servis._sohbet[m["sohbet_id"]]["eleme"] == 0
