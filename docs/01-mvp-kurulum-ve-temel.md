# Adım 1: Kurulum Yolları (Docker vs Docker'sız) ve Minimum Çalışan Temel (MVP)

Bu rehber, VMware/PostgreSQL otomasyonuna **yeni başlayan biri** için sıfırdan ve sade biçimde hazırlanmıştır. Kurulum tamamen **iki ayrı yola** bölünmüştür; ihtiyacınıza uyan tek yolu takip etmeniz yeterlidir.

---

## Bölüm 1: Başlamadan Önce 5 Temel Kavram

| Kavram | Sade Açıklama |
| :--- | :--- |
| **`vcsim`** | Gerçek bir vCenter sunucusu ~14 GB RAM ister. `vcsim`, VMware'in geliştirdiği ve sadece ~50 MB RAM kullanarak **gerçek vCenter gibi davranan** hafif bir sahte (simülasyon) sunucudur. |
| **`pyVmomi`** | Python'un vCenter ile konuşmasını sağlayan resmi kütüphanedir. `vcsim` de gerçek vCenter ile aynı dili (HTTPS `/sdk`) konuştuğu için aynı kod ikisiyle de çalışır. |
| **`mo_id`** | vCenter'ın her sanal makineye verdiği sabit kimlik numarasıdır (ör. `vm-21`). VM'in adı değişse bile `mo_id` aynı kalır; bu yüzden veritabanında VM'i bu kimlikle tanırız. |
| **`.env` dosyası** | Veritabanı adresi ve parolalar gibi gizli bilgilerin tutulduğu metin dosyasıdır. Python kodunun içine parola yazılmaz. |
| **`UPSERT`** | "Kayıt yoksa **ekle** (`INSERT`), zaten varsa **güncelle** (`UPDATE`)" demektir. Kodu 10 kez çalıştırsanız da aynı VM tabloda 10 kez çoğalmaz. |

---

## Bölüm 2: Ortak Python Kurulumu (Her İki Yol İçin Aynı!)

Hangi yolu seçerseniz seçin, Python tarafı **birebir aynıdır**. [mvp_collector.py](../mvp_collector.py) ve [examples/](../examples/) altındaki betikler ortam fark etmeksizin aynı şekilde çalışır.

```powershell
# Windows PowerShell (proje klasörünün içinde)
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

```bash
# Linux / macOS (proje klasörünün içinde)
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Şimdi aşağıdaki **Yol 1** veya **Yol 2** bölümlerinden size uygun olan **sadece birini** uygulayın.

---

## Bölüm 3: Yol 1 — Docker Gerektiren Yol (Hızlı İzole Lab)

### Ne Zaman Seçilir?
- Kendi bilgisayarınızda PostgreSQL kurmakla uğraşmadan 2 dakikada deneme/öğrenme ortamı açmak istiyorsanız.
- Bilgisayarınızda Docker Desktop (Windows/macOS) veya Docker Engine (Linux) kuruluysa.
- İşiniz bitince tek komutla tüm test ortamını tertemiz silmek istiyorsanız.

### Nasıl Kurulur, Başlatılır, Kapatılır ve Temizlenir?

`.env` dosyasındaki varsayılan değerler **Yol 1 için zaten hazırdır** (ekstra düzenleme gerekmez).

```powershell
# 1) vcsim + PostgreSQL konteynerlerini arka planda başlat
# (İlk açılışta sql/01_schema.sql ve sql/02_seed_targets.sql otomatik yüklenir!)
docker compose up -d

# 2) Python toplayıcıyı önce test (dry-run), sonra gerçek modda çalıştır
python mvp_collector.py --dry-run
python mvp_collector.py
```

**Günlük Kullanım — Kapatma ve Lab Verisini Temizleme:**

| İşlem | Komut | Ne Yapar? |
| :--- | :--- | :--- |
| **Durumu gör** | `docker compose ps` | `vcsim` ve `postgres` konteynerlerinin ayakta olup olmadığını gösterir. |
| **Geçici durdur** | `docker compose stop` | Konteynerleri durdurur; **veritabanındaki veriler korunur**. |
| **Tekrar başlat** | `docker compose start` | Durdurulmuş konteynerleri eski verileriyle geri açar. |
| **Konteynerleri kaldır** | `docker compose down` | Konteynerleri siler ama veritabanı disk hacmi (`pgdata_lab`) kalır. |
| **Tamamen sıfırla (Temizle)** | `docker compose down -v` | Konteynerleri **ve tüm lab veritabanını (`-v`) tamamen siler**. Tekrar `up -d` yapıldığında tertemiz başlar. |

