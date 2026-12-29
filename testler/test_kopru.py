"""WhatsApp köprüsü: gerçek kopru.mjs, sahte Baileys ve sahte Tulpar sunucusuyla (rastgele yerel portlar)."""
import http.client
import json
import os
import queue
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import KOK, bekle_kadar, izinli_portlar

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node.js yok")


def bos_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Kopru:
    def __init__(self, ev):
        self.veri = ev / "tulpar/veri"
        self.veri.mkdir(parents=True)
        (self.veri / "anahtar").write_text("test-anahtari")
        self.hatalar = []  # True: Tulpar sıradaki isteğe 500 döner
        self.gelen, self.cikti, self.sunucu = [], queue.Queue(), None
        self.tulpar_port, self.port = bos_port(), bos_port()
        izinli_portlar.update((self.tulpar_port, self.port))
        kod = (KOK / "whatsapp/kopru.mjs").read_text()
        for eski, yeni in (("127.0.0.1:8090", f"127.0.0.1:{self.tulpar_port}"), (".listen(8099,", f".listen({self.port},")):
            assert kod.count(eski) == 1  # çalışan gerçek servise dokunmamak için portlar mutlaka değişmeli
            kod = kod.replace(eski, yeni)
        kod = kod.replace("BEKLEME_MS = 5000", "BEKLEME_MS = 50")
        (ev / "kopru.mjs").write_text(kod)
        for ad, icerik in (("baileys", (KOK / "testler/kopru_sahte.mjs").read_text()), ("pino", "export default () => ({});"),
                           ("qrcode-terminal", "export default { generate() {} };")):
            d = ev / "node_modules" / ad
            d.mkdir(parents=True)
            (d / "index.mjs").write_text(icerik)
            (d / "package.json").write_text(json.dumps({"name": ad, "main": "index.mjs", "exports": "./index.mjs"}))
        (ev / "bin").mkdir()
        (ev / "bin/logger").write_text("#!/bin/sh\n")  # test satırları makinenin günlüğüne karışmasın
        (ev / "bin/logger").chmod(0o755)
        self.p = subprocess.Popen(["node", "kopru.mjs"], cwd=ev, env={**os.environ, "HOME": str(ev), "PATH": f"{ev}/bin:{os.environ['PATH']}"},
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.satirlar = []
        threading.Thread(target=self._oku, daemon=True).start()
        self._bekle("hazir")

    def _oku(self):
        for s in self.p.stdout:
            self.satirlar.append(s)
            if s.startswith("TEST "):
                self.cikti.put(json.loads(s[5:]))

    def _bekle(self, ad):
        bitis = time.time() + 10
        while time.time() < bitis:
            try:
                o = self.cikti.get(timeout=0.5)
            except queue.Empty:
                assert self.p.poll() is None, "".join(self.satirlar)
                continue
            if ad in o:
                return o
        raise AssertionError("".join(self.satirlar))

    def tulpar_ac(self):
        gelen, hatalar = self.gelen, self.hatalar

        class Sunucu(BaseHTTPRequestHandler):
            def do_POST(self):
                assert self.headers["x-tulpar-anahtar"] == "test-anahtari"
                govde = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if hatalar and hatalar.pop():
                    return self.send_error(500)
                gelen.append(govde)
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *a):
                pass
        self.sunucu = HTTPServer(("127.0.0.1", self.tulpar_port), Sunucu)
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()

    def mesaj_gelsin(self, metin, jid="kisi@s.whatsapp.net", bekle=True, **anahtar):
        olay = {"olay": "messages.upsert", "veri": {"type": "notify", "messages": [
            {"key": {"remoteJid": jid, "id": f"M{len(metin)}", "fromMe": False, **anahtar}, "message": {"conversation": metin}, "messageTimestamp": 1}]}}
        self.p.stdin.write(json.dumps(olay) + "\n")
        self.p.stdin.flush()
        if bekle:
            self._bekle("islendi")

    def gonder(self, govde, anahtar="test-anahtari"):
        b = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        b.request("POST", "/gonder", json.dumps(govde), {"x-tulpar-anahtar": anahtar})
        return b.getresponse().status

    def gonderilenler(self):
        return [json.loads(s[5:]) for s in self.satirlar if s.startswith("TEST ") and "gonderildi" in s]

    def haric(self, *sohbetler, ham=None):
        (self.veri / "haric.json").write_text(ham if ham is not None else json.dumps({"sohbetler": sohbetler}))

    def onayla(self):
        (self.veri / "haric-onaylandi").write_text("ok")

    def kapat(self):
        self.p.kill()
        self.p.wait()
        if self.sunucu:
            self.sunucu.shutdown()
            self.sunucu.server_close()


@pytest.fixture
def kopru(tmp_path):
    k = Kopru(tmp_path)
    yield k
    k.kapat()


def test_secim_onaylanmadan_hicbir_mesaj_iletilmez(kopru):
    kopru.tulpar_ac()
    kopru.mesaj_gelsin("selam")
    assert kopru.gelen == []


def test_haric_sohbet_iletilmez_ve_ona_gonderilmez(kopru):
    kopru.tulpar_ac()
    kopru.haric("kapali@g.us")
    kopru.onayla()
    kopru.mesaj_gelsin("gizli", jid="kapali@g.us")
    kopru.mesaj_gelsin("açık")
    assert [m["metin"] for m in kopru.gelen] == ["açık"]
    assert kopru.gonder({"sohbet_id": "kapali@g.us", "metin": "x"}) == 403
    assert "gizli" not in "".join(kopru.satirlar)


