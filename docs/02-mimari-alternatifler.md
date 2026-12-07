# Adım 2: Projeyi Büyütme Alternatifleri (Sade Karşılaştırma)

Şu an elinizde çalışan en sade yapı var: **Tek bir Python dosyası (`mvp_collector.py`) + PostgreSQL**.
İhtiyacınız büyüdüğünde sistemi adım adım şu 4 mimariden birine taşıyabilirsiniz.

---

## Önce Ne Yapıyoruz?

Erken aşamada sistemi gereksiz yere karmaşıklaştırmamak için, hangi ölçekte hangi mimarinin mantıklı olduğunu netleştiriyoruz.

| Mimari | Ne Zaman Seçilir? | Artıları | Eksileri |
| :--- | :--- | :--- | :--- |
| **1. Tek Script + Cron / Task Scheduler** *(Şu anki yapı)* | 1–3 vCenter, < 1.500 VM, günlük veya 15 dk'da bir toplama | Kurulumu ve anlaması çok kolay, en düşük RAM tüketimi | Kod büyüyünce tek dosya uzar; hedefler sırayla taranır |
| **2. Modüler Paket (`config`, `collector`, `db`) + `systemd` / `APScheduler` / Docker** | 2–10 vCenter; Host, Datastore, değişiklik geçmişi eklendiğinde | Bakımı ve test etmesi kolay; çoğu şirket için en dengeli yapı | Dosya sayısı artar, paket düzeni kurmak gerekir |
| **3. Kuyruklu / Worker Mimari (`Celery` / `RQ` + Redis)** | 10+ vCenter, 10.000+ VM, aynı anda paralel tarama gerektiğinde | Bir vCenter yavaşlasa diğerleri beklemez; otomatik tekrar deneme vardır | Ekstra bileşen (Redis) ve izleme yükü getirir |
| **4. API + Arayüz (`FastAPI` + Grafana)** | Envanteri başka ekiplere (NOC, raporlama, otomasyon) açmak istediğinizde | Kullanıcılar vCenter'ı yormadan PostgreSQL üzerinden hızlı sorgu atar | Yetkilendirme (kullanıcı girişi/API anahtarı) ve ekran bakımı gerekir |

---

## Sonra Nasıl Yapıyoruz? (Önerilen İlerleme Sırası)

1. **Bugün (Seviye 1):** `mvp_collector.py` dosyasını Linux'ta `cron`/`systemd`, Windows'ta Task Scheduler ile çalıştırın.
2. **İhtiyaç artınca (Seviye 2):** Tek dosyayı 4 küçük klasöre bölün:
   ```text
   proje/
   ├── config.py      # .env okuma ve SSL ayarları
   ├── db.py          # PostgreSQL bağlantı ve SQL yazma
   ├── collector.py   # pyVmomi ile vCenter'dan veri çekme
   └── main.py        # Hepsini sırayla çağıran ana dosya
   ```
3. **Çok vCenter olunca (Seviye 3):** `RQ` veya `Celery` ile her vCenter'ı ayrı bir iş (job) olarak paralel tarayın.
4. **Rapor / Arayüz istenince (Seviye 4):** Grafana'yı doğrudan PostgreSQL'e bağlayarak kod yazmadan hazır paneller oluşturun; dış sistemler için `FastAPI` ile salt-okunur bir `/vms` ucu ekleyin.

---

## Sonra Nasıl Doğrularız?

Bir üst mimariye geçme zamanının geldiğini şu 3 basit işaret gösterir:
- `python mvp_collector.py` çalışması 1–2 dakikadan uzun sürmeye başladıysa -> Önce [examples/property_collector_fast.py](../examples/property_collector_fast.py) hızlandırmasına, yetmezse **Seviye 3 (Worker)** yapısına geçin.
- `mvp_collector.py` 300–400 satırı aşıp okunması zorlaştıysa -> **Seviye 2 (Modüler paket)** yapısına bölün.
- Başka ekipler sizden sürekli "hangi VM'de kaç CPU var, Excel atar mısın?" diye istiyorsa -> **Seviye 4 (Grafana / FastAPI)** ekleyin.
