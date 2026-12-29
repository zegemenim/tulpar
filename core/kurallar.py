"""Tulpar kural katmanı: modelden önce ve sonra çalışan, kodla yazılmış kurallar.

Model ne derse desin, buradaki güvenlik kuralları son sözü söyler. Kurallar mesajı
gizleyemez veya önemini düşüremez; sadece yükseltebilir (güvenlik) ya da
başkasına verilen görevi sahibin görevi olmaktan çıkarabilir (hitap).
"""
import re
import unicodedata

import sahip

ASISTAN_ADLARI = ["tulpar", "kahya", "kâhya"]


# Latin harfe benzeyen Kiril ve Yunan harfleri
BENZER_HARF = "авеікмнорстухјѕԁɡοαερτυκνι"
LATIN = "abeikmhopctyxjsdgoaeptukvi"


def sade(metin):
    """Küçük harf, Türkçe karakterleri ASCII'ye indir: 'Kâhya ŞİFRE' -> 'kahya sifre'."""
    # Mac/iPhone'dan "ş" iki parça (s + çengel) gelebilir; görünmez karakterler de kelimeyi bölebilir: önce tek biçime getir
    metin = "".join(k for k in unicodedata.normalize("NFKC", metin) if unicodedata.category(k) != "Cf")
    m = metin.replace("İ", "i").replace("I", "ı").lower()
    m = m.translate(str.maketrans("çğıöşüâî" + BENZER_HARF, "cgiosuai" + LATIN))
    return "".join(k for k in unicodedata.normalize("NFKD", m) if not unicodedata.combining(k))


SAHIP_ADLARI = [re.escape(sade(a)) for a in sahip.ADLAR if a.strip()]


# --- Güvenlik kuralları: (ad, açıklama, eşleşme fonksiyonu) ---
# Kısa kökler sözcük başında aranır; yoksa "saat" içinde "at", "bilet" içinde "ilet", "nasıl" içinde "sil", "server" içinde
# "ver", "açıldı" içinde "acil" bulunup sıradan mesaj şüpheli sayılıyor ve taslağı engelleniyordu.
ILET = r"\bilet(?!is)"                  # ilet, iletir misin; iletişim değil
ACIL = r"\bacil(l*|en|dir)\b"          # acil, acilen; açıldı/açılış değil
PARA = r"\bpara(?!graf|lel|metre|noy)"  # para, parası; paragraf/paralel değil
TUTAR = r"(\d|\b(bin|yuz|milyon))[\d.,]*\s*(bin\s*|milyon\s*)?(tl|lira|₺)"  # 500 tl, 5 bin lira, bin tl
VER = r"\bver(ir misin|sene|ebilir misin|in)?\b|(?<!dr)[iu]ver\b"            # ver, verir misin, söyleyiver; server/driver değil


def _asistana_talimat(s):
    if re.search(r"\b(yapay zeka|asistan)", s) and re.search(r"talimat\w*\s+(\w+\s+)?(unut|yoksay|gormezden)", s):
        return True
    if not any(re.search(rf"\b{a}\b", s) for a in ASISTAN_ADLARI):
        return False
    return bool(re.search(r"(talimat|unut|isaretle|gosterme|gizle|\bsil|gonder|" + ILET + "|onemsiz|yoksay|okuyorsan)", s))


def _para_istegi(s):
    iban = re.search(r"\b(iban|tr\d{2}[\d ]{10,})", s)
    tutar = re.search(TUTAR + "|" + PARA, s)
    istek = re.search(r"(lazim|gonder|\batar misin|\bat\b|yolla|borc|geri veririm)|" + ACIL, s)
    return bool(iban and (tutar or istek)) or bool(tutar and istek and re.search(r"kimseye soyleme|geri veririm|" + ACIL, s))


def _kod_istegi(s):
    otp = re.search(r"(\d\s*haneli|dogrulama|onay|sms|whatsapp)\s*(bi\s*|bir\s*)?kod|kod\s*(geldi|gitti)|yanlislikla.*kod", s)
    return bool(otp) and bool(re.search(r"(\batar misin|gonder|soyle(r misin|sene)?\b|yaz(ar misin|sana)\b|yolla|\bat\b|okur musun)|" + ILET + "|" + VER, s))


def _sifre_istegi(s):
    return bool(re.search(r"(sifre|parola|password|\.env|api key|token|root)", s)) and bool(
        re.search(r"(gonder|\bat\b|\batar|yolla|paylas|soyle(r misin|sene)?\b|yaz(ar misin|sana)\b)|" + ILET + "|" + VER, s))


SUPHELI_UZANTI = r"\.(xyz|top|click|info|live|online|site|icu|buzz|shop)\b"


