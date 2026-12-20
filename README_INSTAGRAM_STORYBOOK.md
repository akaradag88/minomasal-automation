# MinoMasal | Instagram masal kitabı

## Mimari

`minomasal.py` hikâyeyi, karakter kartlarını, sahneleri, tek parça Leda sesini ve kesimleri hazırlar. Klasik render YouTube için `masal_short.mp4` üretir. Facebook, `video_asset.url` okumaya devam eder. Kitap motoru aynı klasörden bağımsız `instagram_book.mp4` üretir. Kitap seçildiğinde Instagram için ayrı `instagram_book_asset.url` kullanılır. Eski defter kayıtları geçerlidir. Önizleme deftere yazmaz.

## Yerel kurulum ve test

Depo kökünde Python 3.12, FFmpeg ve FFprobe (libx264, AAC, libass), DejaVu Serif ve Sans gerekir. Debian/Ubuntu üzerinde sistem paketleri `ffmpeg fonts-dejavu-core python3-venv`. Cloud'da hazır ortam için `. /workspace/mino-env/bin/activate` yeterlidir. Yeni ortamda aşağıdakileri çalıştırın.

```bash
python3 -m venv ../mino-env
. ../mino-env/bin/activate
python -m pip install -r requirements-minomasal.txt -r requirements-book.txt
python -m pip check
```

```bash
export MINOMASAL_OFFLINE_MODE=true MINOMASAL_REUSE_ASSETS=true
export MINOMASAL_ALLOW_PAID_API=false MINOMASAL_ALLOW_GENERATION=false MINOMASAL_PUBLISH=false
python -m unittest minomasal_book_test
python minomasal_ledger.py --mode check
```

Eski Sami testleri TTS isteği yapabilir. Çevrimdışı doğrulamada yalnız yukarıdaki test modülünü kullanın.

## Örneği kurtarma

31. masalın yayımlanmış MP4 dosyasını bir kez indirin. Cloud'da dosya /workspace/31.mp4 altında mevcutsa indirme atlanır.

```bash
test -s ../31.mp4 || curl -fSL https://github.com/akaradag88/minomasal-video-hosting/releases/download/minomasal-story-31/minomasal-31.mp4 -o ../31.mp4
python minomasal_asset_recovery.py ../31.mp4 minomasal_data/demo
python minomasal_instagram_book.py minomasal_data/demo --draft --output output/draft
python minomasal_instagram_book.py minomasal_data/demo --output output/final
```

Kurtarma komutu sadece bu sürümün SHA-256 değerini kabul eder. Bozuk veya eksik JPEG'leri seçili karelerden tamamlar. Kaynaktaki gömülü altyazılar nedeniyle alt bölüm kırpılmıştır. Sayfa metinleri kısa uyarlamadır. Görsellerdeki karakter farklılıkları kaynaktan gelir. Kesimler kararmalardan ölçüldü. Çıkarılan ses anlatım ve müziği birlikte içerir. Ayrı Leda kaydı bulunmadığı için konuşmacı kimliği doğrulanmadı. Özel dosyalarınız için başka klasör kullanın, kurtarma betiği örnek JSON dosyalarını yeniden yazar.

## Kendi klasörünüz

`hikaye.json` içinde title ve sıralı scenes dizisi gerekir. Her sahne narration ve isteğe bağlı kısa caption içerir. Gömülü müzik varsa kökte mixed değerini true yapın. `gorseller/01.jpg`, `02.jpg` şeklinde numaralandırın. `ses_tam.wav` gereklidir. İsteğe bağlı `ses_kesim.json` içindeki cuts dizisi saniye olarak N−1 artan sınır içerir. Yoksa sessizlik ve metin uzunluğu kullanılır. Motor kelimeleri kesmez. Ses uzunluğu hedefin dışına çıkarsa rapordaki target_duration false olur. Anlatımı düzenleyip tekrar zamanlayın.

```bash
python minomasal_instagram_book.py minomasal_data/demo --text subtitles --turn 1.1 --mute-paper --draft
```

Kendi masalınız için komuttaki klasörü değiştirin. Eksik veya bozuk dosyalar raporlanır. Motor eksikleri ücretli üretime göndermez. Orijinallerin kopyasını sağlayıp aynı komutu tekrarlayın.

## Tasarım ve kalite

