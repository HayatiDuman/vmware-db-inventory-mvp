-- ==============================================================================
-- MİNİMUM VERİTABANI ŞEMASI (Sadece 2 Temel Tablo)
--
-- 1) vcenter_targets : Hangi vCenter'a bağlanacağımızı tutar (elle doldurulur)
-- 2) inventory_vms   : Python kodunun vCenter'dan çekip yazdığı VM listesi
-- ==============================================================================

-- 1) HEDEF vCENTER TABLOSU (Dinamik Ayarlar)
-- Kod değiştirmeden buraya yeni vCenter ekleyebilir, kapatıp açabilir veya
-- filtre ayarlarını değiştirebilirsiniz.
CREATE TABLE IF NOT EXISTS vcenter_targets (
    id                SERIAL PRIMARY KEY,
    name              TEXT NOT NULL UNIQUE,         -- Hedefe verdiğimiz kısa ad (örn: lab-vcsim)
    host              TEXT NOT NULL,                -- IP veya alan adı (örn: 127.0.0.1)
    port              INTEGER NOT NULL DEFAULT 443, -- vcsim için 8989, gerçek vCenter için 443
    username          TEXT NOT NULL,                -- Kullanıcı adı (prod'da salt-okunur hesap)
    password_env_key  TEXT NOT NULL,                -- Parolanın .env içindeki değişken adı (parolanın kendisi DEĞİL!)
    verify_ssl        BOOLEAN NOT NULL DEFAULT TRUE,-- Sertifika doğrulama (lab: FALSE, prod: TRUE)
    ca_bundle_path    TEXT,                         -- Opsiyonel kurumsal CA sertifika dosya yolu
    is_enabled        BOOLEAN NOT NULL DEFAULT TRUE,-- FALSE yaparsanız bu hedef taranmaz
    only_powered_on   BOOLEAN NOT NULL DEFAULT FALSE,-- TRUE ise sadece açık (poweredOn) VM'ler alınır
    name_filter       TEXT,                         -- Opsiyonel: Sadece adında bu metin geçen VM'ler (örn: 'DC0')
    last_sync_at      TIMESTAMPTZ                   -- En son ne zaman başarıyla veri çekildi
);

-- 2) SANAL MAKİNE (VM) ENVANTER TABLOSU
-- UNIQUE (target_id, mo_id): Aynı vCenter'daki aynı VM tekrar geldiğinde
-- yeni satır açılmaz, mevcut satır güncellenir (UPSERT).
CREATE TABLE IF NOT EXISTS inventory_vms (
    id            SERIAL PRIMARY KEY,
    target_id     INTEGER NOT NULL REFERENCES vcenter_targets(id) ON DELETE CASCADE,
    mo_id         TEXT NOT NULL,                    -- vCenter'ın VM'e verdiği kimlik (örn: vm-21)
    name          TEXT NOT NULL,                    -- Sanal makine adı
    power_state   TEXT NOT NULL,                    -- poweredOn / poweredOff / suspended
    num_cpu       INTEGER,                          -- CPU çekirdek sayısı
    memory_mb     INTEGER,                          -- RAM miktarı (MB)
    ip_address    TEXT,                             -- IP adresi (VMware Tools varsa)
    host_name     TEXT,                             -- Çalıştığı ESXi sunucu adı
    is_deleted    BOOLEAN NOT NULL DEFAULT FALSE,   -- vCenter'dan silindiyse TRUE olur
    last_seen_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (target_id, mo_id)
);
