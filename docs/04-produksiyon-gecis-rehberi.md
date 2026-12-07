# Adım 4: Gerçek ve Kritik Üretim Ortamına Geçiş Rehberi

Lab (`vcsim`) ortamında sistemi öğrendikten sonra, binlerce VM'li **gerçek ve kritik bir üretim vCenter ortamına** geçerken uygulanacak sade ve sıralı kontrol listesidir.

> Üretim ortamında genellikle **Yol 2 (Docker Gerekmeyen Yol — Linux `systemd`/`cron` veya Windows Task Scheduler + Kurumsal PostgreSQL)** tercih edilir. Python kodunuz (`mvp_collector.py`) aynı kalır; sadece güvenlik, hız ve devreye alma disiplini eklenir.

---

## 1. Geçiş Öncesi Hazırlık (Bağlanmadan Önce)

- **Ne yapıyoruz?** Kimlik, ağ, sertifika ve ortam ayrımını güvenceye alıyoruz.
- **Nasıl yapıyoruz?**
  1. **Özel Salt-Okunur vCenter Hesabı:** Asla `Administrator` hesabı kullanmayın. vCenter'da yalnızca **Read-Only** rolüne sahip ayrı bir servis hesabı açın (ör. `svc-inv-readonly@vsphere.local`).
     - **Olması Gereken İzinler (Sadece Okuma):** Yalnızca yerleşik `Read-Only` temel izinleri (`System.Anonymous`, `System.View`, `System.Read`).
     - **Kesinlikle Olmaması Gereken İzinler:**
       - `VirtualMachine.Interact.*` (güç açma/kapama, reset, konsol, guest shutdown/reboot)
       - `VirtualMachine.Config.*` ve `VirtualMachine.Inventory.*` (oluşturma, silme, yeniden adlandırma, düzenleme, klonlama, template dönüşümü)
       - `VirtualMachine.State.*` (snapshot alma/silme/geri yükleme)
       - `VirtualMachine.GuestOperations.*` (VM içinde komut çalıştırma veya dosya yazma)
       - `Resource.MigrateVM`, `Host.Config.*`, `Datastore.Browse` / `Datastore.FileManagement`, `Global.SetCustomField` (vMotion, host/datastore değişikliği, özel alan yazma)
  2. **Firewall Kuralları:** Sadece 2 port yeterlidir:
     - Collector -> vCenter: **TCP 443** (ESXi host'lara erişim gerekmez).
     - Collector -> PostgreSQL: **TCP 5432**.
  3. **Sertifika Doğrulamasını Açın (`verify_ssl = TRUE`):**
     - Kurumsal kök CA sertifikasını (veya `https://<vcenter>/certs/download.zip` içindeki CA dosyasını) sunucuya koyun.
     - `vcenter_targets` satırında `verify_ssl = TRUE` ve `ca_bundle_path = '/etc/ssl/certs/sirket-ca.pem'` yazın.
     - `.env` içinde PostgreSQL için `PGSSLMODE=verify-full` kullanın.
  4. **Lab ve Prod Verisini Kesin Ayırın:** `vcsim` lab veritabanıyla (`vcenter_lab`) üretim veritabanı (`vcenter_prod`) **asla aynı olmamalıdır**. Ayrı veritabanı ve ayrı `.env` dosyası kullanın.
- **Nasıl doğrularız?**
  ```bash
  # -k KULLANMADAN vCenter TLS sertifikasını doğrula:
  curl --cacert /etc/ssl/certs/sirket-ca.pem -I https://vcenter.sirket.local/sdk
  ```

---

## 2. Performans ve vCenter API Yükünü Koruma

- **Ne yapıyoruz?** Envanter toplayıcının vCenter'ı yavaşlatmasını veya oturum limitini doldurmasını engelliyoruz.
- **Nasıl yapıyoruz?**
  1. **500+ VM varsa `PropertyCollector` kullanın:** `mvp_collector.py` içindeki `ContainerView` yerine [examples/property_collector_fast.py](../examples/property_collector_fast.py) yaklaşımına geçin (binlerce küçük istek yerine birkaç paket istek atar).
  2. **Sorgu Sıklığını Abartmayın:** Tam envanter taramasını her 15–60 dakikada bir yapın; vCenter gece yedekleme saatleriyle çakıştırmayın.
  3. **Oturumları Mutlaka Kapatın:** Her bağlantının `finally:` bloğunda `view.Destroy()` ve `Disconnect(si)` çağrıldığına emin olun (mevcut kodda hazırdır).
  4. **Aynı vCenter'a Paralel İki Süreç Sokmayın:** Linux'ta `flock` veya PostgreSQL `pg_try_advisory_lock` ile çakışmayı önleyin.
- **Nasıl doğrularız?**
  - İlk çalıştırma sonrası vCenter **Monitor -> Sessions** ekranında `svc-inv-readonly` için açık unutulmuş oturum kalmadığını kontrol edin.

---

## 3. Veritabanı Güvenliği

- **Ne yapıyoruz?** PostgreSQL'in kilitlenmesini, çift kayıt oluşmasını ve veri kaybını önlüyoruz.
- **Nasıl yapıyoruz?**
  1. **Kısa Transaction:** Kod önce vCenter'dan tüm veriyi belleğe alır, sonra veritabanına tek seferde yazar ve `commit()` eder (vCenter beklenirken DB kilitli kalmaz).
  2. **Idempotent Yazım:** `UNIQUE (target_id, mo_id)` + `ON CONFLICT DO UPDATE` sayesinde aynı çalışma iki kez çalışsa da veri bozulmaz.
  3. **Zaman Aşımı Koruması:** PostgreSQL yöneticisi uygulama kullanıcısına şu güvenlik sınırlarını tanımlamalıdır:
     ```sql
     ALTER ROLE inventory_app SET statement_timeout = '30s';
     ALTER ROLE inventory_app SET lock_timeout = '5s';
     ```
  4. **Yedekleme ve Şema Değişikliği:** Üretim veritabanında düzenli günlük yedek (`pg_dump` / `pg_basebackup`) alın; yeni tablo/kolon eklerken önce test ortamında deneyin.
- **Nasıl doğrularız?**
  ```sql
  SELECT COUNT(*) AS aktif_vm, MAX(last_seen_at) AS son_guncelleme
  FROM inventory_vms
  WHERE is_deleted = FALSE;
  ```

---

## 4. Kritik Sistemde Kademeli Devreye Alma (Rollout)

Üretimdeki tüm vCenter'ları ilk gün açmak yerine 4 küçük adımda ilerleyin:

1. **Aşama 1 — Kuru Çalıştırma (`--dry-run`):**
   `vcenter_targets` kaydını ekleyin ve önce `python mvp_collector.py --dry-run` ile veritabanına yazmadan bağlantı, TLS ve VM sayısını doğrulayın.
2. **Aşama 2 — Küçük Filtre ile Pilot Test:**
   `name_filter` ile yalnızca küçük bir test grubunu (ör. `'TEST'`) 1 gün boyunca toplayın.
3. **Aşama 3 — Tek vCenter'ın Tamamı (48 Saat İzleme):**
   `name_filter = NULL` yapın; 48 saat boyunca vCenter CPU/RAM ve PostgreSQL disk kullanımını izleyin.
4. **Aşama 4 — Diğer vCenter'ları Tek Tek Açma:**
   Her yeni vCenter'ı `is_enabled = TRUE` yaparak kademeli devreye alın.

### 1 Saniyede Acil Durdurma (Kill-Switch)
Beklenmeyen bir durum olursa kodu değiştirmeye gerek kalmadan şu SQL ile toplama anında durdurulur:
```sql
UPDATE vcenter_targets SET is_enabled = FALSE;
```

---

## Hızlı Üretim Kontrol Listesi (Go-Live)

- [ ] Lab (`vcenter_lab`) ve Prod (`vcenter_prod`) veritabanları tamamen ayrı.
- [ ] vCenter kullanıcısı yalnızca **Read-Only** (`System.Anonymous`, `System.View`, `System.Read`) yetkili; güç, düzenleme, silme, snapshot, vMotion, GuestOperations ve datastore yazma izinleri **kapalı**.
- [ ] `verify_ssl = TRUE` ve kurumsal CA sertifikası doğrulandı.
- [ ] `.env` dosyası yalnızca ilgili servis kullanıcısına okunabilir (`chmod 600` / Windows ACL).
- [ ] 500+ VM için `PropertyCollector` test edildi.
- [ ] Önce `python mvp_collector.py --dry-run` hatasız çalıştı.
- [ ] `Disconnect(si)` sonrası vCenter'da açık oturum kalmadığı doğrulandı.
- [ ] Acil durdurma (`is_enabled = FALSE`) komutu ekiple paylaşıldı.
