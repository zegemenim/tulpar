// Sahte Baileys: WhatsApp'a bağlanmaz. Testin stdin'den verdiği olayları köprüye iletir, gönderilmek istenenleri stdout'a yazar.
import readline from 'node:readline';
const isleyen = {};
const yaz = (o) => console.log('TEST ' + JSON.stringify(o));
export default function makeWASocket() {
  readline.createInterface({ input: process.stdin }).on('line', async (s) => {
    const { olay, veri } = JSON.parse(s);
    await isleyen[olay]?.(veri);
    yaz({ islendi: olay });
  });
  setTimeout(() => yaz({ hazir: true }), 50);
  return {
    user: { id: 'ben@s.whatsapp.net' },
    ev: { on: (ad, f) => { isleyen[ad] = f; } },
    groupFetchAllParticipating: async () => ({}),
    sendMessage: async (jid, icerik) => { yaz({ gonderildi: jid, icerik }); return { key: { id: 'G1' } }; },
  };
}
export const Browsers = { ubuntu: () => [] };
export const DisconnectReason = { loggedOut: 401 };
export const downloadMediaMessage = async () => Buffer.from('uydurma');
export const getContentType = (m) => (m ? Object.keys(m)[0] : undefined);
export const isJidGroup = (j) => !!j?.endsWith('@g.us');
export const normalizeMessageContent = (m) => m?.ephemeralMessage?.message || m?.documentWithCaptionMessage?.message || m;
export const jidNormalizedUser = (j) => j;
let acilis = 0;
export const useMultiFileAuthState = async () => {
  if (acilis++ === 1) throw new Error('uydurma oturum hatası');  // ilk yeniden bağlanma başarısız
  yaz({ acildi: acilis });
  return { state: {}, saveCreds: () => {} };
};
