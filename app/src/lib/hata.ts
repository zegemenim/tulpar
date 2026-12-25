// Sunucu hatalarını kullanıcıya gösterilecek kısa Türkçe metne çevirir (ham "502: {"detail":…}" veya "Network request failed" yerine).
export const ULASILAMADI = 'Sunucuya ulaşılamadı. Sunucu ve Tailscale açık mı, internet var mı?';
export const ZAMAN_ASIMI = 'Sunucu zamanında cevap vermedi. Meşgul olabilir, birazdan tekrar dene.';

/** HTTP hatası: durum kodu ve sunucunun gövdesi -> anlaşılır metin. */
export function sunucuHatasi(durum: number, govde: string): string {
  if (durum === 401) return 'Anahtar yanlış. Ayarlar’dan sunucu anahtarını kontrol et.';
  let detay: unknown;
  try { detay = JSON.parse(govde)?.detail; } catch {}
  if (typeof detay === 'string' && detay) return detay.charAt(0).toLocaleUpperCase('tr') + detay.slice(1);
  if (durum >= 500) return `Sunucuda bir hata oldu (${durum}). Yeniden başlıyor olabilir, birazdan tekrar dene.`;
  return `Sunucu isteği kabul etmedi (${durum}).`;
}

export const hataMetni = (e: unknown): string => (e instanceof Error && e.message ? e.message : ULASILAMADI);
