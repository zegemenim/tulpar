"""Uygulamanın yokladığı /bildirimler ucu."""
import time

import db
from conftest import mesaj


def test_gec_degerlendirilen_onemli_mesajin_bildirimi_kaybolmaz(istemci):
    m = mesaj("yarın sınav var", zaman=time.time() - 60)  # bir dakika önce yazıldı, model daha bitirmedi
    db.mesaj_kaydet(m)
    ilk = istemci.get("/bildirimler", params={"sonra": time.time() - 30}).json()
    assert ilk["onemli"] == []
    db.eleme_kaydet(m["id"], {"onem": "yuksek", "ozet": "sınav"})
    ikinci = istemci.get("/bildirimler", params={"sonra": ilk["zaman"]}).json()
    assert [x["id"] for x in ikinci["onemli"]] == [m["id"]]
    assert istemci.get("/bildirimler", params={"sonra": ikinci["zaman"]}).json()["onemli"] == []  # iki kez de gelmez


def test_eski_kayitlar_mesaj_zamanina_gore_gelir(istemci):
    m = mesaj("eski biçim", zaman=time.time() - 60)
    db.mesaj_kaydet(m)
    db.yaz("UPDATE mesajlar SET eleme=? WHERE id=?", '{"onem": "yuksek"}', m["id"])
    assert len(istemci.get("/bildirimler", params={"sonra": time.time() - 90}).json()["onemli"]) == 1
    assert istemci.get("/bildirimler", params={"sonra": time.time() - 30}).json()["onemli"] == []


def test_biriken_onemli_mesajlarin_hepsi_bildirilir(istemci):
    for _ in range(25):
        m = mesaj("önemli")
        db.mesaj_kaydet(m)
        db.eleme_kaydet(m["id"], {"onem": "yuksek"})
    assert len(istemci.get("/bildirimler?sonra=1").json()["onemli"]) == 25
