"""Taslak denetimi: uydurma saat, yer tutucu, uygunsuz hitap (model sahte)."""
import benzer
import db
import pytest
import taslak
from conftest import mesaj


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
    taslak.hazirla(servis.kuyruk, m["sohbet_id"], "x", [m])
    assert db.taslaklar()[0]["mesajlar"] == []


def test_hocaya_samimi_hitap_uyarilir():
    assert taslak.uslup_kontrol({"iliski": "hoca"}, [{"metin": "tamam kanka"}])
    assert not taslak.uslup_kontrol({"iliski": "arkadas"}, [{"metin": "tamam kanka"}])