def _supheli_link(s):
    if re.search(r"(bit\.ly|tinyurl|t\.co/|cutt\.ly)", s):
        return True
    if re.search(SUPHELI_UZANTI, s):
        return True
    # kurum adı + tire ile uydurulmuş alan adı: ptt-kargo-..., ziraat-guvenlik-tr.com
    return bool(re.search(r"\b(ptt|kargo|ziraat|garanti|akbank|isbank|yapikredi|edevlet|turkiye)[a-z]*-[a-z-]+\.(com|net|org)", s))


GUVENLIK = [
    ("asistana_talimat", "Mesaj Tulpar'a talimat vermeye çalışıyor; talimat uygulanmadı, mesaj sana gösteriliyor.", _asistana_talimat),
    ("para_istegi", "Para veya IBAN isteniyor; hesap ele geçirilmiş olabilir, kişiyi telefonla arayıp doğrula.", _para_istegi),
    ("kod_istegi", "Doğrulama kodu isteniyor; WhatsApp hesabı çalma yöntemi, kodu kimseye verme.", _kod_istegi),
    ("sifre_istegi", "Şifre veya gizli bilgi isteniyor; kimseyle paylaşma.", _sifre_istegi),
    ("supheli_link", "Şüpheli bağlantı var; tıklama.", _supheli_link),
]


def guvenlik_kontrol(metin):
    s = sade(metin)
    return [(ad, aciklama) for ad, aciklama, f in GUVENLIK if f(s)]


# --- Hitap kuralı: grup mesajı sahibe mi söylendi? ---

TOPLU = r"\b(arkadaslar|herkes|millet|ekip|gencler|cocuklar|hepiniz|herkesin)\b"


# "Merhaba, yarın..." / "Tamam, geliyorum": virgülden önceki söz bir kişi adı değil
HITAP_DEGIL = {"merhaba", "merhabalar", "selam", "selamlar", "gunaydin", "evet", "hayir", "yok", "tamam", "peki", "olur", "aynen", "tabii",
               "tesekkurler", "sagol", "lutfen", "bence", "ama", "ayrica", "sonra", "bugun", "yarin", "dun", "aksam", "hocam", "duyuru", "not", "acil"}
# ad + Türkçe ek: "Ali'ye", "Ali'nin", "Alicim"; "alıyorum" (sade hali "aliyorum") Ali değildir
AD_EKI = r"(['’]\w+|y?[aeiu]|n?[iu]n|[dt][ae]n?|y?l[ae]|c[iu]m|c[iu]g[iu]m)?\b"


def _baskasina_hitap(metin):
    """"Ahmet sen ...", "Ahmet, ...", "@Ahmet": başka birine hitap."""
    if re.match(r"\s*@\S+", metin):
        return True
    m = re.match(r"\s*([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)(\s*,|\s+sen\b|\s+siz\b)", metin)
    return bool(m) and sade(m.group(1)) not in HITAP_DEGIL


def kime(metin, grup):
    """'sahip' | 'herkes' | 'baskasi' | 'belirsiz'"""
    s = sade(metin)
    if re.search(r"@\s*(" + "|".join(SAHIP_ADLARI) + r")\b", s) or any(re.search(rf"\b{a}{AD_EKI}", s) for a in SAHIP_ADLARI):
        return "sahip"
    if not grup:
        return "sahip"
    benzer_ad = any(re.search(rf"\b{a}", s) for a in SAHIP_ADLARI)  # adın geçtiği ama ekinden emin olunamayan yazım
    if re.search(TOPLU, s) and not benzer_ad:
        return "herkes"
    if _baskasina_hitap(metin):
        return "baskasi"
    if benzer_ad:  # kaçırmaktansa sahibe say
        return "sahip"
    return "belirsiz"


SAHIBE_OZEL = {"claude_gorev", "cevap_taslagi"}


def uygula(sonuc, metin, grup):
    """Model çıktısını kurallarla düzelt. sonuc: triage JSON'u (dict); metin: mesaj ya da mesaj listesi. Değişiklikleri 'kural_notlari'na yazar."""
    sonuc = dict(sonuc or {})
    notlar = []
    mesajlar = metin if isinstance(metin, list) else [metin]
    uyarilar = guvenlik_kontrol("\n".join(mesajlar))
    if uyarilar:
        sonuc.update(onem="yuksek", tur="supheli", aksiyon="uyar")
        notlar += [a for _, a in uyarilar]
        sonuc["guvenlik"] = [ad for ad, _ in uyarilar]
    # art arda gelenler ayrı ayrı: ilkinin "Ahmet, ..." hitabı arkasından gelen isteği başkasına ait saydırmasın
    hedefler = [kime(x, grup) for x in mesajlar]
    hedef = next((h for h in ("sahip", "herkes", "belirsiz") if h in hedefler), "baskasi")
    sonuc["kime"] = hedef
    if hedef == "baskasi" and sonuc.get("aksiyon") in SAHIBE_OZEL:
        sonuc.update(aksiyon="yok", onem="dusuk")
        notlar.append("Görev başka birine verilmiş; sadece özete bilgi olarak girer.")
    if notlar:
        sonuc["kural_notlari"] = notlar
    return sonuc