### Nasıl Doğrularız? (Yol 1)

```powershell
# 1) Konteynerler çalışıyor mu?
docker compose ps

# 2) PostgreSQL'e VM kayıtları yazılmış mı?
docker exec -it vc-lab-postgres psql -U inventory_app -d vcenter_lab -c "SELECT mo_id, name, power_state, num_cpu, memory_mb FROM inventory_vms ORDER BY mo_id;"

# 3) Örnek ek betiklerin de aynı ortamda çalıştığını test et
python examples/property_collector_fast.py
python examples/reconciliation_and_events.py
```

---

## Bölüm 4: Yol 2 — Docker Gerekmeyen Yol (Doğrudan Host / Kurumsal Ortam)

### Ne Zaman Seçilir?
- Çalıştığınız sunucuda/bilgisayarda Docker kurulu değilse veya kurumsal güvenlik gereği Docker yasaksa.
- Donanımınız kısıtlıysa (Docker Desktop RAM tüketimi istemiyorsanız).
- **Gerçek / kurumsal bir PostgreSQL sunucusuna ve gerçek bir vCenter'a** doğrudan bağlanacaksanız.

### Nasıl Kurulur ve Çalıştırılır?

#### 4.1. Veritabanını Hazırlama (Ayrı / Kurumsal PostgreSQL)
PostgreSQL yöneticisinin sizin için bir veritabanı (`vcenter_prod` veya `vcenter_lab`) ve kullanıcı (`inventory_app`) açtığını varsayıyoruz. Şemayı bir kez yükleyin:

```bash
# Linux veya Windows (psql kuruluysa; <PG_SUNUCU> yerine sunucu adresini yazın)
psql -h <PG_SUNUCU> -U inventory_app -d vcenter_prod -f sql/01_schema.sql
```

> **Sadece Docker'sız yerel lab yapmak istiyorsanız:** [github.com/vmware/govmomi/releases](https://github.com/vmware/govmomi/releases) adresinden tek dosya `vcsim.exe` (Windows) veya `vcsim` (Linux) indirip `.\vcsim.exe -l 127.0.0.1:8989 -vm 4` komutuyla çalıştırabilir ve `sql/02_seed_targets.sql` dosyasını yükleyebilirsiniz.

#### 4.2. `.env` ve Hedef Tablosunu Ayarlama
1. `.env` dosyasını açıp kurumsal PostgreSQL ve vCenter parolanızı yazın:
   ```dotenv
   PGHOST=pg-sunucu.sirket.local
   PGPORT=5432
   PGDATABASE=vcenter_prod
   PGUSER=inventory_app
   PGPASSWORD=guclu_db_parolasi
   PGSSLMODE=verify-full
   PGSSLROOTCERT=/etc/ssl/certs/pg-ca.pem

   VCENTER_PROD_PASS=salt_okunur_vcenter_parolasi
   ```
2. Veritabanındaki `vcenter_targets` tablosuna hedefinizi ekleyin:
   ```sql
   INSERT INTO vcenter_targets (
       name, host, port, username, password_env_key,
       verify_ssl, ca_bundle_path, is_enabled
   )
   VALUES (
       'prod-vcenter', 'vcenter.sirket.local', 443,
       'svc-readonly@vsphere.local', 'VCENTER_PROD_PASS',
       TRUE, '/etc/ssl/certs/sirket-vcenter-ca.pem', TRUE
   );
   ```

#### 4.3. Otomatik Çalıştırma (Servis / Zamanlayıcı Kurgusu)

**Seçenek A — Linux (`cron` — En Sade Yöntem):**
```bash
# crontab -e ile her 15 dakikada bir çalıştırma:
*/15 * * * * cd /opt/vcenter-inventory && /opt/vcenter-inventory/.venv/bin/python mvp_collector.py >> /var/log/vcenter-inv.log 2>&1
```

