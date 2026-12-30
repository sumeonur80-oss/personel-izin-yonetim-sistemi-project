# Personel İzin Yönetim Sistemi (Python / PyQt5 / SQLite)

## Kurulum ve çalıştırma
Python 3.xx.x veya üstü gerekir. Proje klasöründe:

    pip install -r requirements.txt
    python main.py

Testler: `python -m unittest -v`

## Örnek hesaplar (8 haneli şifre: 20262027)
| Sicil | Ad Soyad | Rol |
|---|---|---|
| 1001 | Zeynep Demir | Personel |
| 1002 | Ahmet Kaya | Personel |
| 1003 | Ayşe Yılmaz | Yönetici (Bilgi İşlem) |
| 1004 | Elif Şahin | İK |
| 1005 | Mehmet Çelik | Personel, **kayıtlı değil** |

Kayıt olmayı denemek için: "Kayıt Ol" > sicil 1005, e-posta mehmet@ornek.com, kendi 8 haneli şifreniz.

## Ekranlar
1. Giriş / Kayıt  2. Ana Panel (grafikli)  3. Personel Yönetimi (İK)
4. İzin Talebi  5. İzin Onayları (Yönetici, İK)  6. Raporlar ve Takvim

## Kurallar
- Yıllık hak: 1-5 yıl (5 dahil) 14, 5-15 yıl 20, 15 yıl ve üzeri 26 gün. Kıdem takvim yılına göre hesaplanır.
- Hafta sonu ve resmi tatiller sayılmaz. Arife yarım günleri hesaba katılmaz.
- Dini bayramlar 2026-2027 için tanımlıdır; sonraki yılları İK, Raporlar ekranından ekler.
- Kimse kendi iznini onaylayamaz. 3 hatalı girişte hesap 30 saniye kilitlenir.

## Qt Designer
Tüm arayüzler `ui/` klasöründedir ve Qt Designer ile açılıp düzenlenebilir. Kod bunları `uic.loadUi` ile
çalışma anında yükler; ayrıca dönüştürme (pyuic5) gerekmez.

| Dosya | İçerik | Python sınıfı |
|---|---|---|
| giris.ui | Ekran 1: Giriş / Kayıt | GirisPenceresi |
| ana_panel.ui | Ekran 2: Ana Panel | AnaPanel |
| personel.ui | Ekran 3: Personel Yönetimi | PersonelEkrani |
| izin_talep.ui | Ekran 4: İzin Talebi | IzinTalepEkrani |
| izin_onay.ui | Ekran 5: İzin Onayı | IzinOnayEkrani |
| rapor.ui | Ekran 6: Rapor ve Takvim | RaporEkrani |
| ana_pencere.ui | Ana pencere ve yan menü | AnaPencere |
| sifre_degistir.ui | Şifre değiştirme penceresi | SifreDegistir |

Notlar:
- Grafik alanları `QWidget` bileşeninin `Grafik` sınıfına yükseltilmesiyle (promote, başlık dosyası
  `arayuz_ortak`) yapılmıştır; Designer'da boş alan görünür.
- Açılır listelerin içeriği, tablo satırları ve düğme bağlantıları kodda doldurulur.
- Designer'da bir bileşenin `objectName` değerini değiştirirseniz koddaki adı da değiştirmelisiniz.

## Dosyalar
- `main.py` ana pencere, `giris.py` ve `ekranlar.py` ekranlar, `arayuz_ortak.py` görünüm
- `modeller.py` sınıflar, `mantik.py` iş kuralları, `veritabani.py` SQLite, `rapor.py` dışa aktarma
- `ornek_veri.py` 5 örnek çalışan (hepsi uydurma veridir)

Veriler `piys.db` dosyasında saklanır; silerseniz örnek veriler yeniden oluşturulur.
