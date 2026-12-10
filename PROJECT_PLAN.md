# Airspace Scenario Lab — LLM-Assisted Low-Altitude Route Network Design

**Amaç.** Singapur için geliştirilmiş bitirme projesinin rota ağını, doğal dille kısıt girilebilen ve sonuçların haritada incelenebildiği bir simülasyona dönüştürmek. Portföy teslimi canlı demo, tekrar çalıştırılabilir model değerlendirmesi ve ölçümleriyle birlikte yayınlanmış bir uygulama olacak.

**V1 kapsamı.** Tek kalkış–varış çifti, bir gürültü hedefi ve en kısa rotaya göre azami ek mesafe yüzdesi. Kullanıcı formdan veya Türkçe ve İngilizce metinle aynı senaryoyu oluşturur. Harita en kısa rotayı ve sınır içinde daha düşük gürültü skorlu bir seçenek varsa bu seçeneği gösterir. Takip isteği, onaylanmış senaryonun mesafe sınırını değiştirir.

## Step 0 — Demo sözleşmesi ve arşiv doğrulaması

**Durum.** Step 5 tamamlandı. Gemini 3.5 Flash-Lite LLM ile `route-intent-baseline-v0` yayın adayı olarak seçildi. Step 6’nın yerel Docker doğrulaması ve ilk GitHub Actions CI koşusu geçti. Cloud Run dağıtımı bekliyor.

