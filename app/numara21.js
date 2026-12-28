// 21 Kart numarasının mantığı. Ekranla ilgisi yok, bu yüzden tek başına test edilir.
// Bir paket, kapalı destedeki sırasıyla tutulur: dizinin 0. elemanı en üstteki karttır.

export const SUITS = ['S', 'H', 'D', 'C'];
export const RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];
export const SUIT_NAMES = { S: 'Maça', H: 'Kupa', D: 'Karo', C: 'Sinek' };
export const RANK_NAMES = { A: 'Ası', J: 'Valesi', Q: 'Kızı', K: 'Papazı' };

export function fullDeck() {
  return SUITS.flatMap((s) => RANKS.map((r) => r + s));
}

export function cardName(id) {
  const rank = id.slice(0, -1);
  return `${SUIT_NAMES[id.slice(-1)]} ${RANK_NAMES[rank] ?? rank}`;
}

export function shuffle(list, random = Math.random) {
  const a = [...list];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// Kartlar açık olarak soldan sağa, sıra sıra dağıtılır.
export function deal(packet) {
  const columns = [[], [], []];
  packet.forEach((card, i) => columns[i % 3].push(card));
  return columns;
}

// Sütunlar verilen sırayla üst üste konur. order[1] ortada kalan sütundur.
// Her sütun, ilk dağıtılan kart üstte kalacak şekilde toplanır.
export function gather(columns, order) {
  return order.flatMap((i) => columns[i]);
}

export function correctOrder(chosen) {
  const others = [0, 1, 2].filter((i) => i !== chosen);
  return [others[0], chosen, others[1]];
}

export function columnOf(columns, card) {
  return columns.findIndex((c) => c.includes(card));
}

export const SECRET_INDEX = 10; // Üç turdan sonra kart her zaman üstten 11. sırada.
