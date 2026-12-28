import test from 'node:test';
import assert from 'node:assert/strict';
import {
  fullDeck, shuffle, deal, gather, correctOrder, columnOf, cardName, SECRET_INDEX,
} from '../app/21-kart/numara21.js';

test('deste 52 farklı karttan oluşur', () => {
  assert.equal(new Set(fullDeck()).size, 52);
});

test('21 başlangıç yerinin hepsinde kart 11. sıraya gelir', () => {
  const start = shuffle(fullDeck()).slice(0, 21);
  for (const secret of start) {
    let packet = start;
    for (let round = 0; round < 3; round++) {
      const columns = deal(packet);
      assert.deepEqual(columns.map((c) => c.length), [7, 7, 7]);
      packet = gather(columns, correctOrder(columnOf(columns, secret)));
      assert.equal(new Set(packet).size, 21);
    }
    assert.equal(packet[SECRET_INDEX], secret);
  }
});

test('sütun ortaya konmazsa numara her zaman tutmaz', () => {
  const start = fullDeck().slice(0, 21);
  const misses = start.filter((secret) => {
    let packet = start;
    for (let round = 0; round < 3; round++) {
      const columns = deal(packet);
      const c = columnOf(columns, secret);
      packet = gather(columns, [c, ...[0, 1, 2].filter((i) => i !== c)]);
    }
    return packet[SECRET_INDEX] !== secret;
  });
  assert.ok(misses.length > 0);
});

test('kart adları Türkçe', () => {
  assert.equal(cardName('AS'), 'Maça Ası');
  assert.equal(cardName('10H'), 'Kupa 10');
});
