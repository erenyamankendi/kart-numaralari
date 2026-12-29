// Uygulamadaki numaralar: adları, adımları ve kameraları. Hareket dosyaları app/bodrum içindedir.
import { STEPS } from './zaman.js';

const hand = { // Elde yapılan numaralarda kamera daha yukarı bakar
  karsi: { name: 'Karşıdan', pos: [0, 1.45, 2.75], at: [0, 0.62, -0.05] },
  kendi: { name: 'Kendi gözünden', pos: [0.12, 2.55, -1.75], at: [0.1, 0.7, 0.05] },
  yakin: { name: 'Yakından', pos: [-0.35, 1.05, 1.75], at: [0.12, 0.78, 0.05] },
};

export const TRICKS = [
  { id: 'riffle', name: 'Riffle ve köprü', level: 'Başlangıç', text: 'Desteyi ikiye böl, kartları iç içe düşür, köprüyle topla.', steps: STEPS },
  {
    id: 'kes', name: 'Tek elle kesme', level: 'Kolay', text: 'Desteyi tek elde ikiye böl ve yarıların yerini değiştir.', views: hand, light: 0.82,
    steps: [
      { from: 0.1, to: 0.95, name: 'Parmak uçlarında tut', text: 'Avucun yukarı baksın. Desteyi avuca oturtma, parmak uçlarında yükseğe kaldır. Başparmak bir uzun kenarda, orta, yüzük ve serçe karşı kenarda, işaret parmağı altta.' },
      { from: 0.95, to: 1.24, name: 'Alt yarıyı bırak', text: 'Başparmağını hafifçe gevşet. Destenin alt yarısı başparmak tarafından açılıp avucuna düşer. Üst yarıyı tutmaya devam et.' },
      { from: 1.24, to: 1.98, name: 'İşaret parmağınla it', text: 'İşaret parmağını alttan kıvır ve düşen yarıyı başparmağına doğru it. O yükselirken üst yarıyı da biraz kaldırır.' },
      { from: 1.98, to: 2.2, name: 'Üst yarıyı düşür', text: 'Kalkan yarının kenarı başparmağına değince üstteki yarı serbest kalır ve avucuna iner. Bu geçişte acele etme.' },
      { from: 2.2, to: 3.0, name: 'Kapat', text: 'İşaret parmağını çek. Dik duran yarıyı başparmağınla öbürünün üstüne yatır ve parmaklarınla kenarları hizala.' },
    ],
  },
  {
    id: 'doner', name: 'Döner tek el kesme', level: 'Orta', light: 0.8, text: 'Üst yarı parmaklarının üstünde yarım tur atar, alt yarı açılıp onun üstüne kapanır.',
    views: {
      karsi: { name: 'Karşıdan', pos: [-0.1, 1.75, 2.45], at: [-0.12, 0.8, 0] },
      kendi: { name: 'Kendi gözünden', pos: [-0.2, 2.85, -1.35], at: [-0.12, 0.8, 0.05] },
      yakin: { name: 'Yakından', pos: [0.3, 1.95, 1.45], at: [-0.12, 0.86, 0.02] },
    },
    steps: [
      { from: 0.1, to: 0.9, name: 'Parmak uçlarında tut', text: 'Desteyi avucuna oturtma, arada boşluk kalsın. İşaret parmağın kısa kenarda, başparmağın uzun kenarda dursun. Öbür parmaklar karşı tarafı tutsun.' },
      { from: 0.9, to: 1.14, name: 'Üst yarıyı ayır', text: 'Başparmağınla destenin üst yarısını hafifçe kaldırıp yana kaydır. Alt yarı işaret ve serçe parmağının arasında kalır.' },
      { from: 1.14, to: 1.74, name: 'Üst yarıyı çevir', text: 'Üst yarıyı işaret parmağının çevresinde döndür. Orta parmağın alttan taşır, yüzük parmağın öbür kenara geçip iter. Yarım tur atınca bu yarı parmaklarının üstüne yatar.' },
      { from: 1.74, to: 2.18, name: 'Alt yarıyı aç', text: 'Başparmağını dışarı aç. Alt yarı başparmağına doğru devrilir ve kartların yüzü görünür. Dönen yarı onun boşalttığı yere iner.' },
      { from: 2.18, to: 3.0, name: 'Üstüne kapat', text: 'İşaret parmağınla açılan yarıyı geri it. Öbür yarının üstüne kapanır. Kenarları parmaklarınla hizala.' },
    ],
  },
  {
    id: 'yay', name: 'Gambit kart yayı', level: 'Zor', light: 0.8, text: 'Kartları bir elinden ötekine havada uçur.',
    views: {
      karsi: { name: 'Karşıdan', pos: [0, 1.5, 4.0], at: [0, 0.92, 0] },
      kendi: { name: 'Kendi gözünden', pos: [0, 2.9, -2.6], at: [0, 0.85, 0.1] },
      yakin: { name: 'Yakından', pos: [-0.35, 1.45, 2.95], at: [0, 1.0, 0.1] },
    },
    steps: [
      { from: 0.1, to: 0.75, name: 'Üstten kavra', text: 'Bir elinle desteyi iki kısa kenarından tut. Başparmak sana bakan kenarda, öbür parmaklar karşı kenarda. Desteyi parmak uçlarında tut, avucuna değmesin.' },
      { from: 0.75, to: 1.22, name: 'Desteyi bük', text: 'Kısa kenarları birbirine doğru sık. Deste yay gibi gerilir. Öbür elini avucu yukarı bakacak şekilde hemen altına getir.' },
      { from: 1.22, to: 1.6, name: 'Kartları bırakmaya başla', text: 'Sıkmayı sürdürürken parmaklarını kenardan azar azar kaydır. Kartlar tek tek fırlar. İlk denemelerde elleri birbirinden 5 santim uzakta tut.' },
      { from: 1.6, to: 2.35, name: 'Elleri aç', text: 'Akış düzgünleşince ellerini yavaşça uzaklaştır. Baskı hep aynı kalsın, yoksa kartlar topluca düşer.' },
      { from: 2.35, to: 3.2, name: 'Yakala ve düzelt', text: 'Son kart inince parmaklarını kapat. Öbür elini üste getir, kısa kenarlara hafifçe vurup desteyi hizala.' },
    ],
  },
  {
    id: 'renk', name: 'Renk değiştirme', level: 'Orta', light: 0.76, text: 'Elini üstünden geçirince görünen kart başka karta dönüşür.', top: [6, 13], views: {
      ...hand, kendi: { name: 'Kendi gözünden', pos: [-0.3, 3.5, -1.5], at: [0.1, 0.8, 0.12] }, yakin: { name: 'Yakından', pos: [-0.75, 1.5, 1.45], at: [0.1, 0.85, 0.1] },
    },
    steps: [
      { from: 0.1, to: 0.95, name: 'Kartı göster', text: 'Desteyi yüzü yukarı tut ve üstteki kartı göster. Değişecek kart onun hemen altında bekliyor.' },
      { from: 0.95, to: 1.58, name: 'Üstünü kapat ve ileri it', text: 'Öbür elini düz biçimde destenin üstüne koy. Parmaklarınla üstteki kartı iki santim kadar ileri it.' },
      { from: 1.58, to: 2.12, name: 'Alttaki kartı geri çek', text: 'Avucunun dibi şimdi ikinci karta değiyor. Bastırıp elini kendine doğru çek. İkinci kart üsttekinin altından çıkar, elin onu gizler.' },
      { from: 2.12, to: 2.7, name: 'En üste sür', text: 'Elini yeniden ileri götür. Çektiğin kart bu kez destenin en üstüne kayar. İzleyen yalnızca elinin gidip geldiğini görür.' },
      { from: 2.7, to: 3.5, name: 'Yeni kartı göster', text: 'Elini yavaşça kaldır. Kart değişmiş olur. Elini kaldırdıktan sonra bir an dur, etkiyi bu bekleyiş verir.' },
    ],
  },
];
