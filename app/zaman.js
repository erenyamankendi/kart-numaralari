// Zaman çizgisi: hangi anda ne oluyor ve oynatıcı nasıl ilerliyor. Ekrandan bağımsızdır.
export const STEPS = [
  { from: 0.12, to: 1.45, name: 'Desteyi ikiye böl', text: 'Kısa kenarlar yan yana gelecek şekilde desteyi ortadan ayır. Her elde yaklaşık 26 kart var. Başparmaklar sana bakan uzun kenarda, orta parmaklar karşı kenarda.' },
  { from: 1.45, to: 1.96, name: 'İç köşeleri bük', text: 'İşaret parmağını paketin üstüne bastır, başparmağınla iç köşeyi yukarı kaldır. Kartlar yay gibi gerilir. Gerginlik başparmakta olmalı.' },
  { from: 1.96, to: 3.0, name: 'Kartları sırayla bırak', text: 'Başparmaklarını yavaşça yukarı kaydır. Kartlar bir sağdan bir soldan düşüp birbirinin arasına girer. Hızı başparmak belirler, acele etme.' },
  { from: 3.0, to: 3.66, name: 'Köprüyü kur', text: 'Parmaklarını dış uçların altına sok, başparmaklarını tam ortaya, birleşme yerinin üstüne koy. Uçları içeri it, orta kısım yukarı kalkar.' },
  { from: 3.66, to: 4.6, name: 'Köprüyü çöz', text: 'Alttaki parmakları yavaşça gevşet. Kartlar alttan başlayarak akar. Başparmakların baskısını en sona kadar koru, yoksa kartlar fırlar.' },
  { from: 4.6, to: 5.62, name: 'Birleştir ve düzelt', text: 'Avuçlarınla iki ucu içeri it. Kenarlara hafifçe vurarak desteyi hizala.' },
];

export const stepAt = (t) => STEPS.findIndex((s, i) => t < s.to || i === STEPS.length - 1);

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
