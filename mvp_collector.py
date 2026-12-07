"""
MİNİMUM vCENTER ENVANTER TOPLAYICISI (mvp_collector.py)

Bu dosya hem:
  - Yol 1 (Docker Lab: vcsim + konteyner PostgreSQL)
  - Yol 2 (Docker'sız Host / Kurumsal: doğrudan kurulu Python + kurumsal PostgreSQL)
ortamlarında HİÇ DEĞİŞTİRİLMEDEN aynı şekilde çalışır.

Ne yapar? (4 basit adım)
  1) .env dosyasından PostgreSQL bağlantı bilgilerini okur.
  2) PostgreSQL'deki "vcenter_targets" tablosundan aktif (is_enabled = TRUE) hedefleri alır.
  3) Her hedefe pyVmomi ile bağlanıp VM bilgilerini çeker.
  4) Çektiği VM'leri "inventory_vms" tablosuna yazar (varsa günceller, yoksa ekler).

Çalıştırma:
  python mvp_collector.py             -> Normal çalıştırma (veritabanına yazar)
  python mvp_collector.py --dry-run   -> Test modu (vCenter'dan okur ama DB'ye yazmaz)
"""

import os
import ssl
import sys

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from pyVim.connect import Disconnect, SmartConnect
from pyVmomi import vim


# ------------------------------------------------------------------------------
# ADIM 1: PostgreSQL'e Bağlan (Bilgiler kodda değil, .env dosyasında durur)
# ------------------------------------------------------------------------------
def db_baglan():
    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "vcenter_lab"),
        user=os.getenv("PGUSER", "inventory_app"),
        password=os.getenv("PGPASSWORD", ""),
        sslmode=os.getenv("PGSSLMODE", "prefer"),
        row_factory=dict_row,  # Satırları sözlük olarak okumak için: satir["host"]
        connect_timeout=10,
    )


# ------------------------------------------------------------------------------
# ADIM 2: Aktif vCenter Hedeflerini Veritabanından Oku
# ------------------------------------------------------------------------------
def aktif_hedefleri_getir(conn):
    sorgu = """
        SELECT id, name, host, port, username, password_env_key,
               verify_ssl, ca_bundle_path, only_powered_on, name_filter
        FROM vcenter_targets
        WHERE is_enabled = TRUE
        ORDER BY id;
    """
    with conn.cursor() as cur:
        cur.execute(sorgu)
        return cur.fetchall()


# ------------------------------------------------------------------------------
# ADIM 3: SSL Sertifika Ayarını Hazırla
# ------------------------------------------------------------------------------
def ssl_context_olustur(verify_ssl, ca_bundle_path=None):
    # Kurumsal / gerçek vCenter için verify_ssl = TRUE olmalıdır.
    if verify_ssl:
        if ca_bundle_path:
            return ssl.create_default_context(cafile=ca_bundle_path)
        return ssl.create_default_context()

    # Sadece lab (vcsim) ortamında self-signed sertifika için doğrulama kapatılır.
    print("  [UYARI] SSL doğrulaması kapalı (verify_ssl=FALSE). Sadece lab için kullanın.")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


# ------------------------------------------------------------------------------
# ADIM 4: vCenter / vcsim Sunucusundan VM Listesini Çek
# ------------------------------------------------------------------------------
def vcenterdan_vmleri_cek(hedef):
    # Parolayı veritabanından değil, .env içindeki değişkenden okuyoruz:
    parola_degiskeni = hedef["password_env_key"]
    parola = os.getenv(parola_degiskeni)
    if not parola:
        raise RuntimeError(f".env içinde '{parola_degiskeni}' parolası tanımlı değil!")

    ssl_ctx = ssl_context_olustur(hedef["verify_ssl"], hedef["ca_bundle_path"])

    print(f"  -> Bağlanılıyor: {hedef['host']}:{hedef['port']} (kullanıcı: {hedef['username']})")
    si = SmartConnect(
        host=hedef["host"],
        port=int(hedef["port"]),
        user=hedef["username"],
        pwd=parola,
        sslContext=ssl_ctx,
        httpConnectionTimeout=30,
    )

    secilen_vmler = []
    tum_mo_idler = []

    try:
        content = si.RetrieveContent()
        # Tüm VirtualMachine nesnelerini görmek için bir ContainerView açıyoruz
        view = content.viewManager.CreateContainerView(
            content.rootFolder,
            [vim.VirtualMachine],
            True,
        )
        try:
            for vm in view.view:
                mo_id = vm._moId
                tum_mo_idler.append(mo_id)

                # Template'leri normal VM envanterine katmıyoruz
                if vm.summary.config.template:
                    continue

                vm_adi = vm.summary.config.name or vm.name
                guc_durumu = str(vm.summary.runtime.powerState)

                # Dinamik filtre 1: Sadece açık VM'ler istendiyse kapalıları atla
                if hedef["only_powered_on"] and guc_durumu != "poweredOn":
                    continue

                # Dinamik filtre 2: İsim filtresi girildiyse eşleşmeyenleri atla
                if hedef["name_filter"] and hedef["name_filter"].lower() not in vm_adi.lower():
                    continue

                host_nesnesi = vm.summary.runtime.host
                secilen_vmler.append(
                    {
                        "target_id": hedef["id"],
                        "mo_id": mo_id,
                        "name": vm_adi,
                        "power_state": guc_durumu,
                        "num_cpu": vm.summary.config.numCpu,
                        "memory_mb": vm.summary.config.memorySizeMB,
                        "ip_address": vm.summary.guest.ipAddress,
                        "host_name": host_nesnesi.name if host_nesnesi else None,
                    }
                )
        finally:
            # vCenter belleğini temiz tutmak için view'ı mutlaka kapatıyoruz
            view.Destroy()
    finally:
        # vCenter'da açık oturum bırakmamak için bağlantıyı mutlaka kapatıyoruz
        Disconnect(si)

    return secilen_vmler, tum_mo_idler


