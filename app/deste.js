// Kullanıcının deste tasarımı. Yalnızca bu tarayıcıda saklanır.
const KEY = 'deste';
export const PATTERNS = { orgu: 'Örgü', baklava: 'Baklava', isin: 'Işın', seritli: 'Şerit', duz: 'Düz' };
export const COLORS = [['back', 'Arka'], ['line', 'Desen'], ['paper', 'Kâğıt'], ['red', 'Kupa ve karo'], ['ink', 'Maça ve sinek']];
export const PRESETS = {
  'Kırmızı deste': { back: '#c42a43', line: '#f6dcdf', paper: '#fbfbf8', red: '#c01c36', ink: '#17171a', pattern: 'orgu' },
  'Mavi deste': { back: '#24448f', line: '#dbe4f7', paper: '#fbfbf8', red: '#c01c36', ink: '#17171a', pattern: 'orgu' },
  Gece: { back: '#15151a', line: '#d9a441', paper: '#1b1b20', red: '#e0503c', ink: '#e9d9ae', pattern: 'isin' },
  Zehir: { back: '#123f2c', line: '#8fe36b', paper: '#eef3df', red: '#a8326e', ink: '#12402d', pattern: 'baklava' },
  Joker: { back: '#4b2a86', line: '#f0b429', paper: '#fff6dd', red: '#d2362f', ink: '#4b2a86', pattern: 'seritli' },
};
export const DEFAULT = { ...PRESETS['Kırmızı deste'], photo: null };

// Bozuk ya da eski kayıt uygulamayı durdurmasın.
export function clean(raw) {
  const out = { ...DEFAULT };
  if (!raw || typeof raw !== 'object') return out;
  for (const [k] of COLORS) if (/^#[0-9a-f]{6}$/i.test(raw[k])) out[k] = raw[k];
  if (Object.hasOwn(PATTERNS, raw.pattern)) out.pattern = raw.pattern;
  if (typeof raw.photo === 'string' && raw.photo.startsWith('data:image/')) out.photo = raw.photo;
  return out;
}
export function loadDeck() {
  try { return clean(JSON.parse(localStorage.getItem(KEY))); } catch { return { ...DEFAULT }; }
}
export function saveDeck(deck) {
  try { localStorage.setItem(KEY, JSON.stringify(deck)); return true; } catch { return false; }
}

// Seçilen fotoğraf kart oranına kırpılıp küçültülür, hiçbir yere gönderilmez.
export async function readPhoto(file) {
  const img = await createImageBitmap(file), w = 420, h = 600, k = Math.max(w / img.width, h / img.height);
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  c.getContext('2d').drawImage(img, (w - img.width * k) / 2, (h - img.height * k) / 2, img.width * k, img.height * k);
  return c.toDataURL('image/jpeg', 0.85);
}
