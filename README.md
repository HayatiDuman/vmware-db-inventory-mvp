# vCenter Envanter Sistemi (Yeni Başlayanlar İçin Sade MVP)

Bu proje, bir VMware vCenter sunucusundaki sanal makineleri (VM) Python ile okuyup PostgreSQL veritabanına kaydeden **minimum ve sade** bir envanter sistemidir.

## Sistem Nasıl Çalışır? (30 Saniyede Mantık)

1. **Veritabanına hedef yazarsınız (`vcenter_targets`):** "Şu adresteki vCenter'a bağlan, sadece açık VM'leri al."
2. **Parolayı `.env` dosyasında tutarsınız:** Güvenlik için parolalar ne Python kodunda ne de veritabanında açık metin durur.
3. **Python kodunu çalıştırırsınız (`mvp_collector.py`):** Kod hedefleri veritabanından okur, vCenter'a (veya `vcsim` simülatörüne) bağlanır ve VM listesini `inventory_vms` tablosuna yazar.

> **En Önemli Kural:** Python kodları ([mvp_collector.py](./mvp_collector.py) ve [examples/](./examples/)) **hem Docker yolunda hem de Docker'sız yolda %100 aynıdır**. Değişen tek şey vCenter/PostgreSQL'in nerede çalıştığı (`.env` dosyası) ve betiğin nasıl tetiklendiğidir.

---

## İki Ayrı Çalıştırma Yolu (Hangisini Seçmelisiniz?)

| Özellik | Yol 1: Docker Gerektiren Yol (Hızlı İzole Lab) | Yol 2: Docker Gerekmeyen Yol (Doğrudan Host / Kurumsal) |
| :--- | :--- | :--- |
| **Ne zaman seçilir?** | Kendi bilgisayarınızda sıfırdan öğrenirken, hızlı test yaparken, her şeyi tek komutla temizlemek isterken. | Docker yasaksa/donanım kısıtlıysa veya gerçek/kurumsal PostgreSQL + gerçek vCenter sunucusuna bağlanırken. |
| **vCenter & PostgreSQL** | `docker-compose.yml` içindeki konteynerlerde (`vcsim` + PostgreSQL 16) çalışır. | Ayrı/kurumsal PostgreSQL sunucusu ve gerçek vCenter (veya lab için tek dosya `vcsim.exe`) kullanılır. |
| **Python Nasıl Çalışır?** | Bilgisayarınızdaki `.venv` içinden `python mvp_collector.py`. | Linux'ta `venv` + `cron`/`systemd`, Windows'ta `venv` + Task Scheduler ile `python mvp_collector.py`. |
| **Kod Değişir mi?** | **Hayır** — aynı `mvp_collector.py` ve `examples/` kullanılır. | **Hayır** — aynı `mvp_collector.py` ve `examples/` kullanılır. |

👉 **Adım adım kurulum, başlatma/temizleme ve doğrulama komutları:** [docs/01-mvp-kurulum-ve-temel.md](./docs/01-mvp-kurulum-ve-temel.md)

---

## Proje Dosyaları (Sadece Gerekli Olanlar)

| Dosya | Ne İşe Yarar? |
| :--- | :--- |
| [mvp_collector.py](./mvp_collector.py) | Ana Python programı (5 küçük fonksiyon, baştan sona Türkçe yorumlu) |
| [.env.example](./.env.example) | PostgreSQL bağlantısı ve vCenter parolalarının şablonu (`.env` olarak kopyalanır) |
| [requirements.txt](./requirements.txt) | Gerekli 3 Python paketi (`pyvmomi`, `psycopg[binary]`, `python-dotenv`) |
| [docker-compose.yml](./docker-compose.yml) | **Sadece Yol 1 (Docker Lab)** için `vcsim` + PostgreSQL konteyner tanımı |
| [sql/01_schema.sql](./sql/01_schema.sql) | Sadece 2 temel tablo: `vcenter_targets` ve `inventory_vms` |
| [sql/02_seed_targets.sql](./sql/02_seed_targets.sql) | Örnek lab kaydı + kod değiştirmeden uygulanabilen `INSERT`/`UPDATE` örnekleri |
| [sql/03_extensions_schema.sql](./sql/03_extensions_schema.sql) | *Opsiyonel (Adım 3):* Host, Datastore ve Değişiklik Geçmişi tabloları |
| [examples/property_collector_fast.py](./examples/property_collector_fast.py) | *Opsiyonel (Adım 3–4):* 1.000+ VM'de hızlı tarama örneği |
| [examples/reconciliation_and_events.py](./examples/reconciliation_and_events.py) | *Opsiyonel (Adım 3):* Değişiklik tespiti ve güncellenmeyen hedef uyarısı |

## Okuma Sırası (Ders Notları)

1. **[Adım 1 — Kurulum Yolları (Docker vs Docker'sız) ve MVP Anlatımı](./docs/01-mvp-kurulum-ve-temel.md)** *(Buradan başlayın)*
2. **[Adım 2 — Büyütme Alternatifleri (Cron, Paket, Worker, API)](./docs/02-mimari-alternatifler.md)**
3. **[Adım 3 — Eklenebilecek Modüller (Host/Datastore, Geçmiş, Hız, Uyarı)](./docs/03-ileri-moduller-ve-ozellikler.md)**
4. **[Adım 4 — Gerçek ve Kritik Üretim Ortamına Geçiş Rehberi](./docs/04-produksiyon-gecis-rehberi.md)**