# ------------------------------------------------------------------------------
# ADIM 5: VM'leri PostgreSQL'e Kaydet (UPSERT + Soft-Delete)
# ------------------------------------------------------------------------------
def vmleri_veritabanina_yaz(conn, hedef_id, vmler, tum_mo_idler):
    upsert_sql = """
        INSERT INTO inventory_vms (
            target_id, mo_id, name, power_state, num_cpu,
            memory_mb, ip_address, host_name, is_deleted, last_seen_at
        )
        VALUES (
            %(target_id)s, %(mo_id)s, %(name)s, %(power_state)s, %(num_cpu)s,
            %(memory_mb)s, %(ip_address)s, %(host_name)s, FALSE, NOW()
        )
        ON CONFLICT (target_id, mo_id) DO UPDATE SET
            name         = EXCLUDED.name,
            power_state  = EXCLUDED.power_state,
            num_cpu      = EXCLUDED.num_cpu,
            memory_mb    = EXCLUDED.memory_mb,
            ip_address   = EXCLUDED.ip_address,
            host_name    = EXCLUDED.host_name,
            is_deleted   = FALSE,
            last_seen_at = NOW();
    """

    silinen_sayisi = 0
    with conn.cursor() as cur:
        # 1) Gelen VM'leri ekle veya mevcutsa güncelle
        if vmler:
            cur.executemany(upsert_sql, vmler)

        # 2) vCenter'dan tamamen silinmiş eski VM'leri is_deleted = TRUE işaretle
        if tum_mo_idler:
            cur.execute(
                """
                UPDATE inventory_vms
                SET is_deleted = TRUE
                WHERE target_id = %s
                  AND is_deleted = FALSE
                  AND NOT (mo_id = ANY(%s));
                """,
                (hedef_id, tum_mo_idler),
            )
            silinen_sayisi = cur.rowcount

        # 3) Hedefin son başarılı çalışma zamanını güncelle
        cur.execute(
            "UPDATE vcenter_targets SET last_sync_at = NOW() WHERE id = %s;",
            (hedef_id,),
        )

    conn.commit()
    return silinen_sayisi


# ------------------------------------------------------------------------------
# ANA PROGRAM AKIŞI
# ------------------------------------------------------------------------------
def main():
    load_dotenv()  # .env dosyasını yükle
    dry_run = "--dry-run" in sys.argv

    if dry_run:
        print("[MOD] DRY-RUN aktif: Veriler okunacak ama veritabanına yazılmayacak.")

    with db_baglan() as conn:
        hedefler = aktif_hedefleri_getir(conn)
        if not hedefler:
            print("Aktif (is_enabled = TRUE) vCenter hedefi bulunamadı.")
            return 0

        hatali_hedef = 0
        for hedef in hedefler:
            print(f"\n=== Hedef işleniyor: {hedef['name']} ===")
            try:
                vmler, tum_mo_idler = vcenterdan_vmleri_cek(hedef)
                print(f"  -> vCenter'da toplam {len(tum_mo_idler)} VM var, filtreden geçen: {len(vmler)}")

                if dry_run:
                    for vm in vmler[:5]:
                        print(f"     [Örnek] {vm['mo_id']} | {vm['name']} | {vm['power_state']}")
                else:
                    silinen = vmleri_veritabanina_yaz(conn, hedef["id"], vmler, tum_mo_idler)
                    print(f"  -> Veritabanına yazıldı: {len(vmler)} VM (silinen işaretlenen: {silinen})")
            except Exception as hata:
                conn.rollback()
                hatali_hedef += 1
                print(f"  [HATA] '{hedef['name']}' işlenemedi: {hata}")

    return 1 if hatali_hedef else 0


if __name__ == "__main__":
    sys.exit(main())