- [x] Demo akışını sabitle. “V7’den D3’e, en kısa rotadan en fazla %10 uzun, daha düşük gürültü skorlu bir rota bul.” Takip isteği “Sınırı %5’e indir.”
- [x] [Kenar tablosunu](C/Graph2/2018_114.txt) ve [koordinat tablosunu](Python/Outputs/all_points.txt) başlangıç veri sürümü olarak seç. 114 kayıtlı konum, beş katman ve 2.018 yönlü kenar var. Kenarlardaki konum kimlikleri koordinat dosyasında doğrulandı. Ham graf 7 kalkış ve 12 teslimat noktası arasındaki 84 çiftin tamamını bağlıyor.
- [x] Arşivdeki [C katalog eşleşmesini](C/Algorithm/yen_singapur_original.c#L1639) doğrula. `V7` ve `D3` önerilen arayüz etiketleri. Bunlar sırasıyla `(düğüm 6, katman 0)` ve `(düğüm 9, katman 1)`.
- [x] Başlangıç ortamını kaydet. Varsayılan PATH sürümlerine ek olarak yerelde Python 3.13 ve Node.js 24 bulundu. Docker ve `gcloud` PATH üzerinde bulunamadı.
- [x] [Özgün Git reposunu](https://github.com/Murathanakman/RouteNetwork-in-LowAltitudeAirspace) arşiv klasörüne bağla. Yerel `airspace-scenario-lab` dalı, özgün `origin/main` geçmişinden başlıyor.
- [x] Arşiv verisinin yeniden dağıtım koşulları belgelenmediği için dağıtım imajına ayrı `singapore-synthetic-v1` grafı ve Natural Earth kıyı çizgisi konuldu. Arayüz sentetik grafın sürümünü gösteriyor. [Veri kaynakları ve atıf](docs/deployment.md#deployment-data)

### Demo kabul verisi

Bu değerler arşiv grafı üzerinde bağımsız aramayla hesaplandı. Gürültü sütunu normalize edilmiş model skorunu temsil eder.

| V7 → D3 talebi | Beklenen sonuç | Mesafe | Gürültü skoru |
| --- | --- | ---: | ---: |
| Mesafe referansı | En kısa rota | 7.680,65 m | 2,187 |
| En fazla %10 ek mesafe | En düşük skorlu rota | 8.167,76 m | 0,778 |
| En fazla %5 ek mesafe | En kısa rota gösterilir. Daha düşük skorlu ayrı bir sonuç çıkmaz. | 7.680,65 m | 2,187 |

Arşivdeki dikey kenar uzunlukları ile eski Python graf üretimindeki katman aralığı farklı. V1 haritası arşiv katman kimliklerini kullanacak. QGIS’ten grafı yeniden üretme doğrulaması ayrı bir proje adımıdır.

## Step 1 — Uygulama iskeleti ve veri sürümü

- [x] FastAPI ve React/TypeScript bağımlılıklarını kilitledik. [Geliştirme ve test komutları](README.md#run-locally) temiz ortamda doğrulandı.
- [x] [Graf manifesti](data/graph_manifest.json) `singapore-graph2-v1` sürümünü, kaynakları ve SHA-256 değerlerini kaydediyor. API, koordinatları EPSG:3414’ten EPSG:4326’ya dönüştürüyor ve tek bir kalkış ve varış kataloğu sunuyor.
- [x] Graf okuyucusu yönlü kenarları, katmanları ve koordinat referanslarını doğruluyor. Sıfır gürültü skorlu kenarlar korunuyor. Beş API testi, dört web testi, web derlemesi ve yerel API–web bağlantı testi geçti.

**Bitiş ölçütü.** Temiz kurulumdan graf yüklenir, beklenen boyutlar ve demo noktaları otomatik testle doğrulanır.

## Step 2 — Kesin rota hesabı ve API

- [x] [Deterministik Python çözücüsü](apps/api/airspace_api/routing.py) en kısa mesafeyi referans alıyor. En düşük gürültü skorunu bulmak için mesafe ve skor bakımından baskın olmayan adayları takip ediyor. Eşit skorda kısa rotayı seçiyor.
- [x] [`POST /api/compare`](README.md#compare-routes) rota geometrilerini, toplamları, uygulanan sınırı ve graf sürümünü döndürüyor. API, dönen kenarları grafla karşılaştırıp sürekliliği, metrikleri ve mesafe sınırını yeniden doğruluyor.
- [x] Küçük test grafında tüm yolları sayarak çözücüyü doğruladık. V7 → D3 için %10 ve %5 sonuçları otomatik testlerde sabitlendi. Tam sınır, bilinmeyen konum, bağlantısız hedef, sıfır skorlu kenar ve tutarsız motor çıktısı kontrolleriyle toplam 21 backend testi geçti.

**Bitiş ölçütü.** Demo tablosu API üzerinden yeniden üretilir. Daha iyi alternatif bulunamaması, erişilemeyen hedef ve arama hatası ayırt edilir. Testlerde gösterilen her rota mesafe sınırını karşılar.

## Step 3 — Form ve haritalı karşılaştırma

- [x] Form kalkış, varış ve ek mesafe yüzdesini `/api/compare` üzerinden işliyor. MapLibre arşivdeki Singapur kıyı çizgisi üzerinde rotaları ayrı çizgi stilleriyle gösteriyor. Kartlarda mesafe, gürültü skoru, fark ve uygulanan sınır var.
- [x] [Chrome kabul testi](apps/web/e2e/route-comparison.spec.ts) gerçek API yanıtlarını, %10 sınırında çizilen iki rotayı, %5 sınırında çizilen tek rotayı ve negatif değerin geçersizliğini doğruluyor. Akış yerelde bir LLM API anahtarı gerektirmeden çalışıyor.

**Bitiş ölçütü.** Uygulama formdan gerçek hesaplama yapar. Kullanıcı hangi rotanın neden gösterildiğini harita ve karşılaştırma kartından takip edebilir.

## Step 4 — Doğal dil ve karar izi

- [x] [`POST /api/interpret`](apps/api/airspace_api/interpret.py) Gemini’yi kullanıyor. API tek çağrıda hazır senaryo, netleştirme veya desteklenmeyen istek sonucu üretiyor.
- [x] Doğrulanan metin kesitleri düzenlenebilir yorum kartındaki alanlara bağlanıyor. Kullanıcı öneriyi onaylayınca uygulama `/api/compare` çağrısı yapıyor.
- [x] [Chrome kabul testleri](apps/web/e2e/interpretation.spec.ts), İngilizce ve Türkçe isteklerin aynı senaryoya çevrildiğini, “%5’e indir” isteğinin V7 ve D3’ü koruduğunu ve model hatasında manuel formun çalıştığını doğruluyor. Canlı sağlayıcı ölçümü, API anahtarıyla Step 5’te yapılacak.

**Bitiş ölçütü.** Eşdeğer Türkçe, İngilizce ve form sorguları aynı rota sonucunu verir. Geçersiz senaryo çözüm adımına ulaşmaz. Takip isteğinde kalkış ve varış korunur, model hatasında form çalışır.

## Step 5 — Gemini prompt değerlendirmesi

- [x] [50 etiketli isteği](evals/route_intent_holdout.jsonl), geliştirme örneklerinden ayrı 25 Türkçe–İngilizce çift olarak hazırladık. Set açık kısıt, belirsizlik, düzeltme, yüzde biçimleri ve önceki senaryoya gönderme örnekleri içeriyor.
- [x] [Değerlendirme çalıştırıcısı](evals/README.md) iki Gemini promptunu aynı şema, katalog ve çözümleyiciyle işliyor. Alan eşleşmesini, yanlış `ready` oranını, netleştirmeyi, p95 gecikmeyi, token kullanımını ve tahmini maliyeti raporluyor.
- [x] Gemini 3.5 Flash-Lite ile iki promptu da 50 istekte ölç ve sonuçları kaydet.
- [x] Sağlayıcı hatalarını incele ve tam sette yayın koşullarını geçen Gemini promptunu doğrula.
- [x] Seçilen promptu varsayılan yap. Canlı Gemini ile `/api/interpret` ve `/api/compare` akışı, V7 → D3 için %10’da iki rota ve `%5’e indir` takip isteğinde bir rota verdi.

İlk canlı koşuda temel prompt 23, örnekli prompt 32 tam eşleşme verdi. Sırasıyla 27 ve 17 sağlayıcı hatası gözlendi. İki promptun da yanıt üretebildiği 16 isteğin tümü eşleşti. Her iki yapılandırma da yayın için gereken sıfır sağlayıcı hatası koşulunu karşılayamadı. Hata aşamasını kaydeden altı çağrılık tekrar testinde beş tam eşleşme ve Gemini’den bir HTTP 503 yanıtı görüldü.

İlk yeniden deneme politikası, HTTP 503 için 12 saniyelik toplam süre içinde bir ek denemeye izin verdi. Bu koşuda yeniden deneme 19 çağrıyı toparladı. Temel ve örnekli promptların her biri 44/50 tam eşleşme verdi ve yanlış `ready` kararı gözlenmedi. Temel promptta beş zaman aşımı, örnekli promptta üç zaman aşımı ve üç HTTP 503 kaldı.

Önceki hatalardan seçilen altı istek iki promptla ve 12 saniyelik eski sınırla tekrar ölçüldü. Zaman aşımı tekrarlanmadı. Bir çağrıda ilk deneme 823 ms, bekleme 1.172 ms ve ikinci deneme 628 ms sürdü. Gemini iki denemede de HTTP 503 verdi. Yeni ortak politika çağrı başına 30 saniye, deneme başına 10 saniye ve en fazla üç HTTP denemesiyle sınırlı. Rapor her denemenin süresini, sonucu ve yeniden deneme beklemelerini kaydediyor.

Nihai canlı koşuda Gemini 3.5 Flash-Lite ile her prompt 50 istekte 48 tam eşleşme verdi. 16 yerel deneme zaman aşımının 11’i ilk, dördü ikinci, biri üçüncü denemedeydi. Bu zaman aşımları 15 isteği etkiledi ve bunların 14’ü sonraki denemede yanıt aldı. Temel promptta 0/27, örnekli promptta 0/26 yanlış `ready` kararı vardı. Temel prompt sıfır kalıcı sağlayıcı hatasıyla yayın ölçütünü geçti. Örnekli promptta bir kalıcı zaman aşımı kaldı. Seçilen `route-intent-baseline-v0` için p95 süre 23,1 saniyeydi. Tam koşu `cd apps/api && python -m airspace_api.evaluate` ile tekrarlanabilir.

**Bitiş ölçütü.** İki promptun canlı sonuçları ve seçimin gerekçesi kayıtta. Önerilen prompt 50 isteğin tamamında sıfır yanlış `ready` kararı ve sıfır sağlayıcı hatasıyla çalışır.

## Step 6 — Bulut dağıtımı ve yayın doğrulaması

- [x] React, FastAPI ve doğrulanmış demo grafını tek Docker imajına paketle. Yerel ARM64 ve Linux AMD64 imajlarını derle ve çalıştır.
- [x] Sağlık kontrolü, sınırlı Gemini çağrıları ve yapılandırılmış logları ekle. Gemini anahtarı yokken ve kota dolduğunda manuel karşılaştırmanın çalıştığını doğrula.
- [x] GitHub Actions CI, özel staging ve imaj özetiyle production terfisi iş akışlarını hazırla. Söz dizimini ve trafik geri dönüşü mantığını yerelde doğrula. [Dağıtım kılavuzu](docs/deployment.md)
- [ ] Google Cloud projesini ve Secret Manager’ı yapılandır. İmajı Artifact Registry’ye yükle, özel staging’e dağıt ve aynı özeti production’a terfi ettir.
- [ ] Canlı HTTPS adresinde haritayı, doğal dili, %10 → %5 akışını ve manuel formu doğrula. Önceki revizyona dönüşü staging’de prova et ve sıcak isteklerin p95 süresini örnek sayısıyla kaydet.

Chrome, yerel konteynerde %10’da iki rota ve %5’te tek rota çizdi. Yerel Linux AMD64 imajında canlı Gemini istekleri aynı akışı doğruladı. Bu koşuda 30 sıcak manuel karşılaştırmada istemci p95 değeri 5,54 ms idi. GitHub Actions’ta backend, frontend ve AMD64 konteyner kontrolleri geçti. [İlk CI koşusu](https://github.com/Murathanakman/RouteNetwork-in-LowAltitudeAirspace/actions/runs/48379729709)

**Bitiş ölçütü.** Çalışan URL, başarılı staging ve yayın kontrolleri, kaydedilmiş ölçümler ve denenmiş geri dönüş var.

## Step 7 — Portföy ve mülakat teslimi

- [x] [İngilizce portföy README’sine](README.md) LLM entegrasyonunu, prompt engineering deneyini, yerel Docker demosunu, tezle ilişkiyi, mimariyi, veri atıflarını ve doğrulanmış CI sonucunu ekle.
- [x] CV başlığında ve İngilizce mülakat özetinde LLM’i açıkça adlandır. CV maddelerinde 50 istekli prompt değerlendirmesini, %96 tam eşleşmeyi ve Docker, GitHub Actions ile tamamlanan dağıtım hazırlığını belirt.
- [x] 72 saniyelik yerel demo kaydında Singapur’un 3B haritasını, tez arşivindeki beş irtifa katmanını ve rota üzerindeki noktalarla bağlantılı irtifa profilini göster. Gemini’nin İngilizce isteği ve Türkçe takip isteğini yorumladığı akışta V7 → D3 için %10’da iki, %5’te tek rota çizildi. Yerel kayıt `demo/airspace-scenario-lab-3d-demo.mp4` dosyasında.
- [ ] Cloud Run yayını hazır olduğunda canlı demo bağlantısını ekle ve yayın akışını kontrol et.

**Projenin bitiş ölçütü.** Bir ziyaretçi demo akışını tek başına çalıştırabiliyor, bir mühendis sonuçları ve model karşılaştırmasını tekrar üretebiliyor, sen de rota hesabı ile LLM yorumunun farklı hata türlerini mülakatta somut bir örnekle açıklayabiliyorsun.
