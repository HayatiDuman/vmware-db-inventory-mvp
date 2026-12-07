-- ==============================================================================
-- ÖRNEK BAŞLANGIÇ KAYDI VE DİNAMİK KULLANIM SENARYOLARI
-- ==============================================================================

-- 1) Başlangıç Lab Hedefi (vcsim)
-- Not: Parolanın kendisi ("pass") burada değil, .env dosyasındaki VCENTER_LAB_PASS
-- değişkeninde durur. Burada sadece değişkenin adını yazıyoruz.
INSERT INTO vcenter_targets (
    name, host, port, username, password_env_key,
    verify_ssl, is_enabled, only_powered_on, name_filter
)
VALUES (
    'lab-vcsim', '127.0.0.1', 8989, 'user', 'VCENTER_LAB_PASS',
    FALSE, TRUE, FALSE, NULL
)
ON CONFLICT (name) DO NOTHING;

-- ==============================================================================
-- AŞAĞIDAKİ KOMUTLARI KOD DEĞİŞTİRMEDEN İSTEDİĞİNİZ ZAMAN ÇALIŞTIRABİLİRSİNİZ
-- ==============================================================================

-- [Örnek 1] Gerçek / Kurumsal bir vCenter hedefi ekleme (önce pasif ekleyip test edin):
-- INSERT INTO vcenter_targets (
--     name, host, port, username, password_env_key,
--     verify_ssl, ca_bundle_path, is_enabled, only_powered_on
-- )
-- VALUES (
--     'prod-vcenter', 'vcenter.sirket.local', 443, 'svc-readonly@vsphere.local', 'VCENTER_PROD_PASS',
--     TRUE, '/etc/ssl/certs/sirket-ca.pem', FALSE, FALSE
-- );

-- [Örnek 2] Bir hedefi geçici olarak durdurma (kodu ellemeden!):
-- UPDATE vcenter_targets SET is_enabled = FALSE WHERE name = 'lab-vcsim';

-- [Örnek 3] Sadece açık (poweredOn) ve adında 'DC0' geçen VM'leri toplama:
-- UPDATE vcenter_targets
-- SET only_powered_on = TRUE, name_filter = 'DC0'
-- WHERE name = 'lab-vcsim';

-- [Örnek 4] Filtreyi sıfırlayıp tekrar tüm VM'leri toplama:
-- UPDATE vcenter_targets
-- SET only_powered_on = FALSE, name_filter = NULL
-- WHERE name = 'lab-vcsim';
