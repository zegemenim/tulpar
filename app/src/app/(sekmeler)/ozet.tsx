// WhatsApp özeti: son 24 saatte hangi sohbette ne konuşuldu; cevap bekleyenler üstte. Hazırlanması dakikalar sürebilir.
import { useCallback, useState } from 'react';
import { Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import { useFocusEffect } from 'expo-router';
import { BosDurum, HataSeridi } from '../../bilesenler/ListeDurumu';
import { istek, saat } from '../../lib/api';
import { hataMetni } from '../../lib/hata';
import { useRenk } from '../../lib/tema';

type Ozet = { zaman: number; hazirlaniyor?: boolean; toplam?: number; sohbetler: { ad: string; grup: boolean; mesaj: number; ozet: string; cevap_gerekli: boolean; ne: string | null }[] };

export default function OzetEkrani() {
  const r = useRenk();
  const [o, setO] = useState<Ozet | null>(null);
  const [yuk, setYuk] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const yenile = useCallback(async () => {
    setYuk(true);
    try { setO(await istek<Ozet>('/ozet', undefined, 8000)); setHata(null); } catch (e) { setHata(hataMetni(e)); } finally { setYuk(false); }
  }, []);
  useFocusEffect(useCallback(() => {
    yenile();
    const t = setInterval(yenile, 15000);  // hazırlanırken ilerlemeyi göster
    return () => clearInterval(t);
  }, [yenile]));
  const baslat = async () => { try { await istek('/ozet/yenile', {}, 8000); } catch (e) { return setHata(hataMetni(e)); } yenile(); };

  return (
    <ScrollView style={{ backgroundColor: r.zemin }} contentContainerStyle={{ padding: 16, gap: 10 }}
      refreshControl={<RefreshControl refreshing={yuk} onRefresh={yenile} />}>
      <Pressable onPress={baslat} style={{ backgroundColor: r.ana, padding: 12, borderRadius: 10 }}>
        <Text style={{ color: r.anaYazi, fontWeight: '600', textAlign: 'center' }}>{o?.hazirlaniyor ? 'Hazırlanıyor…' : 'Özeti yenile (son 24 saat)'}</Text>
      </Pressable>
      <HataSeridi hata={hata} tekrar={yenile} />
      {o?.zaman ? <Text style={{ color: r.soluk }}>Hazırlanma: {saat(o.zaman)}{o.hazirlaniyor ? ` · ${o.sohbetler.length}/${o.toplam ?? '?'} sohbet` : ''}</Text>
        : <BosDurum yuklendi={o !== null} hata={hata} bos={o?.hazirlaniyor ? 'İlk özet hazırlanıyor, birkaç dakika sürebilir.' : 'Henüz özet yok.'} />}
      {o?.sohbetler.map((s, i) => (
        <View key={i} style={{ backgroundColor: r.kart, borderRadius: 10, padding: 12, borderLeftWidth: 4, borderLeftColor: s.cevap_gerekli ? r.sari : r.cizgi }}>
          <Text style={{ color: r.yazi, fontWeight: '600' }}>{s.cevap_gerekli ? '⚠ ' : ''}{s.ad}{s.grup ? ' (grup)' : ''} · {s.mesaj} mesaj</Text>
          <Text style={{ color: r.yazi, marginTop: 4 }}>{s.ozet}</Text>
          {!!s.ne && <Text style={{ color: r.sari, marginTop: 4 }}>Senden beklenen: {s.ne}</Text>}
        </View>
      ))}
    </ScrollView>
  );
}
