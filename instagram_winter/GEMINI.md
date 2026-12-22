## Kış kitapları için Gemini görselleri

Varsayılan `local` mevcut çizimleri kullanır. GitHub Actions değişkeni
`MINOMASAL_IMAGE_PROVIDER=gemini` yalnız görsel kotası ve harcama izni
doğrulandıktan sonra açılmalı. Geri almak için değişkeni silin.
`GEMINI_IMAGE_API_KEY` ayrı bir Actions secret olarak tanımlanabilir.
Yoksa Leda için kullanılan `GEMINI_API_KEY` kullanılır. Ses anahtarını değiştirmeyin.

Varsayılan model `gemini-3.1-flash-image`. Diğer seçenekler
`GEMINI_IMAGE_MODEL` üzerinden `gemini-2.5-flash-image` ve
`gemini-3.1-flash-lite-image`. Modelin listelenmesi kota garantisi vermez.

Bir kitap için altı başarılı görsel isteği gerekir. Son beşine ilk görsel de
girdi olarak gönderilir. İki video aynı dosyaları kullanır. Geçerli ara
sonuçlar Actions önbelleğinden alınır. Önbellek silinirse veya istek değişirse
yeniden üretim maliyeti doğabilir. Hatalı veya birbirine çok yakın görseller
yayını durdurur. Planlı sonraki çalıştırmalar tekrar deneyebilir.
Önbelleğe yalnız görseller ve sağlama toplamları girer.

Yayınsız üretim için sabitlenmiş engine dizininde, anahtar ortamda tanımlıyken
`PYTHONPATH=. python ../instagram_winter/calendar_book.py 2026-12-23 illustrate`
komutunu çalıştırın. Bu komut gerçek API kullanır. Ücretsiz yazılım testleri
için depodaki Gemini offline scene tests iş akışını kullanın.
