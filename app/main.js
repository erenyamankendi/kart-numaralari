import { createStage } from './sahne.js';
import { fullDeck, shuffle, deal, gather, correctOrder, columnOf, cardName, SECRET_INDEX } from './numara21.js';

const $ = (id) => document.getElementById(id);
const COLS = ['Sol', 'Orta', 'Sağ'];
const COLS_IN = ['sol', 'orta', 'sağ'];
let stage;
const state = {}; // Testler ve hata ayıklama için: window.kart

function show({ round = '', title, body = [], actions = [] }) {
  const hadFocus = $('actions').contains(document.activeElement);
  $('round').textContent = round;
  $('title').textContent = title;
  $('body').replaceChildren(...body.map((p) => {
    const el = document.createElement('p');
    if (typeof p === 'string') el.textContent = p;
    else { el.className = p.cls; el.textContent = p.text; }
    return el;
  }));
  $('actions').replaceChildren(...actions);
  if (hadFocus) $('title').focus();
}

function button(label, onclick, primary) {
  const b = document.createElement('button');
  b.textContent = label;
  b.onclick = onclick;
  if (primary) b.className = 'primary';
  return b;
}

// Bölüm değişince bekleyen adımlar yanıtsız kalır ve akış orada biter.
const ask = (step, labels) => new Promise((resolve) => {
  show({ ...step, actions: labels.map((l, i) => button(l, () => resolve(i), labels.length === 1 || i === 0)) });
});

const askColumn = (step, columns) => new Promise((resolve) => {
  const choose = (i) => { stage.pick(null); resolve(i); };
  stage.pick((id) => choose(columnOf(columns, id)));
  show({ ...step, actions: COLS.map((l, i) => button(l, () => choose(i))) });
});

function newPacket() {
  const packet = shuffle(fullDeck()).slice(0, 21);
  stage.reset(packet);
  return packet;
}

async function izle() {
  let packet = newPacket();
  await ask({ title: 'Aklından bir kart tut', body: ['Şimdi 21 kart açacağım. Birini seç ve kimseye söyleme, bana da.', 'Üç kez hangi sütunda olduğunu soracağım, sonra kartını bulacağım.'] }, ['Kartları aç']);
  for (let r = 1; r <= 3; r++) {
    const columns = deal(packet);
    state.columns = columns;
    show({ round: `${r}. tur, toplam 3`, title: r === 1 ? 'Birini seç' : 'Kartını gözünle takip et' });
    await stage.deal(columns);
    const c = await askColumn({ round: `${r}. tur, toplam 3`, title: 'Kartın hangi sütunda?', body: ['Sütuna tıkla ya da aşağıdan seç.'] }, columns);
    show({ round: `${r}. tur, toplam 3`, title: 'Topluyorum' });
    const order = correctOrder(c);
    await stage.gather(columns, order);
    packet = gather(columns, order);
  }
  show({ title: 'Bir bakalım' });
  await stage.count(packet, SECRET_INDEX);
  await stage.reveal(packet[SECRET_INDEX]);
  state.result = packet[SECRET_INDEX];
  const next = await ask({ title: `Kartın ${cardName(packet[SECRET_INDEX])}`, body: ['El çabukluğu yok. Sır, kartları toplama sırasında.', 'Tutmadıysa turlardan birinde başka bir sütun seçmişsindir.'] }, ['Sırrını öğren', 'Tekrar izle']);
  start(next === 0 ? 'ogren' : 'izle');
}

