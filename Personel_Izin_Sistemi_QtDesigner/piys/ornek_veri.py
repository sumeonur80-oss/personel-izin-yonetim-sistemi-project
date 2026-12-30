"""5 örnek (sentetik) çalışan. Tarihler programın ilk açıldığı güne göre üretilir."""
from datetime import timedelta

DEMO_SIFRE = "20262027"
# sicil, ad, soyad, departman, işe giriş, rol, kayıtlı mı
CALISANLAR = [
    ("1001", "Zeynep", "Demir", "Bilgi İşlem", "2019-03-15", "Personel", True),
    ("1002", "Ahmet", "Kaya", "Bilgi İşlem", "2016-09-02", "Personel", True),
    ("1003", "Ayşe", "Yılmaz", "Bilgi İşlem", "2010-01-11", "Yönetici", True),
    ("1004", "Elif", "Şahin", "İnsan Kaynakları", "2021-06-21", "İK", True),
    ("1005", "Mehmet", "Çelik", "Muhasebe", "2023-04-03", "Personel", False),
]
EPOSTA = {"1001": "zeynep", "1002": "ahmet", "1003": "ayse", "1004": "elif", "1005": "mehmet"}
# sicil, tür no, bugünden kaç iş günü sonra, süre (iş günü), durum, açıklama
IZINLER = [
    ("1001", 1, -60, 5, "Onaylandı", "Yaz tatili"),
    ("1001", 1, 8, 5, "Beklemede", "Aile ziyareti"),
    ("1002", 1, -120, 5, "Onaylandı", "Tatil"),
    ("1002", 1, -1, 4, "Onaylandı", "Şehir dışı"),
    ("1002", 2, 10, 2, "Beklemede", "Taşınma"),
    ("1003", 1, -90, 5, "Onaylandı", "Tatil"),
    ("1003", 1, 20, 3, "Onaylandı", "Aile ziyareti"),
    ("1004", 2, -30, 1, "Onaylandı", "Resmi işlem"),
    ("1004", 1, 30, 2, "Beklemede", "Dinlenme"),
    ("1005", 3, 0, 3, "Onaylandı", "Sağlık raporu"),
    ("1005", 1, -45, 2, "Reddedildi", "Gezi"),
    ("1005", 2, 8, 1, "Beklemede", "Resmi işlem"),
]


def yukle(servis, kimlik):
    vt = servis.vt
    if vt.tek("SELECT 1 FROM personel"):
        return
    hesap = servis.hesap

    def is_gunu(n):
        g, adim = servis.bugun, 1 if n >= 0 else -1
        while not hesap.is_gunu_mu(g):
            g += timedelta(days=1)
        for _ in range(abs(n)):
            g += timedelta(days=adim)
            while not hesap.is_gunu_mu(g):
                g += timedelta(days=adim)
        return g

    ids = {}
    for sicil, ad, soyad, dep, giris, rol, kayitli in CALISANLAR:
        ids[sicil] = vt.calistir(
            "INSERT INTO personel(sicil_no,ad,soyad,eposta,departman_id,ise_giris,rol) VALUES(?,?,?,?,?,?,?)",
            (sicil, ad, soyad, f"{EPOSTA[sicil]}@ornek.com", servis._departman_id(dep), giris, rol))
        if kayitli:
            kimlik._sifre_yaz(ids[sicil], DEMO_SIFRE)
    karar_veren = {s: ids["1004"] for s in ids}
    karar_veren["1004"] = ids["1003"]
    for sicil, tur, ofset, sure, durum, aciklama in IZINLER:
        bas, bit = is_gunu(ofset), is_gunu(ofset + sure - 1)
        karar = durum != "Beklemede"
        vt.calistir(
            "INSERT INTO izin_talebi(personel_id,tur_id,baslangic,bitis,is_gunu,aciklama,talep_tarihi,"
            "durum,karar_veren,karar_tarihi,red_gerekcesi) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (ids[sicil], tur, bas.isoformat(), bit.isoformat(), sure, aciklama,
             min(bas, servis.bugun).isoformat(), durum, karar_veren[sicil] if karar else None,
             min(bas, servis.bugun).isoformat() if karar else None,
             "Yoğun dönem" if durum == "Reddedildi" else None))
