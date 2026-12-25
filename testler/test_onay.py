"""Onay kartları: onaylanmadan iş yapılmaz, onaylanan iş bir kez yapılır."""
import db
import uygulama
from conftest import mesaj

IS = {"proje": "ornek", "klasor": "/p/ornek", "mod": "duzenle", "gorev": "x", "sohbet": None}


def test_onaylanmayan_is_baslamaz(istemci, monkeypatch):
    baslayan = []
    monkeypatch.setattr(uygulama.claude_kod, "baslat", lambda *a: baslayan.append(a) or "baslatildi 1")
    oid = uygulama.onay_ekle("claude_gorev", "iş", "x", veri=IS)
    istemci.post(f"/onay/{oid}", json={"karar": "red"})
    assert baslayan == []
    assert istemci.post(f"/onay/{oid}", json={"karar": "belki"}).status_code == 400


def test_cift_onay_isi_iki_kez_baslatmaz(istemci, monkeypatch):
    baslayan = []
    monkeypatch.setattr(uygulama.claude_kod, "baslat", lambda *a: baslayan.append(a) or "baslatildi 1")
    oid = uygulama.onay_ekle("claude_gorev", "iş", "x", veri=IS)
    takvim = uygulama.onay_ekle("takvim", "Takvime ekle: Sınav", "x", mesaj(), {"tarih": "2030-01-02", "saat": None})
    for _ in range(2):
        for i in (oid, takvim):
            assert istemci.post(f"/onay/{i}", json={"karar": "onay"}).json() == {"tamam": True}
    assert len(baslayan) == 1 and len(db.oku("SELECT * FROM gorevler")) == 1


def test_mac_kapaliyken_onay_karti_kaybolmaz(istemci, monkeypatch):
    monkeypatch.setattr(uygulama.claude_kod, "baslat", lambda *a: "Mac bağlı değil")
    oid = uygulama.onay_ekle("claude_gorev", "iş", "x", veri=IS)
    assert istemci.post(f"/onay/{oid}", json={"karar": "onay"}).status_code == 502
    assert [o["id"] for o in istemci.get("/onaylar").json()] == [oid]


def test_reddedilen_geri_alinir(istemci):
    oid = uygulama.onay_ekle("takvim", "Takvime ekle: X", "x", mesaj(), {})
    istemci.post(f"/onay/{oid}", json={"karar": "red"})
    assert [o["id"] for o in istemci.get("/onaylar", params={"durum": "reddedildi"}).json()] == [oid]
    istemci.post(f"/onay/{oid}", json={"karar": "geri"})
    assert [o["id"] for o in istemci.get("/onaylar").json()] == [oid]
