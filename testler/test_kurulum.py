"""Kurulum dosyaları: kişisel yol/adres içermez; yedek hedefi ayar dosyasından gelir ve eski kurulumdan taşınır.

Komutlar (sudo, rsync, logger) sahte; hiçbir şey makineye kurulmaz, ağa çıkılmaz."""
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys

import pytest

KOK = pathlib.Path(__file__).resolve().parent.parent
_calistir = subprocess.run  # conftest testlerde subprocess.run'ı yasaklar; burada yalnızca sahte komutlarla kullanılır
ESKI_SATIR = 'rsync -a -e "ssh -i $HOME/.ssh/ornek_anahtar -o BatchMode=yes" "$TMP/" "biri@yedek.ornek:veri/$GUN/"\n'


@pytest.fixture
def ev(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "etc").mkdir()
    (tmp_path / "tulpar/veri").mkdir(parents=True)
    (tmp_path / "tulpar/venv/bin").mkdir(parents=True)
    komut(tmp_path, "sudo", 'case "$1" in tee) cat > "$HOME/etc/$(basename "$2")";; *) :;; esac')
    komut(tmp_path, "logger", ":")
    komut(tmp_path, "rsync", 'printf "%s\\n" "$@" > "$HOME/rsync.txt"')
    komut(tmp_path, "../tulpar/venv/bin/python", f'exec {sys.executable} "$@"')
    return tmp_path


def komut(ev, ad, govde):
    p = ev / "bin" / ad
    p.write_text(f"#!/bin/sh\n{govde}\n")
    p.chmod(0o755)


def sh(ev, betik, cwd=KOK, **ortam):
    return _calistir(["/bin/sh", str(KOK / betik)], cwd=cwd, capture_output=True, text=True, timeout=20,
                     env={"HOME": str(ev), "PATH": f"{ev}/bin:/usr/bin:/bin", **ortam})


def test_dosyalarda_kisisel_yol_ve_adres_yok():
    desen = re.compile(r"/home/(?!KULLANICI)\w+|^User=(?!KULLANICI)\w+|\b[\w.-]+@\d+\.\d+\.\d+\.\d+|\$HOME/\.ssh/(?!ANAHTAR-DOSYASI)\w", re.M)
    for klasor in ("core", "sunucu", "whatsapp", "eval"):
        for p in (KOK / klasor).rglob("*"):
            if p.is_file() and not {"node_modules", "__pycache__"} & set(p.parts):
                assert not desen.search(p.read_text(errors="ignore")), f"{p.relative_to(KOK)} kişisel yol veya adres içeriyor"


def test_ses_modeli_kullanicinin_ev_klasorunden():
    import tts
    assert tts.MODEL == str(pathlib.Path.home() / "tulpar/models/piper/tr_TR-dfki-medium.onnx")


@pytest.mark.parametrize("ayar", [None, 'YEDEK_HEDEF="a@b:veri"\n', 'YEDEK_HEDEF="a@b:veri"\nYEDEK_ANAHTAR="$HOME/yok"\n'])
def test_yedek_ayari_eksikse_acik_hata_verir(ev, ayar):
    if ayar:
        (ev / "tulpar/veri/yedek.conf").write_text(ayar)
    s = sh(ev, "sunucu/komutlar/tulpar-yedekle")
    assert s.returncode == 78 and "YEDEK ALINMADI" in s.stderr
    assert not (ev / "rsync.txt").exists()


def test_eski_kurulumun_yedek_hedefi_tasinir_ve_yedek_calisir(ev):
    komut(ev, "tulpar-yedekle", "set -e\n" + ESKI_SATIR)
    s = sh(ev, "sunucu/kur.sh")
    assert s.returncode == 0, s.stderr
    ayar = ev / "tulpar/veri/yedek.conf"
    assert ayar.read_text() == 'YEDEK_HEDEF="biri@yedek.ornek:veri"\nYEDEK_ANAHTAR="$HOME/.ssh/ornek_anahtar"\n'
    assert ayar.stat().st_mode & 0o077 == 0
    (ev / ".ssh").mkdir()
    (ev / ".ssh/ornek_anahtar").write_text("")
    s = sh(ev, "sunucu/komutlar/tulpar-yedekle")
    assert s.returncode == 0, s.stderr
    giden = (ev / "rsync.txt").read_text().splitlines()
    assert giden[2] == f"ssh -i {ev}/.ssh/ornek_anahtar -o BatchMode=yes"
    assert re.fullmatch(r"biri@yedek\.ornek:veri/\d{4}-\d\d-\d\d/", giden[4])


