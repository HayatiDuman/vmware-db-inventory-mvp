"""
ADIM 3 & 4 ÖRNEĞİ: Hızlı Veri Çekme (PropertyCollector)

Neden bu dosya var?
- mvp_collector.py içindeki ContainerView yöntemi öğrenmek için çok kolaydır,
  ancak 1.000+ VM olan büyük bir üretim vCenter'da her VM için ayrı ayrı
  soru sorduğu için yavaşlar.
- PropertyCollector ise vCenter'a "bana sadece şu 5 alanı 200'erli paketler
  halinde tek seferde gönder" der. Böylece dakikalar yerine saniyeler sürer.

Not: Bu betik de mvp_collector.py ile AYNI bağlantı fonksiyonlarını kullanır;
hem Docker Lab hem de Docker'sız Kurumsal ortamda birebir aynı şekilde çalışır.

Çalıştırma:
  python examples/property_collector_fast.py
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pyVim.connect import Disconnect, SmartConnect
from pyVmomi import vim, vmodl

# Üst klasördeki mvp_collector.py fonksiyonlarını doğrudan yeniden kullanıyoruz
PROJE_KOKU = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJE_KOKU))

from mvp_collector import (  # noqa: E402
    aktif_hedefleri_getir,
    db_baglan,
    ssl_context_olustur,
)

# Sadece gerçekten ihtiyacımız olan alanları istiyoruz (az veri = yüksek hız)
VM_ALANLARI = [
    "name",
    "runtime.powerState",
    "config.hardware.numCPU",
    "config.hardware.memoryMB",
    "guest.ipAddress",
]

HOST_ALANLARI = [
    "name",
    "runtime.connectionState",
    "runtime.inMaintenanceMode",
    "config.product.version",
]

DATASTORE_ALANLARI = [
    "name",
    "summary.type",
    "summary.capacity",
    "summary.freeSpace",
]


def hizli_ozellik_cek(content, nesne_tipi, alanlar, sayfa_boyutu=200):
    """
    PropertyCollector kullanarak belirtilen tipteki tüm nesnelerin sadece
    seçilen alanlarını sayfalı (paketli) olarak tek seferde çeker.
    """
    view = content.viewManager.CreateContainerView(content.rootFolder, [nesne_tipi], True)
    sonuclar = []

    try:
        # 1) View içindeki nesneleri gezecek kural
        traversal = vmodl.query.PropertyCollector.TraversalSpec(
            name="gezinme",
            path="view",
            skip=False,
            type=vim.view.ContainerView,
        )
        # 2) Başlangıç nesnesi olarak view'ı ver
        obj_spec = vmodl.query.PropertyCollector.ObjectSpec(
            obj=view,
            skip=True,
            selectSet=[traversal],
        )
        # 3) Sadece istediğimiz alanları belirt
        prop_spec = vmodl.query.PropertyCollector.PropertySpec(
            type=nesne_tipi,
            all=False,
            pathSet=alanlar,
        )
        filtre = vmodl.query.PropertyCollector.FilterSpec(
            objectSet=[obj_spec],
            propSet=[prop_spec],
        )
        ayar = vmodl.query.PropertyCollector.RetrieveOptions(maxObjects=sayfa_boyutu)

        # 4) İlk paketi çek; token geldikçe kalan paketleri almaya devam et
        yanit = content.propertyCollector.RetrievePropertiesEx([filtre], ayar)
        while yanit is not None:
            for nesne in yanit.objects:
                kayit = {"mo_id": nesne.obj._moId}
                for ozellik in nesne.propSet:
                    kayit[ozellik.name] = ozellik.val
                sonuclar.append(kayit)

            token = getattr(yanit, "token", None)
            if not token:
                break
            yanit = content.propertyCollector.ContinueRetrievePropertiesEx(token)
    finally:
        view.Destroy()

    return sonuclar


def main():
    load_dotenv()

    with db_baglan() as conn:
        hedefler = aktif_hedefleri_getir(conn)

    if not hedefler:
        print("Aktif vCenter hedefi bulunamadı.")
        return 0

    for hedef in hedefler:
        parola = os.getenv(hedef["password_env_key"])
        if not parola:
            print(f"[HATA] Parola bulunamadı: {hedef['password_env_key']}")
            continue

        ssl_ctx = ssl_context_olustur(hedef["verify_ssl"], hedef["ca_bundle_path"])
        si = SmartConnect(
            host=hedef["host"],
            port=int(hedef["port"]),
            user=hedef["username"],
            pwd=parola,
            sslContext=ssl_ctx,
            httpConnectionTimeout=30,
        )
        try:
            content = si.RetrieveContent()
            vmler = hizli_ozellik_cek(content, vim.VirtualMachine, VM_ALANLARI)
            hostlar = hizli_ozellik_cek(content, vim.HostSystem, HOST_ALANLARI)
            datastorelar = hizli_ozellik_cek(content, vim.Datastore, DATASTORE_ALANLARI)

            print(f"\n=== Hızlı Tarama Özeti: {hedef['name']} ===")
            print(f"  VM Sayısı       : {len(vmler)}")
            print(f"  ESXi Host Sayısı: {len(hostlar)}")
            print(f"  Datastore Sayısı: {len(datastorelar)}")

            for ds in datastorelar:
                kapasite = ds.get("summary.capacity") or 0
                bos = ds.get("summary.freeSpace") or 0
                doluluk = ((kapasite - bos) / kapasite * 100) if kapasite > 0 else 0
                print(f"  - Datastore: {ds.get('name')} | Doluluk: %{doluluk:.1f}")
        finally:
            Disconnect(si)

    return 0


if __name__ == "__main__":
    sys.exit(main())
