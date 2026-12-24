// Listelerin ortak durumu: yükleniyor, sunucuya ulaşılamadı (tekrar dene) ya da gerçekten boş.
import { ActivityIndicator, Pressable, Text, View } from 'react-native';
import { useRenk } from '../lib/tema';

export function HataSeridi({ hata, tekrar }: { hata: string | null; tekrar: () => void }) {
  const r = useRenk();
  if (!hata) return null;
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, margin: 10, padding: 10, borderWidth: 1, borderRadius: 10, borderColor: r.kirmizi, backgroundColor: r.kart }}>
      <Text accessibilityLiveRegion="polite" style={{ color: r.kirmizi, flex: 1 }}>{hata}</Text>
      <Pressable accessibilityRole="button" onPress={tekrar} hitSlop={10}>
        <Text style={{ color: r.ana, fontWeight: '700' }}>Tekrar dene</Text>
      </Pressable>
    </View>
  );
}

/** Liste boşken gösterilir. yuklendi: sunucudan en az bir kez cevap geldi mi (gelmediyse "boş" demek yanlış olur). */
export function BosDurum({ yuklendi, hata, bos }: { yuklendi: boolean; hata: string | null; bos: string }) {
  const r = useRenk();
  if (!yuklendi) return hata ? null : <ActivityIndicator accessibilityLabel="Yükleniyor" color={r.ana} style={{ marginTop: 40 }} />;
  return <Text style={{ color: r.soluk, textAlign: 'center', marginTop: 40, paddingHorizontal: 20 }}>{bos}</Text>;
}