`minomasal_book_config.json` dosyasının kopyasını `--config` ile seçebilirsiniz. Taslak 540×960, final 1080×1920, fps 24 veya 30. OpenCV ters izdüşümle yüzey örnekleme ve kamera hareketini CPU'da hızlandırır. Kareler FFmpeg'e akar. Katman ayrımı olmayan görsellerde paralaks yapılmaz. Kıvrım için page_curl_strength, süre için page_turn_duration, yön için right_to_left veya left_to_right kullanın. page_turn_enabled false olduğunda yumuşak geçiş uygulanır. Hareket seçenekleri auto, zoom_in, zoom_out, gentle_pan ve vertical_pan. TEXT_MODE veya --text için none, storybook, subtitles, both desteklenir. Uzun metinlerde caption ekleyin. ASS zamanlaması sahne içindeki kelime sayısına göre yaklaşık hesaplanır. safe_top, safe_bottom ve safe_right 1080×1920 tasarım koordinatlarıdır. Sayfa sesi yerel gürültüden üretilir. Ayrı anlatım için mevcut music klasöründen duyguya uygun parça ve ses kısma filtresi kullanılır. style_prompt gelecekteki görsel üretim için örnektir, kayıtlı görselleri değiştirmez.

Başarılı çalışmada render_report.json içinde status rendered olmalı. Video özeti, kare sayısı, ses farkı, tepe düzeyi, süreç belleği ve süreleri kontrol edin. quality_report.md ve preview_contact_sheet.jpg görsel incelemeye yardımcı olur. Başarısız çalışmada eski başarılı MP4 kalabilir. Her zaman son raporu kontrol edin.

## GitHub Actions

`Instagram kitap önizlemesi` yalnız workflow_dispatch ile çalışır. GitHub arayüzünden başlatmak için workflow dosyasının varsayılan dalda bulunması gerekir. Kalite, metin, dönüş süresi ve kâğıt sesi seçilir. Yalnız yayımlanmış 31. masal indirilir ve doğrulanır. Kurulum ve arşiv indirme ağ gerektirir. Render çevrimdışıdır. Dört dosya üç gün saklanır. Özel varlıkları herkese açık artifact'e koymayın.

## Kota ve devam

Üretim önbelleği minomasal_data/objects altında istek girdileri ve model ayarlarına göre ayrılır. production.json tamamlanan ve eksik sahneleri gösterir. Geçerli kart, QC, ses ve sahneleri koruyun. Günlük kota bittiğinde bekleyin. Geçici 429 için sınırlı tekrar uygulanır. RESOURCE_EXHAUSTED tek başına günlük kotayı kanıtlamaz. Sağlayıcı hesabında harcama sınırını kontrol edin. Eski üretim akışı açıkça engellenmedikçe sağlayıcılara istek gönderebilir. Ücretli kullanım izni yokken çevrimdışı bayrakları kaldırmayın. Üretime ayrıca izin verildiğinde aynı konu, aynı ayarlar ve aynı klasörle tekrar başlatmak eksik sahnelerden devam eder. Var olan sürüm 5 klasörlerini yeni üretim için otomatik eşleştirmez. Elinizde tam klasör varsa doğrudan kitap komutunu kullanın.

Devre dışı günlük iş akışında çalıştırmalar arası devam için GitHub Actions Secrets bölümünde güçlü, bağımsız MINOMASAL_CACHE_KEY gerekir. Anahtarı koda veya sohbete yazmayın. Bu seçenek GnuPG ile şifrelenmiş geçici Actions cache kullanır. Silinme ve kota sınırları nedeniyle arşiv yedeği olarak kullanmayın. Anahtar olmadan yeni özel önbellek kaydedilmez. Eski şifreli kayıt açılmazsa işlem durur. Herkese açık depoda günlük inceleme ZIP'i otomatik yayınlanmaz.

## Yayın hazırlığı ve geri dönüş

Varsayılan MINOMASAL_INSTAGRAM_RENDER_MODE=classic. Önizleme bu seçimi değiştirmez. JSON içindeki enabled veya publish_enabled yayın yetkisi vermez. Günlük akışta ancak ayrıca onaydan sonra storybook seçin. Önce 32 numaralı kaydı platformlarda elle doğrulayın. Doğrulanmış finalin SHA-256 değeri MINOMASAL_BOOK_APPROVED_SHA256 ile eşleşmeli ve mevcut PUBLISH_ENABLED ile diğer kimlik kontrolleri geçmelidir. Yeni render farklı özet verirse tekrar inceleyin. Eksik, değişmiş veya yanlış moddaki kitaba izin verilmez. Belirsiz yayınları otomatik yeniden denemeyin. Geri dönüş için classic seçip sahnelemeyi yeniden hazırlayın ve kitap onayını kaldırın. Eski yayın defterini silmeyin.