**Seçenek B — Linux (`systemd` Service + Timer — Önerilen Kurumsal Yöntem):**
`/etc/systemd/system/vcenter-inv.service`:
```ini
[Unit]
Description=vCenter Envanter Toplayicisi
After=network-online.target

[Service]
Type=oneshot
User=invapp
WorkingDirectory=/opt/vcenter-inventory
ExecStart=/opt/vcenter-inventory/.venv/bin/python /opt/vcenter-inventory/mvp_collector.py
```
`/etc/systemd/system/vcenter-inv.timer`:
```ini
[Unit]
Description=vCenter Envanterini Her 15 Dakikada Bir Calistir

[Timer]
OnCalendar=*:0/15
Persistent=true

[Install]
WantedBy=timers.target
```
Etkinleştirme:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now vcenter-inv.timer
```

**Seçenek C — Windows (`Task Scheduler` / Görev Zamanlayıcı):**
PowerShell'i yönetici olarak açıp her 15 dakikada bir çalışan görev oluşturabilirsiniz:
```powershell
# Not: "C:\vcenter-inventory" yerine projeyi koyduğunuz kendi klasör yolunuzu yazın
$aksiyon = New-ScheduledTaskAction `
    -Execute "C:\vcenter-inventory\.venv\Scripts\python.exe" `
    -Argument "C:\vcenter-inventory\mvp_collector.py" `
    -WorkingDirectory "C:\vcenter-inventory"

$tetikleyici = New-ScheduledTaskTrigger -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Minutes 15)

Register-ScheduledTask -TaskName "vCenterEnvanterToplayici" `
    -Action $aksiyon -Trigger $tetikleyici -Description "vCenter VM envanterini PostgreSQL'e yazar"
```

### Dikkat Edilecek Ağ, TLS ve Yetki Noktaları (Yol 2)
- **Ağ / Firewall:** Collector makinesinden sadece vCenter'a **TCP 443** ve PostgreSQL'e **TCP 5432** çıkışı yeterlidir. ESXi host'lara erişim **gerekmez**.
- **TLS Sertifikaları:** Kurumsal ortamda hem `vcenter_targets.verify_ssl = TRUE` (`ca_bundle_path` ile) hem de `.env` içinde `PGSSLMODE=verify-full` kullanın.
- **Dosya Yetkileri:** `.env` dosyasında parolalar olduğu için yalnızca programı çalıştıran kullanıcı okuyabilmelidir:
  - Linux: `chmod 600 .env`
  - Windows: Dosya Özellikleri -> Güvenlik altından diğer kullanıcıların okuma iznini kaldırın.
- **En Az Yetki:** vCenter kullanıcısı mutlaka **Read-Only (Salt-Okunur)**, PostgreSQL kullanıcısı da sadece bu iki tabloda `SELECT, INSERT, UPDATE` yetkili olmalıdır (`DROP`/`TRUNCATE` yetkisi vermeyin).

### Nasıl Doğrularız? (Yol 2)

```powershell
# 1) Önce veritabanına yazmadan test çalıştırması yap (bağlantı + TLS + yetki testi)
python mvp_collector.py --dry-run

# 2) Gerçek senkronizasyonu çalıştır
python mvp_collector.py

# 3) Ek betiklerin de aynı kurumsal ortamda çalıştığını gör
python examples/property_collector_fast.py
python examples/reconciliation_and_events.py
```

Linux `systemd` zamanlayıcısını doğrulamak için:
```bash
systemctl list-timers vcenter-inv.timer
journalctl -u vcenter-inv.service -n 30 --no-pager
```

---

## Bölüm 5: Kodun İçinde Neler Oluyor? ([mvp_collector.py](../mvp_collector.py))

Kod toplam **5 küçük fonksiyondan** oluşur. Baştan sona tek tek okuduğunuzda akış şöyledir:

1. `db_baglan()` -> `.env` dosyasındaki `PGHOST`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` bilgileriyle PostgreSQL'e bağlanır.
2. `aktif_hedefleri_getir(conn)` -> `vcenter_targets` tablosundan `is_enabled = TRUE` olan satırları okur.
3. `ssl_context_olustur(verify_ssl, ca_bundle_path)` -> Sertifika doğrulamasını ayarlar (`TRUE` ise güvenli doğrulama, `FALSE` ise sadece lab modu).
4. `vcenterdan_vmleri_cek(hedef)` -> `SmartConnect` ile bağlanır, `CreateContainerView` ile VM'leri dolaşır, `only_powered_on` ve `name_filter` kurallarını uygular ve iş bitince `Disconnect(si)` ile oturumu kapatır.
5. `vmleri_veritabanina_yaz(conn, hedef_id, vmler, tum_mo_idler)` -> `INSERT ... ON CONFLICT (target_id, mo_id) DO UPDATE` ile VM'leri kaydeder, vCenter'dan silinmiş olanları `is_deleted = TRUE` işaretler.

### Kod Değiştirmeden Dinamik Test (Her İki Yolda da Çalışır)

```sql
-- Sadece açık VM'leri al (kodu açıp değiştirmenize gerek yok!)
UPDATE vcenter_targets SET only_powered_on = TRUE WHERE name = 'lab-vcsim';
```
Sonra `python mvp_collector.py` çalıştırıp çıktıda filtreden geçen sayının değiştiğini görün.
