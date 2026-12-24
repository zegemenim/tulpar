"""Hızlı yol: yalnız gerçek cihaz komutları modele gitmeden uygulanır."""
import cihaz
import db
import pytest


@pytest.mark.parametrize("metin,beklenen", [
    ("müziği durdur", ("medya_dur", None, None)), ("durdur", ("medya_dur", None, None)),
    ("mac'te müziği duraklat", ("medya_dur", "mac", None)), ("devam et", ("medya_devam", None, None)),
    ("sonraki şarkı", ("medya_sonraki", None, None)), ("sonraki", ("medya_sonraki", None, None)), ("telefonda sonrakine geç", ("medya_sonraki", "telefon", None)),
    ("şarkıyı geç", ("medya_sonraki", None, None)), ("önceki şarkıya dön", ("medya_onceki", None, None)),
    ("en son çalınanı devam ettir", ("medya_devam", None, None)), ("müziği aç", ("medya_devam", None, None)),
    ("kaldığı yerden çal", ("medya_devam", None, None)),
    ("sesi yüzde 40 yap", ("ses_ayar", None, 40)), ("mac'in sesini kıs", ("ses_kis", "mac", None)),
    ("parlaklığı artır", ("parlaklik_ac", None, None)), ("sessize al", ("sessiz", None, None)),
    ("Uydurma Şarkı çal", ("sarki_cal", None, "Uydurma Şarkı")),
])
def test_cihaz_komutu_taninir(metin, beklenen):
    assert cihaz.tani(metin) == beklenen


@pytest.mark.parametrize("metin", [
    "yarın işe geç kalacağım", "müzik dersine geç kaldım", "sonraki toplantım ne zaman", "bir önceki mesajda ne demiştim",
    "sunucuyu durdur", "raporu yazmaya devam et", "bu konuyu atla", "bugün hava nasıl",
])
def test_gunluk_cumle_muzik_komutu_sayilmaz(metin):
    assert cihaz.tani(metin) is None


def test_devam_et_dugmesi_anlatmayi_surdurur(istemci):
    istemci.post("/konus-akis", json={"metin": "bana bir masal anlat"})
    sid = db.oku("SELECT id FROM asistan_sohbet")[0]["id"]
    cihaz.bekleyen("telefon")
    y = istemci.post("/konus-akis", json={"metin": "Devam et", "sohbet_id": sid}).text
    assert '"arac": "cihaz"' not in y and cihaz.bekleyen("telefon") == []


def test_uyuyan_telefona_eski_komut_gitmez(monkeypatch):
    cihaz.bekleyen("telefon")
    cihaz.komut("telefon", "ses_ac")
    simdi = cihaz.time.time()
    monkeypatch.setattr(cihaz.time, "time", lambda: simdi + 120)
    assert cihaz.bekleyen("telefon") == []
