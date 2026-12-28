# 21 Kart

Kart numarası öğreten 3D uygulama. Açmak için `Baslat.bat` dosyasına çift tıkla.

- `app/numara21.js`: numaranın kuralları
- `app/main.js`: İzle, Öğren ve Prova et bölümleri
- `app/sahne.js`: Three.js sahnesi
- `app/kartyuzu.js`: kart yüzleri
- `blender/`: kart ve masa modelleri, onları üreten betik

Test: `npm test`

Modelleri yeniden üretmek için (elle yaptığın `.blend` değişikliklerinin üzerine yazar):

    blender -b --factory-startup --python blender/modelleri_uret.py