async function ogren() {
  let packet = newPacket();
  const secret = packet[Math.floor(Math.random() * 21)];
  state.secret = secret;
  await ask({ title: 'Desteni eline al', body: ['Karıştır, 21 kart say ve kalanını kenara koy.', 'Kendi kartlarınla aynı anda yap. Ekrandaki kartlar farklı olacak ama hareketler aynı.'] }, ['21 kartım hazır']);
  const where = ['üstten 8 ile 14 arasında', 'üstten 10 ile 12 arasında', 'tam olarak üstten 11. sırada'];
  for (let r = 1; r <= 3; r++) {
    const round = `${r}. tur, toplam 3`;
    const columns = deal(packet);
    state.columns = columns;
    show({ round, title: 'Üç sütuna dağıt', body: ['Desteyi yüzü kapalı tut. Üstten birer kart al, yüzünü çevir ve sol, orta, sağ diye sırayla koy.', 'Her yeni kart öncekinin altından biraz görünsün diye aşağı kaydır.'] });
    stage.glow([]);
    await stage.deal(columns);
    stage.glow([secret]);
    const c = columnOf(columns, secret);
    await ask({ round, title: r === 1 ? 'Seyirci bir kart seçer' : 'Sütunu tekrar sor', body: [
      r === 1 ? `Seyirci kartı aklında tutar ve yalnızca sütununu söyler. Örneğimizde seçilen kart ${cardName(secret)}, sarı çerçeveli olan.` : 'Seyirci kartını yeni yerinde bulur ve sütununu söyler.',
      `Bu turda cevap: ${COLS_IN[c]} sütun.`] }, ['Şimdi topla']);
    const order = correctOrder(c);
    show({ round, title: 'Seçilen sütun ortaya', body: [
      `Önce ${COLS_IN[order[0]]} sütunu al. Üstüne seçilen ${COLS_IN[c]} sütunu, onun üstüne ${COLS_IN[order[2]]} sütunu koy.`,
      'Sütunların içindeki sırayı bozma. Sonra desteyi çevir, yüzü kapalı olsun.'] });
    await stage.gather(columns, order);
    packet = gather(columns, order);
    await ask({ round, title: 'Seçilen sütun ortaya', body: [
      `Kart şu an ${where[r - 1]}.`,
      { cls: 'why', text: ['Üstünde ve altında yedişer kart var. Bu yüzden yeri artık belli bir aralıkta.', 'Aynı işlem aralığı yedi karttan üçe indirdi.', 'Üç olasılık bire indi. Hangi kartla başlarsan başla sonuç aynı.'][r - 1] }] },
    [r < 3 ? `${r + 1}. tura geç` : 'Kartı bul']);
  }
  show({ title: 'On kart say, on birinciyi çevir', body: ['Kartları üstten birer birer kapalı olarak masaya koy. İçinden say, dudağını oynatma.'] });
  await stage.count(packet, SECRET_INDEX);
  await stage.reveal(packet[SECRET_INDEX]);
  state.result = packet[SECRET_INDEX];
  const next = await ask({ title: `${cardName(secret)}, 11. kart`, body: [
    'Sır bu kadar: her turda seçilen sütunu ortaya koy, sonunda 11. kartı aç.',
    { cls: 'why', text: 'Seyirci saydığını fark etmesin. Kartları koyarken konuş ya da birkaç kartın üstünde duraksayıp düşünür gibi yap.' }] }, ['Prova et', 'Baştan öğren']);
  start(next === 0 ? 'prova' : 'ogren');
}

// Sütunları kullanıcının toplama sırasını alır.
const askOrder = (step, columns) => new Promise((resolve) => {
  const order = [];
  const add = (i) => {
    if (order.includes(i)) return;
    order.push(i);
    stage.glow(order.flatMap((k) => columns[k]));
    buttons[i].disabled = true;
    buttons[i].textContent = `${COLS[i]} (${order.length}.)`;
    if (order.length === 3) { stage.pick(null); stage.glow([]); resolve(order); }
  };
  const buttons = COLS.map((l, i) => button(l, () => add(i)));
  stage.pick((id) => add(columnOf(columns, id)));
  show({ ...step, actions: buttons });
});

