-- ==============================================================================
-- İLERİ AŞAMA (ADIM 3) UZANTI TABLOLARI - OPSİYONEL
-- MVP'yi öğrendikten sonra Host, Datastore ve Değişiklik Geçmişi eklemek için
-- bu dosyayı çalıştırabilirsiniz. İlk kurulumda zorunlu DEĞİLDİR.
-- ==============================================================================

-- 1) ESXi Sunucu (Host) Envanteri
CREATE TABLE IF NOT EXISTS inventory_hosts (
    id                SERIAL PRIMARY KEY,
    target_id         INTEGER NOT NULL REFERENCES vcenter_targets(id) ON DELETE CASCADE,
    mo_id             TEXT NOT NULL,
    name              TEXT NOT NULL,
    connection_state  TEXT,               -- connected / disconnected
    in_maintenance    BOOLEAN DEFAULT FALSE,
    esxi_version      TEXT,
    cpu_cores         INTEGER,
    memory_gb         INTEGER,
    last_seen_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (target_id, mo_id)
);

-- 2) Depolama (Datastore) Envanteri
CREATE TABLE IF NOT EXISTS inventory_datastores (
    id               SERIAL PRIMARY KEY,
    target_id        INTEGER NOT NULL REFERENCES vcenter_targets(id) ON DELETE CASCADE,
    mo_id            TEXT NOT NULL,
    name             TEXT NOT NULL,
    datastore_type   TEXT,                -- VMFS / NFS / vSAN
    capacity_gb      NUMERIC(12, 2),
    free_gb          NUMERIC(12, 2),
    used_percent     NUMERIC(5, 2),       -- Örn: 72.50
    last_seen_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (target_id, mo_id)
);

-- 3) Değişiklik Geçmişi (Audit Log)
-- Örn: Bir VM'in CPU'su 2'den 4'e çıktıysa veya kapandıysa buraya satır düşer.
CREATE TABLE IF NOT EXISTS inventory_events (
    id           SERIAL PRIMARY KEY,
    target_id    INTEGER NOT NULL REFERENCES vcenter_targets(id) ON DELETE CASCADE,
    mo_id        TEXT NOT NULL,
    vm_name      TEXT NOT NULL,
    event_type   TEXT NOT NULL,           -- created | deleted | changed
    field_name   TEXT,                    -- power_state | num_cpu | memory_mb | ip_address
    old_value    TEXT,
    new_value    TEXT,
    detected_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
