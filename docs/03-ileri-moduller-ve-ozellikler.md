# Adım 3: Projeye Sonradan Eklenebilecek Özellik ve Modüller

Adım 1'deki MVP'yi iyice kavradıktan sonra sistemi adım adım olgunlaştırmak için ekleyebileceğiniz 5 temel özellik aşağıdadır. Hepsini ilk gün kurmak zorunda değilsiniz; ihtiyacınız oldukça birer birer ekleyebilirsiniz.

---

## 1. Çoklu Nesne Desteği (`Host`, `Cluster`, `Datastore`, `Network`)

- **Ne yapıyoruz?** Sadece VM listesi yerine; VM'lerin çalıştığı ESXi sunucularını (`HostSystem`), depolama alanlarını (`Datastore`), kümeleri (`ClusterComputeResource`) ve ağları (`Network`) da topluyoruz.
- **Nasıl yapıyoruz?**
  1. Opsiyonel uzantı tablolarını yükleyin:
     ```bash
     psql -h <PG_SUNUCU> -U inventory_app -d <DB_ADI> -f sql/03_extensions_schema.sql
     ```
  2. [examples/property_collector_fast.py](../examples/property_collector_fast.py) içindeki `HOST_ALANLARI` ve `DATASTORE_ALANLARI` örneklerini inceleyip çalıştırın.
- **Nasıl doğrularız?**
  ```bash
  python examples/property_collector_fast.py
  ```
  Çıktıda VM, ESXi Host ve Datastore sayıları ile her Datastore'un doluluk yüzdesi (`%`) görünür.

---

## 2. Değişiklik Geçmişi ve Audit Log (`inventory_events`)

- **Ne yapıyoruz?** Bir VM silindiğinde kaydı tamamen yok etmek yerine `is_deleted = TRUE` işaretliyoruz; ayrıca CPU, RAM, IP veya güç durumu (`power_state`) değiştiğinde eski/yeni halini `inventory_events` tablosuna kaydediyoruz.
- **Nasıl yapıyoruz?**
  - [examples/reconciliation_and_events.py](../examples/reconciliation_and_events.py) içindeki `degisiklikleri_bul(eski_vmler, yeni_vmler)` fonksiyonu her alanı basit bir `if eski[alan] != yeni[alan]:` kontrolüyle karşılaştırır ve `created` / `changed` / `deleted` olayları üretir.
- **Nasıl doğrularız?**
  ```sql
  SELECT detected_at, vm_name, event_type, field_name, old_value, new_value
  FROM inventory_events
  ORDER BY detected_at DESC
  LIMIT 20;
  ```

---

## 3. Hızlı Veri Çekme (`PropertyCollector`) ve Performans / I/O Metrikleri

- **Ne yapıyoruz?**
  - **Hızlı envanter:** 1.000+ VM olan ortamda `ContainerView` yerine [examples/property_collector_fast.py](../examples/property_collector_fast.py) içindeki `PropertyCollector` yöntemini kullanıyoruz (vCenter'a binlerce küçük soru yerine 5–10 paket istek atar).
  - **Kapasite ve I/O sayaçları:** Datastore doluluk oranlarını envanterle birlikte hesaplarız; disk/ağ I/O ve CPU gecikme metriklerini (`PerformanceManager`) ise **ayrı bir betik ve ayrı bir zamanlayıcı** ile yalnızca kritik sunucular için çekeriz.
- **Nasıl doğrularız?** `mvp_collector.py` ile `examples/property_collector_fast.py` çalışma sürelerini aynı vCenter üzerinde karşılaştırın.

---

## 4. Mutabakat (Reconciliation) ve Uyarı (Alerting)

- **Ne yapıyoruz?** Toplayıcının sessizce durmasını veya vCenter ile PostgreSQL arasındaki tutarsızlıkları (ör. 30 dakikadır güncellenmeyen hedef, %85 üstü dolu Datastore) yakalayıp uyarı üretiyoruz.
- **Nasıl yapıyoruz?**
  - [examples/reconciliation_and_events.py](../examples/reconciliation_and_events.py) içindeki `guncellenmeyen_hedefleri_kontrol_et()` fonksiyonu `last_sync_at` alanını kontrol eder.
  - `.env` dosyanıza `ALERT_WEBHOOK_URL=https://...` eklerseniz Slack/Teams kanalına otomatik mesaj atar; eklemezseniz sadece ekrana/loga yazar.
- **Nasıl doğrularız?**
  ```bash
  python examples/reconciliation_and_events.py
  ```

---

## 5. Güvenlik ve Gözlemlenebilirlik

Üretim ortamına yaklaştıkça MVP'ye şu 4 küçük koruma eklenir:
1. **Salt-okunur servis hesabı:** vCenter'da sadece okuma yetkisi olan özel kullanıcı.
2. **Parola koruması:** `.env` dosyası yalnızca uygulama kullanıcısına okunabilir (`chmod 600 .env`); ileri aşamada Vault/Key Vault.
3. **Çakışma önleme (Lock):** Aynı anda iki cron çalışması çakışmasın diye Linux'ta `flock` veya PostgreSQL'de `pg_try_advisory_lock` kullanılır:
   ```bash
   # Linux cron'da en kolay çakışma kilidi (kod değiştirmeden!):
   */15 * * * * flock -n /tmp/vcenter_inv.lock /opt/vcenter-inventory/.venv/bin/python /opt/vcenter-inventory/mvp_collector.py
   ```
4. **Loglama:** `print()` yerine Python'un yerleşik `logging` modülü ile tarih/saat damgalı log dosyasına yazım.
