"""Ayar dosyalarını bölünmeden yazar: elektrik/disk sorunu ya da aynı anda okuyan süreç (WhatsApp köprüsü) yarım dosya görmez."""
import os
import pathlib
import tempfile


def yaz(yol, metin):
    yol = pathlib.Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=yol.parent, prefix=f".{yol.name}.")  # 0600: dosyalar kişisel
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="replace") as f:
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, yol)
    except BaseException:
        pathlib.Path(gecici).unlink(missing_ok=True)
        raise
