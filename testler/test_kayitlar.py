"""Pano, bildirim ve para kayıtları (jsonl dosyaları)."""
import time

import bildirim
import pano
import para
import pytest


@pytest.fixture(autouse=True)
def dosyalar(tmp_path, monkeypatch):
    for m in (bildirim, pano, para):
        monkeypatch.setattr(m, "DOSYA", tmp_path / f"{m.__name__}.jsonl")
    pano._son.clear()
    pano._son.update(metin="", kaynak="", zaman=0.0)
    bildirim._son.clear()


def test_bozuk_satir_gecmisi_silmez():
    for i in range(3):
        bildirim.yaz("com.ornek", "Kargo", f"{i}. paket yolda")
        pano.yaz(f"metin {i}", "mac")
        para.isle("banka", "Banka", f"Kartınızdan {i + 1} TL harcama yapıldı", time.time())
    for m in (bildirim, pano, para):
        with open(m.DOSYA, "a") as f:
            f.write('{"yarım kalmış sat\n')
    bildirim.yaz("com.ornek", "Kargo", "teslim edildi")
    pano.yaz("yeni", "mac")
    assert len(bildirim.liste()) == 4
    assert len(pano.gecmis()) == 4
    assert para.aylik()["gider"] == 6


def test_satir_ayirici_karakterli_metin_gecmisi_bozmaz():
    pano.yaz("önceki", "mac")
    pano.yaz("iki\u2028satır", "mac")
    pano.yaz("sonraki", "mac")
    assert [x["metin"] for x in pano.gecmis()] == ["sonraki", "iki\u2028satır", "önceki"]


def test_dogrulama_kodu_suresi_dolunca_her_yerden_silinir(monkeypatch):
    pano.yaz("482913", "telefon (doğrulama kodu)", kod=True)
    assert pano.oku()["metin"] == "482913"
    simdi = time.time()
    monkeypatch.setattr(pano.time, "time", lambda: simdi + pano.KOD_OMRU_SN + 1)
    assert pano.oku()["metin"] == ""
    assert "482913" not in pano.DOSYA.read_text()
    pano.yaz("482913", "telefon")  # telefon kendi panosunda kalan kodu geri yollarsa da saklanmaz
    assert "482913" not in pano.DOSYA.read_text() and pano.oku()["metin"] == ""


def test_dogrulama_kodu_bildirimlere_yazilmaz(istemci):
    y = istemci.post("/bildirim", json={"liste": [
        {"paket": "sms", "baslik": "Banka", "metin": "Doğrulama kodunuz: 482913", "zaman": time.time()},
        {"paket": "sms", "baslik": "Kargo", "metin": "Paketiniz yola çıktı", "zaman": time.time()}]}).json()
    assert y == {"kabul": 1, "kod": "482913"}
    assert "482913" not in bildirim.DOSYA.read_text()


def test_sifre_gibi_metin_panoya_girmez():
    assert not pano.yaz("Xk9!mQ27pLz", "mac")
    assert pano.gecmis() == []


def test_hatali_yazma_veritabanini_acik_islemde_birakmaz(servis):
    import sqlite3

    import db
    import pytest
    gid = db.yaz("INSERT INTO gorevler (metin) VALUES ('x')")
    with pytest.raises(sqlite3.Error):
        db.yaz("UPDATE gorevler SET zaman=? WHERE id=?", ["liste"], gid)
    assert not db._b.in_transaction


def test_bozuk_ayar_dosyasi_ezilmez(servis):
    import ayarlar
    ayarlar.YOL.write_text('{"cevap_seviyesi": 1, ')
    ayarlar.yaz("ekran_bosta_dk", 40)
    bozuk = ayarlar.YOL.with_suffix(".json.bozuk")
    assert "cevap_seviyesi" in bozuk.read_text() and ayarlar.al("ekran_bosta_dk") == 40
    bozuk.unlink()