const askNumber = (step, packet) => new Promise((resolve) => {
  const label = document.createElement('label');
  const input = Object.assign(document.createElement('input'), { type: 'number', min: 1, max: 21 });
  label.append('Üstten kaçıncı?', input);
  const finish = (n) => { stage.pick(null); resolve(n); };
  const go = () => { const n = input.valueAsNumber; if (Number.isInteger(n) && n >= 1 && n <= 21) finish(n); else input.focus(); };
  input.onkeydown = (e) => { if (e.key === 'Enter') go(); };
  stage.pick((id) => finish(packet.indexOf(id) + 1));
  show({ ...step, actions: [label, button('Kartı çevir', go, true)] });
});

async function prova() {
  let packet = newPacket();
  const secret = packet[Math.floor(Math.random() * 21)];
  let mistakes = 0;
  await ask({ title: 'Bu kez sihirbaz sensin', body: ['Ben seyirciyim ve aklımda bir kart var. Sütununu söyleyeceğim, sen toplayacaksın.', 'Bu bölümde ipucu yok, ama hata yaparsan söylerim.'] }, ['Kartları dağıt']);
  for (let r = 1; r <= 3; r++) {
    const round = `${r}. tur, toplam 3`;
    const columns = deal(packet);
    state.columns = columns;
    show({ round, title: 'Dağıtılıyor' });
    await stage.deal(columns);
    const c = columnOf(columns, secret);
    let warn = [], order;
    for (;;) {
      order = await askOrder({ round, title: `Kartım ${COLS_IN[c]} sütunda`, body: [...warn, 'Sütunları hangi sırayla toplarsın? İlk seçtiğin en altta kalır.'] }, columns);
      if (order[1] === c) break;
      mistakes++;
      warn = [{ cls: 'wrong', text: `${COLS[c]} sütunu ${order[0] === c ? 'ilk' : 'son'} sıraya koydun. İki sütunun arasında kalmalı, yeniden dene.` }];
    }
    show({ round, title: 'Toplanıyor' });
    await stage.gather(columns, order);
    packet = gather(columns, order);
  }
  show({ title: 'Deste yayılıyor' });
  await stage.spread(packet);
  state.packet = packet;
  let warn = [];
  for (;;) {
    const n = await askNumber({ title: 'Kartım hangisi?', body: [...warn, 'En soldaki kart destenin en üstü. Bir karta tıkla ya da sırasını yaz.'] }, packet);
    if (n === SECRET_INDEX + 1) break;
    mistakes++;
    warn = [{ cls: 'wrong', text: `${n}. kart değil. Üç turdan sonra kartın hep aynı sırada olduğunu hatırla.` }];
  }
  show({ title: 'Çeviriyorsun' });
  await stage.turnOver(secret);
  const next = await ask({ title: `Evet, kartım ${cardName(secret)}`, body: [mistakes ? `${mistakes} hatayla bitirdin. Hatasız yapana kadar bir iki kez daha dene.` : 'Hatasız bitirdin. Artık gerçek desteyle birine yapabilirsin.'] }, ['Yeniden prova et', 'Adımlara dön']);
  start(next === 0 ? 'prova' : 'ogren');
}

const modes = { izle, ogren, prova };
function start(name) {
  document.querySelectorAll('nav button').forEach((b) => b.toggleAttribute('aria-current', b.dataset.mode === name));
  document.querySelector('nav [aria-current]').setAttribute('aria-current', 'page');
  modes[name]();
}

try {
  stage = await createStage($('canvas'));
  window.kart = { stage, state };
  $('gpu').textContent = `Ekran kartı: ${stage.gpu}`;
  document.querySelectorAll('nav button').forEach((b) => { b.onclick = () => start(b.dataset.mode); });
  start('izle');
} catch (e) {
  console.error(e);
  show({ title: '3D masa açılamadı', body: ['Tarayıcının ayarlarında donanım hızlandırmanın açık olduğunu kontrol et, sonra sayfayı yenile.', { cls: 'why', text: String(e.message ?? e) }] });
}