def test_kur_var_olan_ayari_ezmez_yenisinden_uydurmaz(ev):
    ayar = ev / "tulpar/veri/yedek.conf"
    shutil.copy(KOK / "sunucu/komutlar/tulpar-yedekle", ev / "bin/tulpar-yedekle")
    s = sh(ev, "sunucu/kur.sh")
    assert s.returncode == 0 and not ayar.exists() and "yedek.conf.ornek" in s.stdout
    ayar.write_text("benim ayarim\n")
    komut(ev, "tulpar-yedekle", ESKI_SATIR)
    assert sh(ev, "sunucu/kur.sh").returncode == 0
    assert ayar.read_text() == "benim ayarim\n"


def test_servis_dosyalari_kullaniciya_gore_kurulur(ev):
    assert sh(ev, "sunucu/kur.sh").returncode == 0
    ben = _calistir(["id", "-un"], capture_output=True, text=True).stdout.strip()
    for ad in ("tulpar-yedek", "tulpar-tarayici", "tulpar"):
        m = (ev / f"etc/{ad}.service").read_text()
        assert f"User={ben}\n" in m and "KULLANICI" not in m


def kartlar(ev):
    with sqlite3.connect(ev / "tulpar/veri/tulpar.db") as b:
        return b.execute("SELECT baslik, aciklama, durum FROM onaylar").fetchall()


def test_alinamayan_yedek_uygulamada_tek_uyari_karti_olur_duzelince_kalkar(ev):
    import db
    with sqlite3.connect(ev / "tulpar/veri/tulpar.db") as b:
        b.executescript(db.SEMA)
    assert sh(ev, "sunucu/komutlar/tulpar-yedekle").returncode == 78
    (ev / "anahtar").write_text("")
    (ev / "tulpar/veri/yedek.conf").write_text('YEDEK_HEDEF="a@b:veri"\nYEDEK_ANAHTAR="$HOME/anahtar"\n')
    komut(ev, "rsync", "exit 12")
    assert sh(ev, "sunucu/komutlar/tulpar-yedekle").returncode == 12
    (k,) = kartlar(ev)  # iki başarısız gece, tek kart; neden güncel
    assert k[0] == "Gece yedeği alınmadı" and "kopyalanamadı" in k[1] and k[2] == "bekliyor"
    komut(ev, "rsync", ":")
    assert sh(ev, "sunucu/komutlar/tulpar-yedekle").returncode == 0
    assert [k[2] for k in kartlar(ev)] == ["reddedildi"]


def test_kur_baska_klasorden_de_calisir(ev):
    s = sh(ev, "sunucu/kur.sh", cwd=ev)
    assert s.returncode == 0, s.stderr
    assert (ev / "etc/tulpar.service").exists() and not (ev / "etc/*.service").exists()


def test_kur_sudo_ile_calismayi_reddeder(ev):
    komut(ev, "id", 'case "$1" in -u) echo 0;; *) echo root;; esac')
    s = sh(ev, "sunucu/kur.sh", SUDO_USER="biri")
    assert s.returncode == 1 and "sudo ile çalıştırma" in s.stderr and not list((ev / "etc").iterdir())


def test_hedefsiz_acik_yedek_kurulumda_uyarilir(ev):
    komut(ev, "systemctl", '[ "$1" = is-enabled ]')
    assert "YEDEK ALINMAYACAK" in sh(ev, "sunucu/kur.sh").stdout


def test_readme_kopyalama_komutu_guncellemede_ic_ice_klasor_yapmaz():
    metin = (KOK / "README.md").read_text()
    assert "cp -r ~/tulpar-kod/core ~/tulpar/core" not in metin and metin.count("core/. ~/tulpar/core/") == 2