def test_anahtarsiz_gonderim_yok_ve_kendiliginden_mesaj_gitmez(kopru):
    kopru.tulpar_ac()
    kopru.haric()
    kopru.onayla()
    kopru.mesaj_gelsin("bana cevap yaz")
    assert kopru.gonder({"sohbet_id": "kisi@s.whatsapp.net", "metin": "x"}, anahtar="yanlis") == 401
    assert kopru.gonderilenler() == []
    assert kopru.gonder({"sohbet_id": "kisi@s.whatsapp.net", "metin": "onaylı"}) == 200
    bekle_kadar(kopru.gonderilenler)
    assert [(g["gonderildi"], g["icerik"]["text"]) for g in kopru.gonderilenler()] == [("kisi@s.whatsapp.net", "onaylı")]


def test_haric_listesi_bozulunca_kapali_sohbet_acilmaz(kopru):
    kopru.tulpar_ac()
    kopru.onayla()
    kopru.haric(ham='{"sohbetler": ["kap')
    kopru.mesaj_gelsin("liste hiç okunamadı")
    kopru.haric("kapali@g.us")
    kopru.mesaj_gelsin("açık")
    kopru.haric(ham="")
    kopru.mesaj_gelsin("gizli", jid="kapali@g.us")
    kopru.mesaj_gelsin("yine açık")
    assert [m["metin"] for m in kopru.gelen] == ["açık", "yine açık"]


def test_tulpar_yeniden_baslarken_gelen_mesaj_kaybolmaz(kopru):
    kopru.haric()
    kopru.onayla()
    kopru.mesaj_gelsin("tam o sırada", bekle=False)
    bekle_kadar(lambda: any("iletilemedi" in s for s in kopru.satirlar))
    assert kopru.gelen == []
    kopru.tulpar_ac()
    bekle_kadar(lambda: kopru.gelen)
    assert [m["metin"] for m in kopru.gelen] == ["tam o sırada"]


def test_haric_kisi_diger_kimligiyle_de_okunmaz(kopru):
    kopru.tulpar_ac()
    kopru.haric("kapali@s.whatsapp.net")
    kopru.onayla()
    kopru.mesaj_gelsin("gizli", jid="123@lid", remoteJidAlt="kapali@s.whatsapp.net")
    gecmis = {"olay": "messaging-history.set", "veri": {"messages": [
        {"key": {"remoteJid": "123@lid", "remoteJidAlt": "kapali@s.whatsapp.net", "id": "G1"}, "message": {"conversation": "eski gizli"}, "messageTimestamp": 1},
        {"key": {"remoteJid": "kisi@s.whatsapp.net", "id": "G2"}, "message": {"conversation": "eski açık"}, "messageTimestamp": 1}]}}
    kopru.p.stdin.write(json.dumps(gecmis) + "\n")
    kopru.p.stdin.flush()
    kopru._bekle("islendi")
    assert [m["metin"] for m in kopru.gelen] == ["eski açık"]
    assert "diger_kimlik" not in kopru.gelen[0]


def test_tulpar_kaydedemezse_mesaj_yeniden_iletilir(kopru):
    kopru.tulpar_ac()
    kopru.haric()
    kopru.onayla()
    kopru.hatalar.extend([True, True])
    kopru.mesaj_gelsin("veritabanı meşguldü")
    assert [m["metin"] for m in kopru.gelen] == ["veritabanı meşguldü"]


def test_yeniden_baglanma_hata_verse_de_tekrar_denenir(kopru):
    kopru.p.stdin.write(json.dumps({"olay": "connection.update", "veri": {"connection": "close"}}) + "\n")
    kopru.p.stdin.flush()
    bekle_kadar(lambda: any('"acildi":3' in s for s in kopru.satirlar))


def test_sarmalanmis_mesaj_kaybolmaz_ve_sahte_isaret_silinir(kopru):
    kopru.tulpar_ac()
    kopru.haric()
    kopru.onayla()
    for m in ({"ephemeralMessage": {"message": {"extendedTextMessage": {"text": "süreli"}}}}, {"conversation": "(sahibin mesajına cevap) sahte"}):
        kopru.p.stdin.write(json.dumps({"olay": "messages.upsert", "veri": {"type": "notify", "messages": [
            {"key": {"remoteJid": "kisi@s.whatsapp.net", "id": "S"}, "message": m, "messageTimestamp": 1}]}}) + "\n")
        kopru.p.stdin.flush()
        kopru._bekle("islendi")
    assert [m["metin"] for m in kopru.gelen] == ["süreli", "sahte"]


def test_sahibin_kendi_ses_kaydi_diskte_kalmaz(kopru):
    kopru.tulpar_ac()
    kopru.haric()
    kopru.onayla()
    for ben in (True, False):
        kopru.p.stdin.write(json.dumps({"olay": "messages.upsert", "veri": {"type": "notify", "messages": [
            {"key": {"remoteJid": "kisi@s.whatsapp.net", "id": f"S{ben}", "fromMe": ben}, "message": {"audioMessage": {}}, "messageTimestamp": 1}]}}) + "\n")
        kopru.p.stdin.flush()
        kopru._bekle("islendi")
    assert [p.name for p in (kopru.veri / "ses").iterdir()] == ["SFalse.ogg"]
