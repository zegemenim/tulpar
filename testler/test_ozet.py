"""WhatsApp özeti: kapalı sohbetler okunmaz, sahibe hitap Türkçe harflerle de tanınır."""
import json

import db
import kurallar
import ozet
from conftest import VERI, mesaj


def test_turkce_harfli_ad_taninir(monkeypatch):
    monkeypatch.setattr(kurallar, "SAHIP_ADLARI", ["yilmaz", "isil"])
    assert ozet._anma("Yılmaz bakar mısın") and ozet._anma("IŞIL gelsin")
    assert not ozet._anma("Mert bakar mısın")


def test_kapali_sohbet_ozete_girmez(servis):
    db.mesaj_kaydet(mesaj("açık sohbet", sohbet_id="acik@g.us", grup=True))
    db.mesaj_kaydet(mesaj("gizli sohbet", sohbet_id="kapali@g.us", grup=True))
    (VERI / "haric.json").write_text(json.dumps({"sohbetler": ["kapali@g.us"]}))
    assert [m["metin"] for g in ozet._sohbetler(24) for m in g["mesajlar"]] == ["açık sohbet"]
