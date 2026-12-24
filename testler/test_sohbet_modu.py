"""Sohbet modları: TAM / ÖNEMLİ / KAPALI."""
import db
from conftest import eleme, mesaj


def test_secilmemis_grup_uygulamada_gorundugu_gibi_onemli_sayilir(istemci, servis):
    db.mesaj_kaydet(mesaj(sohbet_id="yeni@g.us", grup=True))
    db.mesaj_kaydet(mesaj(sohbet_id="kisi@s.whatsapp.net"))
    uygulamada = {s["sohbet_id"]: s["mod"] for s in istemci.get("/sohbetler").json()}
    assert uygulamada == {"yeni@g.us": "onemli", "kisi@s.whatsapp.net": "tam"}
    assert {k: servis.sohbet_modu(k) for k in uygulamada} == uygulamada
