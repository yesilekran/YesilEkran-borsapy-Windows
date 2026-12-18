TradingView alternatifi: Borsa İstanbul için canlı veri, gelişmiş grafikler ve indikatör tarayıcı. BIST hisselerini takip edin, indikatörlerinizi çalıştırın, tek tıkla tüm piyasayı tarayın.

Veri çekme kaynağı: borsapy (https://github.com/saidsurucu/borsapy)

# YeşilEkran-borsapy

- Ücretsiz
- Canlı grafikler  (hacim  verisi dahil)
- Sınırsız indicator
- Sınırsız izleme listesi
- İndicator Taraması tüm zaman dilimlerinde
- Tradingview'e göre 10 kat hızlı arayüz

<img width="1846" height="981" alt="image1" src="https://github.com/user-attachments/assets/2364d37d-8ce5-47c6-a794-1f6db7dbb1cd" />
<img width="1846" height="981" alt="image2" src="https://github.com/user-attachments/assets/ef75d72e-ff3e-4b1c-9186-0cbfd5c03c00" />
<img width="1844" height="979" alt="image3" src="https://github.com/user-attachments/assets/89904d80-a0b1-454e-afc3-7174964ee463" />

Pine Script v6 grafik ve indikatör çalışma ortamı. borsapy (TradingView),
Binance, demo verisi veya CSV dosyaları üzerinden fiyat grafikleri
görüntüleyebilir; Pine Script kodlarını düzenleyip çalıştırabilir ve
izleme listelerindeki sembollerde sinyal taraması yapabilirsiniz.

# Veri kaynağı: borsapy (TradingView)
Veriler [borsapy](https://github.com/saidsurucu/borsapy) kütüphanesi üzerinden gelir. **Hesap, şifre, captcha veya SMS gerekmez**; uygulama açılınca doğrudan grafik ekranı gelir.

- BIST hisse/endeks verisi varsayılan olarak TradingView'de **~15 dakika gecikmelidir**.
- Canlı tik akışı yalnızca BIST hisse ve endeksleri içindir. Döviz/emtia/kripto grafikleri geçmiş veriden yüklenir (yeniden yüklemede güncellenir).
- Gün içi geçmişin derinliği TradingView sınırlarına bağlıdır (varsayılan en çok 4000 mum/sembol; `BORSAPY_MAX_BARS` ile değişir).

### Gerçek zamanlı veri (isteğe bağlı)
TradingView hesabınızda BIST gerçek zamanlı veri paketi varsa tarayıcıdan `sessionid` ve `sessionid_sign` çerezlerini alın ve şunlardan birini yapın:
- ortam değişkenleri: `BORSAPY_TV_SESSION`, `BORSAPY_TV_SESSION_SIGN`
- ya da uygulama klasörüne `tradingview_auth.json` koyun: `{"session": "...", "session_sign": "..."}`

Kaynaktan derlemek için (yalnızca geliştirici): `build.bat`. **Python 3.10–3.13** gerekir (3.14/3.15'te bazı paketler henüz uyumlu değil); birden fazla Python kuruluysa betik uygun olanı kendisi seçer, bağımlılıklar kendi sanal ortamına kurulur.

# borsapy
Veri bağlantısı için bu github projesinden yararlanılmıştır, proje tarafıma ait değildir: https://github.com/saidsurucu/borsapy

> **Sorumluluk Reddi / Disclaimer**
>
> borsapy yalnızca kişisel kullanım ve eğitim amaçlıdır; ticari yazılım ürünleri, ticari hizmetler veya herhangi bir ticari
> amaçla kullanılamaz (ticari kullanım için Borsa İstanbul'dan lisans alınmalıdır). YeşilEkran-borsapy'nin borsapy ile kullanımı da aynı
> koşullara tabidir. Erişilen veriler Borsa İstanbul, TradingView ve ilgili veri sağlayıcılarına aittir; resmi bir API değildir.
>
> borsapy is for personal and educational use only; it cannot be used for commercial software products, services or any
> commercial purposes. The data belongs to Borsa Istanbul, TradingView and the relevant data vendors.

## Özellikler

### Grafik ve fiyat verileri

-   **Birden fazla veri kaynağı:**
    -   borsapy --- TradingView üzerinden BIST, döviz, emtia ve kripto verisi
    -   Binance canlı verisi
    -   Uygulama içi demo verisi
    -   CSV dosyasından geçmiş fiyat verisi
-   **Sembol seçimi:** Sembol girerek ilgili grafiği yükleme.
-   **Zaman dilimleri:** 1, 3, 5, 15 ve 30 dakika; 1, 2 ve 4 saat; 1
    gün, 1 hafta, 1 ay ve 3 ay. Tümü tek menüde toplanır; menüdeki yıldızla
    istediğiniz zaman dilimlerini üst çubuğa favori olarak ekleyebilirsiniz.
-   **Grafik türleri:** Mum, boş mum, OHLC, çizgi ve alan grafiği.
-   **Logaritmik fiyat ölçeği:** Fiyat eksenini logaritmik ölçekte
    görüntüleme.
-   **Grafik gezinme:** Son mumlara gitme, grafikte
    yakınlaştırma/kaydırma ve imleçle kesişim çizgilerini kullanma.
-   **Canlı veri göstergesi:** borsapy bağlantısının ve son
    fiyat/değişim bilgisinin görüntülenmesi.
-   **Geçmiş veriyi tamamlama:** Grafikte sola kaydırıldıkça
    daha eski mumların yüklenmesi.

### Pine Script editörü

-   Uygulama içinde kod yazma ve düzenleme alanı.
-   Sözdizimi renklendirmesi ve satır numaraları.
-   Pine Script kodunu grafikte çalıştırma ve indikatör olarak ekleme.
-   Hazır örnek scriptler.
-   Kullanıcı scriptlerini kaydetme, yeniden açma ve silme.
-   `.pine` dosyalarını içe aktarma ve scriptleri `.pine` olarak dışa
    aktarma.
-   `Ctrl + S` ile kaydetme ve `Ctrl + Enter` ile çalıştırma
    kısayolları.
-   Hataların ve çalışma mesajlarının editör altındaki konsolda
    gösterilmesi.
-   Script giriş parametrelerini uygulama üzerinden düzenleme.

> **Pine Script uyumluluğu:** Uygulama kendi içinde Pine Script v6
> sözdizimi ve çalışma zamanı yorumlayıcısı içerir. Desteklenen dil
> yapıları ve grafik fonksiyonları uygulamanın yorumlayıcısıyla
> sınırlıdır; TradingView ile tüm özelliklerde birebir uyumluluk garanti
> edilmez.

### İndikatörler

-   Birden fazla indikatörü aynı grafiğe ekleme.
-   Fiyat grafiği üzerinde (overlay) veya ayrı panelde indikatör
    görüntüleme.
-   İndikatörleri gösterme/gizleme.
-   İndikatör ayarlarını ve giriş değerlerini düzenleme.
-   İndikatörleri grafikten kaldırma.
-   Çizgi, histogram, sütun, alan, işaret ve benzeri desteklenen çizim
    türleri.
-   Yatay çizgiler, dolgular, mum çizimleri, şekiller, etiketler,
    çizgiler, kutular, tablolar ve çoklu çizgiler gibi desteklenen
    grafik nesneleri.
-   Açık ve koyu tema.

### İzleme listesi

-   İzleme listesini açıp kapatma.
-   borsapy sembol listelerini (BIST 30/50/100, tüm hisseler, endeksler, döviz/emtia) kullanma.
-   CSV dosyalarının bulunduğu klasörü seçerek klasördeki sembolleri
    izleme listesine alma.
-   BIST 30, BIST 50, BIST 100, tüm hisseler ve endeks grupları.
-   Özel izleme listesi oluşturma, yeniden adlandırma ve silme.
-   Sembol arama.
-   İsme veya fiyat değişimine göre sıralama.
-   Sinyal üreten sembolleri öne çıkaracak şekilde sıralama.
-   İzleme listesini yenileme.
-   Sembol seçerek grafiğini açma.

### Toplu sinyal taraması

-   İzleme listesindeki sembolleri seçilen script ile toplu tarama.
-   Editördeki scripti veya grafiğe eklenmiş bir indikatörü tarama için
    seçme.
-   `alertcondition()` ve `alert()` çağrılarını tarama.
-   Son kaç mumun kontrol edileceğini belirleme.
-   Sinyal veren sembolleri, sinyal başlıklarını, tarihleri, kapanış
    fiyatlarını ve mesajları listeleme.
-   Sinyal üretmeyen sembolleri ve tarama sırasında oluşan hataları
    raporlama.
-   Tarama sonucunu panoya kopyalama veya `.txt` dosyası olarak
    kaydetme.
-   Tarama ilerlemesini ve tamamlanma durumunu görüntüleme.

### Görünüm ve kullanıcı tercihleri

-   Açık/koyu tema arasında geçiş.
-   Grafik, editör ve izleme listesi panellerini açıp kapatma.
-   Editör panelinin genişliğini ayarlama.
-   Sembol, zaman dilimi, grafik türü, tema, veri kaynağı ve çeşitli
    arayüz tercihlerinin tarayıcıda saklanması.

## Veri ve çalışma notları

-   borsapy veri kaynağı, uygulamanın yerel yardımcı sunucusu üzerinden
    çalışır; giriş gerektirmez.
-   Canlı fiyat akışı bağlantısı kesilirse uygulama bağlantıyı
    yeniden kurmayı dener.
-   CSV ile veri yüklemek için uygun biçimde düzenlenmiş geçmiş fiyat
    dosyası seçilmelidir.
-   Demo veri kaynağı, gerçek piyasa verisi yerine örnek grafik verisi
    üretir.
-   Toplu tarama, seçilen scriptte `alertcondition()` veya `alert()`
    çağrısı bulunmasını gerektirir.

## Kısayollar

  Kısayol                     İşlev
  --------------------------- ---------------------------------
  `Ctrl + S`                  Scripti kaydet
  `Ctrl + Enter`              Scripti çalıştır
  `Enter` (sembol alanında)   Grafiği yükle
  `Esc`                       Açık iletişim penceresini kapat

------------------------------------------------------------------------
