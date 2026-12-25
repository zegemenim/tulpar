#!/bin/sh
# Sunucu dosyalarını bu kullanıcıya göre kurar: systemd servisleri, terminal komutları, ayar örnekleri.
# Kullanım (sunucuda, repo kökünde): sh sunucu/kur.sh
set -e
K=$(id -un)
mkdir -p ~/tulpar/veri ~/tulpar/models
for f in sunucu/systemd/*.service; do
  sed "s/KULLANICI/$K/g" "$f" | sudo tee "/etc/systemd/system/$(basename "$f")" >/dev/null
done
for f in sunucu/*.env.ornek; do
  hedef=~/tulpar/models/$(basename "$f" .ornek)
  [ -f "$hedef" ] || sed "s/KULLANICI/$K/g" "$f" > "$hedef"
done
[ -f ~/tulpar/veri/sahip.json ] || cp sunucu/sahip.json.ornek ~/tulpar/veri/sahip.json
# Yedek hedefi eskiden tulpar-yedekle'nin içindeydi: üzerine yazmadan önce kurulu betikten ayar dosyasına taşı
YEDEK=~/tulpar/veri/yedek.conf
ESKI=$(command -v tulpar-yedekle || true)
if [ ! -f "$YEDEK" ] && [ -n "$ESKI" ]; then
  HEDEF=$(sed -n 's/^rsync .*"\([^" ]*@[^" ]*:[^" ]*\)\/\$GUN\/".*/\1/p' "$ESKI")
  ANAHTAR=$(sed -n 's/^rsync .*ssh -i \([^" ]*\) .*/\1/p' "$ESKI")
  case "$HEDEF$ANAHTAR" in *YEDEK_*) HEDEF= ;; esac  # yeni betik kurulu: içinde taşınacak değer yok
  if [ -n "$HEDEF" ] && [ -n "$ANAHTAR" ]; then
    (umask 077; printf 'YEDEK_HEDEF="%s"\nYEDEK_ANAHTAR="%s"\n' "$HEDEF" "$ANAHTAR" > "$YEDEK")
    echo "Yedek hedefi eski tulpar-yedekle'den $YEDEK dosyasına taşındı."
  fi
fi
[ -f "$YEDEK" ] || echo "Not: gece yedeği kullanacaksan sunucu/yedek.conf.ornek dosyasını $YEDEK olarak kopyalayıp doldur."
sudo install -m 755 sunucu/komutlar/* /usr/local/bin/
sudo systemctl daemon-reload
echo "Kuruldu. ~/tulpar/veri/sahip.json dosyasına kendi adını yaz."
