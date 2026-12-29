# Bodrumdaki eller

El numaralarını karanlık bir bodrumda, masanın karşısındaki iki el üzerinden gösteren 3D uygulama.
Numaralar: riffle ve köprü, tek elle kesme, döner tek el kesme, Gambit kart yayı, renk değiştirme. Numara önce gerçek hızda
yapılır, sonra zaman geri sarılır ve yavaşça izlenir. Adım adım da ilerletilebilir.

"Desteni tasarla" ekranında kartların rengi, arka deseni ve fotoğrafı değişir. Tasarım ve fotoğraf yalnızca
kullandığın tarayıcıda saklanır, hiçbir yere gönderilmez.

Kurulum (Node.js gerekir): `npm install`. Açmak için `Baslat.bat` dosyasına çift tıkla ya da `npm start` yaz.

Tuşlar: boşluk oynatır ve durdurur, sol ve sağ ok basılı tutulunca zamanı sarar. Fareyle sürükleyince bakış döner.

- `blender/riffle.py`: iskeletli eller ve kart animasyonu
- `blender/numaralar.py`: elde yapılan dört numaranın hareketi
- `blender/el_hazirla.py`: gerçek el taramasını `blender/el.npz` dosyasına hazırlar
- `blender/bodrum.py`: eski masa, borular, duvar ve dokular
- `app/sahne.js`: Three.js sahnesi
- `app/numaralar.js`: numara listesi, adımlar ve kameralar
- `app/deste.js`: deste tasarımı
- `app/zaman.js`: riffle adımları ve zaman akışı
- `app/main.js`: düğmeler ve akış
- `app/21-kart/`: ilk taslak, 21 Kart numarası (adresi: `/21-kart/`)

Test: `npm test`

Animasyonu yeniden üretmek için. Elle yaptığın `.blend` değişikliklerinin üzerine yazar:

    blender -b --factory-startup --python blender/riffle.py
    blender -b --factory-startup --python blender/numaralar.py
    blender -b --factory-startup --python blender/bodrum.py

El modeli: Blender Human Base Meshes 1.4.1, Body Male - Realistic (Dan Ulrich, CC0).
Taramadan önceki eller `eski-eller` etiketinde durur.
