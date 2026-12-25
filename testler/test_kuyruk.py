"""Öncelikli kuyruk ve servis yeniden başlayınca yarım kalan işlerin sürmesi."""
import threading
import time

import db
from conftest import VERI, bekle_kadar, eleme, mesaj
from kuyruk import Is, Kuyruk


def test_acil_is_one_gecer(model):
    basla, sira = threading.Event(), []

    def cevap(sistem, kullanici):
        if kullanici == "ilk":
            basla.wait(5)
        sira.append(kullanici)
        return {}
    model.cevap = cevap
    k = Kuyruk()
    ilk = k.ekle(Is("eleme", "", "ilk"))
    bekle_kadar(lambda: model.istekler == ["ilk"])
    isler = [k.ekle(Is("ozet", "", "arka")), k.ekle(Is("eleme", "", "normal")), k.ekle(Is("komut", "", "acil"))]
    basla.set()
    for i in [ilk, *isler]:
        i.bekle(5)
    assert sira == ["ilk", "acil", "normal", "arka"]


def test_model_hatasi_kuyrugu_durdurmaz(model):
    model.cevap = lambda s, k: RuntimeError("model yok") if k == "bozuk" else {"tamam": 1}
    k = Kuyruk()
    a, b = k.ekle(Is("eleme", "", "bozuk")), k.ekle(Is("eleme", "", "sonraki"))
    assert b.bekle(5) == {"tamam": 1}
    assert a.sonuc is None and "model yok" in a.hata


def test_canli_konusmada_arka_plan_bekler(model):
    k = Kuyruk()
    with k.canli():
        i = k.ekle(Is("eleme", "", "x"))
        time.sleep(0.1)
        assert not i.bitti.is_set()
    assert i.bekle(5) is not None


def test_canli_konusmanin_acil_isi_bekleyen_isin_arkasinda_kalmaz(model):
    k = Kuyruk()
    with k.canli():
        normal = k.ekle(Is("eleme", "", "normal"))
        time.sleep(0.1)  # işçi normal işi çoktan eline aldı
        assert k.ekle(Is("komut", "", "acil")).bekle(2) is not None
        assert not normal.bitti.is_set()
    assert normal.bekle(5) is not None
    assert model.istekler == ["acil", "normal"]


def test_yeniden_baslayinca_yarim_kalan_mesaj_degerlendirilir(servis, model):
    m = mesaj("yarın 15:00 toplantı var")
    bitmis, eski, benim, kanal = mesaj("bitti"), mesaj("eski", zaman=time.time() - 3 * 86400), mesaj("ben", benden=True), mesaj("bülten", sohbet_id="x@newsletter")
    for x in (m, bitmis, eski, benim, kanal):
        db.mesaj_kaydet(x)
    db.eleme_kaydet(bitmis["id"], {"onem": "dusuk"})
    servis.yarim_kalanlari_al()
    bekle_kadar(lambda: eleme(m["id"]))
    assert eleme(m["id"])["onem"] == "dusuk"
    assert len(model.istekler) == 1 and "yarın 15:00 toplantı var" in model.istekler[0]
    assert eleme(eski["id"]) is None and eleme(kanal["id"]) == {"atla": "kanal"}


def test_model_kapaliyken_karar_yazilmaz_sonra_yeniden_denenir(servis, istemci, model, zamanlayici):
    model.cevap = RuntimeError("model kapalı")
    m = mesaj("yarın sınav var")
    istemci.post("/mesaj", json=m)
    servis._grup[m["sohbet_id"]]["son"] = 0
    zamanlayici.pop().fn(m["sohbet_id"])
    assert eleme(m["id"]) is None
    model.cevap = {"onem": "yuksek", "aksiyon": "yok"}
    tekrar = zamanlayici.pop()
    assert tekrar.sure == 120
    tekrar.fn(*tekrar.args)
    assert eleme(m["id"])["onem"] == "yuksek"


def test_toplu_mesajlar_model_kapaliyken_kaybolmaz(servis, istemci, model, zamanlayici):
    model.cevap = RuntimeError("model kapalı")
    ilk, son = mesaj("sınav salonu B-204 olmuş"), mesaj("haberin olsun")
    for m in (ilk, son):
        istemci.post("/mesaj", json=m)
    servis._grup[ilk["sohbet_id"]]["son"] = 0
    zamanlayici.pop().fn(ilk["sohbet_id"])
    assert eleme(ilk["id"]) is None and eleme(son["id"]) is None  # servis şimdi kapansa ikisi de yeniden alınır
    model.cevap = {"onem": "yuksek", "aksiyon": "yok"}
    tekrar = zamanlayici.pop()
    tekrar.fn(*tekrar.args)
    assert "B-204" in model.istekler[-1] and "haberin olsun" in model.istekler[-1]
    assert eleme(son["id"])["onem"] == "yuksek" and eleme(ilk["id"])["toplu"] == son["id"]
    assert servis._sohbet[ilk["sohbet_id"]]["eleme"] == 0


def test_yeniden_baslayinca_ayni_sohbet_tek_degerlendirmede_okunur(servis, model):
    ms = [mesaj("bir"), mesaj("iki"), mesaj("acil 900 TL lazım, geri veririm")]
    for m in ms:
        db.mesaj_kaydet(m)
    servis.yarim_kalanlari_al()
    bekle_kadar(lambda: all(eleme(m["id"]) for m in ms))
    assert len(model.istekler) == 2  # iki sıradan mesaj birlikte, şüpheli olan tek başına
    assert eleme(ms[2]["id"])["guvenlik"] == ["para_istegi"]


def test_yaziya_dokulmemis_ses_yeniden_baslayinca_dokulur(servis, model, monkeypatch):
    m = mesaj("[sesli mesaj]")
    db.mesaj_kaydet(m)
    dosya = VERI / "ses" / f"{m['id']}.ogg"
    dosya.parent.mkdir(exist_ok=True)
    dosya.write_bytes(b"uydurma")
    monkeypatch.setattr(servis.ses, "yaziya_dok", lambda d: "akşam beni ara")
    servis.yarim_kalanlari_al()
    bekle_kadar(lambda: eleme(m["id"]))
    assert "akşam beni ara" in model.istekler[0]
    assert not dosya.exists()


def test_ayni_mesaj_ikinci_kez_gelirse_yeniden_islenmez(servis, istemci, zamanlayici):
    m = mesaj("yarın toplantı var")
    istemci.post("/mesaj", json=m)
    db.eleme_kaydet(m["id"], {"onem": "yuksek"})
    istemci.post("/mesaj", json=m)
    istemci.post("/mesaj", json={**m, "gecmis": True})
    assert len(servis._grup[m["sohbet_id"]]["mesajlar"]) == 1
    assert eleme(m["id"])["onem"] == "yuksek"
