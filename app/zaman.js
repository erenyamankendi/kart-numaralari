// Zaman çizgisi: hangi anda ne oluyor ve oynatıcı nasıl ilerliyor. Ekrandan bağımsızdır.
export const STEPS = [
  { from: 0.12, to: 1.45, name: 'Desteyi ikiye böl', text: 'Kısa kenarlar yan yana gelecek şekilde desteyi ortadan ayır. Her elde yaklaşık 26 kart var. Başparmaklar sana bakan uzun kenarda, orta parmaklar karşı kenarda.' },
  { from: 1.45, to: 1.88, name: 'Yakın kenarı kaldır', text: 'İşaret parmağını kıvırıp paketin üstüne bastır. Başparmağınla sana bakan uzun kenarı, iç köşeye yakın yerden yukarı kaldır. Öbür parmaklar karşı kenarda dayanak olur.' },
  { from: 1.88, to: 3.02, name: 'Kartları sırayla bırak', text: 'Başparmaklarını yavaşça yukarı kaydır. Kartlar bir sağdan bir soldan düşüp iç köşelerinden birbirinin arasına girer. Hızı başparmak belirler, acele etme.' },
  { from: 3.02, to: 3.82, name: 'Köprüyü kur', text: 'Sol elini dış uca duvar gibi daya. Sağ elinin işaret parmağını birleşme yerinin üstüne koy, başparmağın ve orta parmağın iki uzun kenarı tutsun. Uçları içeri itince orta kısım kemer gibi kalkar.' },
  { from: 3.82, to: 4.95, name: 'Köprüyü çöz', text: 'İki uçtaki baskıyı yavaşça azalt. Kartlar alttan başlayarak tek tek masaya düşer. Üstteki parmağını en sona kadar çekme, yoksa kartlar fırlar.' },
  { from: 4.95, to: 5.72, name: 'Birleştir ve düzelt', text: 'Deste neredeyse toplanmış olur. İki elinle kenarlardan tut, hafifçe vurarak hizala.' },
];

export const stepAt = (t, steps = STEPS) => steps.findIndex((s, i) => t < s.to || i === steps.length - 1);

// Saati ilerletir. Hedefe ulaşınca durur ve reached döner.
export function advance(clock, dt) {
  if (!clock.rate) return false;
  const next = clock.t + dt * clock.rate;
  const end = clock.rate > 0 ? clock.max : clock.min;
  const reached = clock.rate > 0 ? next >= end : next <= end;
  clock.t = reached ? end : next;
  if (reached) clock.rate = 0;
  return reached;
}
