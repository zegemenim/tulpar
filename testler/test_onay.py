"""Onay kartları: onaylanmadan iş yapılmaz, onaylanan iş bir kez yapılır."""
import json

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


def _kart(**v):
    return db.yaz("INSERT INTO onaylar (tur,baslik,aciklama,veri,olusturma) VALUES ('claude_gorev','x','x',?,0)", json.dumps(v))


def test_reddedilen_veya_baslamis_is_eski_ekrandan_yeniden_baslamaz(istemci, monkeypatch):
    import claude_kod
    baslayan = []
    monkeypatch.setattr(claude_kod, "baslat", lambda *a: baslayan.append(1) or "baslatildi 1")
    karar = lambda oid, k: istemci.post(f"/onay/{oid}", json={"karar": k}).status_code  # noqa: E731
    oid = _kart(klasor="/p/x")
    assert [karar(oid, k) for k in ("red", "onay")] == [200, 409] and baslayan == []
    assert [karar(oid, k) for k in ("geri", "onay", "geri", "red", "onay")] == [200, 200, 409, 409, 200] and baslayan == [1]


def test_claude_isi_cihaz_komutuyla_onaysiz_baslamaz(istemci, monkeypatch):
    import cihaz
    monkeypatch.setattr(cihaz, "komut", lambda *a: "tamam")
    k = lambda i: istemci.post("/cihaz/komut", json={"hedef": "mac", "islem": i}).status_code  # noqa: E731
    assert k("claude_kod") == 403 and k("ses_ac") == 200


def test_karttan_istenen_taslak_hazirlanamazsa_kart_geri_gelir(istemci, servis, model):
    from conftest import bekle_kadar, mesaj
    m = mesaj("bana mı yazdın", sohbet_id="g@g.us", grup=True)
    db.mesaj_kaydet(m)
    model.cevap = RuntimeError("model yok")
    oid = db.yaz("INSERT INTO onaylar (tur,baslik,mesaj_id,olusturma) VALUES ('taslak_teklif','x',?,0)", m["id"])
    assert istemci.post(f"/onay/{oid}", json={"karar": "onay"}).status_code == 200
    bekle_kadar(lambda: db.oku("SELECT durum, olusturma FROM onaylar WHERE id=?", oid)[0]["olusturma"] > 0)
    assert db.taslaklar("bekliyor") == []
