"""Claude Code köprüsü: proje/konuşma/mod seçimi (Mac'e bağlanmadan). Çalıştır: python test_claude_kod.py"""
import claude_kod as c

L = [
    {"ad": "tulpar", "klasor": "/p/tulpar", "aciklama": "Kişisel asistan", "oturumlar": [
        {"id": "a1", "baslik": "Jarvis asistanı geliştirme", "zaman": 3}, {"id": "a2", "baslik": "WhatsApp taslak deneyi", "zaman": 1}]},
    {"ad": "Fidan", "klasor": "/p/Fidan", "aciklama": "Bitki sulama takibi", "oturumlar": [{"id": "b1", "baslik": "Sulama takvimi hatası", "zaman": 2}]},
    {"ad": "Fidan-app", "klasor": "/p/Fidan-app", "aciklama": "Mobil", "oturumlar": [{"id": "c1", "baslik": "Giriş ekranı", "zaman": 2}]},
    {"ad": "KILER", "klasor": "/p/KILER", "aciklama": "", "oturumlar": []},
]
assert c.proje_sec("Fidan'da sulama hatasına bak", None, L)[0]["ad"] == "Fidan"
assert c.proje_sec("Fidan-app giriş ekranını düzelt", None, L)[0]["ad"] == "Fidan-app"  # en uzun ad kazanır
assert c.proje_sec("Tulpar'da pano hatası var", None, L)[0]["ad"] == "tulpar"
assert c.proje_sec("şunu yap", "kiler", L)[0]["ad"] == "KILER"  # araç parametresi ipucu
assert c.proje_sec("bir şey yap", None, L)[0] is None
assert c.proje_sec("bitki sulama takibi", None, L, lambda s, i: {"proje": "Fidan"})[0]["ad"] == "Fidan"  # model yedeği
assert c.proje_sec("bitki", None, L, lambda s, i: {"proje": "yok"})[0] is None
p = L[0]
assert c.oturum_sec(p, "taslak deneyi sonuçlarını incele")["id"] == "a2"  # başlıkla örtüşen
assert c.oturum_sec(p, "pano hatasını düzelt")["id"] == "a1"  # örtüşme yok: en son
assert c.oturum_sec(p, "yeni konuşma aç, pano hatasını düzelt") is None
assert c.oturum_sec(L[3], "x") is None
assert c.mod_sec("Fidan'da sulama hatasına bak") == "plan"
assert c.mod_sec("dosyayı oku, hiçbir şeyi değiştirme") == "plan"
assert c.mod_sec("Fidan'da hatayı düzelt") == "duzenle"
assert c.mod_sec("neden çöküyor incele ve düzelt") == "duzenle"
print("tamam")
