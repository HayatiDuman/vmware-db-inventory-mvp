"""
ADIM 3 ÖRNEĞİ: Değişiklik Takibi ve Basit Mutabakat Kontrolü

Bu dosya iki temel konuyu en sade haliyle gösterir:
  1) degisiklikleri_bul(): Eski ve yeni VM listesini karşılaştırıp CPU, RAM, IP
     veya güç durumu değişenleri yakalar.
  2) guncellenmeyen_hedefleri_kontrol_et(): Veritabanına bakarak son X dakikadır
     güncellenmemiş (bayat kalmış) vCenter hedeflerini uyarır.

Not: Hem Docker Lab hem de Docker'sız Kurumsal PostgreSQL ile birebir aynı çalışır.

Çalıştırma:
  python examples/reconciliation_and_events.py
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

PROJE_KOKU = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJE_KOKU))

from mvp_collector import db_baglan  # noqa: E402

TAKIP_EDILEN_ALANLAR = ["power_state", "num_cpu", "memory_mb", "ip_address"]


def degisiklikleri_bul(eski_vmler, yeni_vmler):
    """
    eski_vmler: {"vm-1": {"name": "...", "power_state": "...", ...}}
    yeni_vmler: [{"mo_id": "vm-1", "name": "...", ...}, ...]

    Farklı olan her alan için okunabilir bir olay (event) listesi döndürür.
    """
    olaylar = []
    yeni_mo_idler = set()

    for yeni in yeni_vmler:
        mo_id = yeni["mo_id"]
        yeni_mo_idler.add(mo_id)
        eski = eski_vmler.get(mo_id)

        # 1) Yeni eklenmiş VM
        if eski is None:
            olaylar.append(
                {
                    "mo_id": mo_id,
                    "vm_name": yeni["name"],
                    "event_type": "created",
                    "field_name": None,
                    "old_value": None,
                    "new_value": yeni["power_state"],
                }
            )
            continue

        # 2) Var olan VM'de değişen alan var mı?
        for alan in TAKIP_EDILEN_ALANLAR:
            if eski.get(alan) != yeni.get(alan):
                olaylar.append(
                    {
                        "mo_id": mo_id,
                        "vm_name": yeni["name"],
                        "event_type": "changed",
                        "field_name": alan,
                        "old_value": str(eski.get(alan)),
                        "new_value": str(yeni.get(alan)),
                    }
                )

    # 3) Önceden aktif olup yeni listede olmayan (silinen) VM'ler
    for mo_id, eski in eski_vmler.items():
        if not eski.get("is_deleted") and mo_id not in yeni_mo_idler:
            olaylar.append(
                {
                    "mo_id": mo_id,
                    "vm_name": eski.get("name", mo_id),
                    "event_type": "deleted",
                    "field_name": "is_deleted",
                    "old_value": "False",
                    "new_value": "True",
                }
            )

    return olaylar


def webhook_gonder(mesaj):
    """Opsiyonel: .env içinde ALERT_WEBHOOK_URL varsa Slack/Teams'e uyarı atar."""
    url = os.getenv("ALERT_WEBHOOK_URL")
    if not url:
        return

    veri = json.dumps({"text": mesaj}).encode("utf-8")
    istek = urllib.request.Request(
        url,
        data=veri,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(istek, timeout=5)
    except Exception as hata:
        print(f"[UYARI] Webhook gönderilemedi: {hata}")


def guncellenmeyen_hedefleri_kontrol_et(conn, esik_dakika=30):
    """
    Aktif olduğu halde son `esik_dakika` içinde hiç güncellenmemiş hedefleri bulur.
    """
    sorgu = """
        SELECT name, host, last_sync_at
        FROM vcenter_targets
        WHERE is_enabled = TRUE
          AND (
              last_sync_at IS NULL
              OR last_sync_at < NOW() - make_interval(mins => %s)
          );
    """
    with conn.cursor() as cur:
        cur.execute(sorgu, (esik_dakika,))
        bayat_hedefler = cur.fetchall()

    if not bayat_hedefler:
        print(f"[TAMAM] Tüm aktif hedefler son {esik_dakika} dakika içinde güncellenmiş.")
        return []

    for h in bayat_hedefler:
        mesaj = (
            f"[ALARM] '{h['name']}' ({h['host']}) hedefi son {esik_dakika} dakikadır "
            f"güncellenmedi! Son başarılı sync: {h['last_sync_at']}"
        )
        print(mesaj)
        webhook_gonder(mesaj)

    return bayat_hedefler


def main():
    load_dotenv()
    with db_baglan() as conn:
        guncellenmeyen_hedefleri_kontrol_et(conn, esik_dakika=30)
    return 0


if __name__ == "__main__":
    sys.exit(main())
