## Kurulum ve çalıştırma
Python 3.xx.x gerekir (Windows'ta Python 3.14.4 ile çalıştırıldı).

1. Sağ üstteki **Code > Download ZIP** ile projeyi indirip klasöre çıkarın.
2. 2. `Personel_Izin_Sistemi_QtDesigner/piys` klasörüne girin, adres çubuğuna `cmd` yazıp Enter'a basın.
3. Kütüphaneleri kurun (yalnızca ilk seferde):

```
py -m pip install -r requirements.txt
```

4. Uygulamayı çalıştırın:

```
py main.py
```
## Uygulamayı kullanmak için gereken bilgiler

Uygulamada 5 örnek çalışan hazır gelir. Giriş için **sicil no** ve **8 haneli şifre** kullanılır.

| Sicil No | Ad Soyad | Departman | Rol | Şifre |
|---|---|---|---|---|
| 1001 | Zeynep Demir | Bilgi İşlem | Personel | 20262027 |
| 1002 | Ahmet Kaya | Bilgi İşlem | Personel | 20262027 |
| 1003 | Ayşe Yılmaz | Bilgi İşlem | Yönetici | 20262027 |
| 1004 | Elif Şahin | İnsan Kaynakları | İK | 20262027 |
| 1005 | Mehmet Çelik | Muhasebe | Personel | Yok (önce kayıt olunmalı) |

### Mehmet Çelik ile kayıt olma
1. Giriş ekranında **Kayıt Ol**'a tıklayın.
2. Sicil No: `1005`, E-posta: `mehmet@ornek.com`
3. Kendi 8 haneli şifrenizi iki kez yazın (`11111111` veya `12345678` gibi kolay şifreler kabul edilmez).

### Roller neleri görebilir?
- **Personel:** Ana panel, izin talebi, kendi raporları ve takvimi
- **Yönetici:** Bunlara ek olarak izin onayları (kendi birimi)
- **İK:** Tüm ekranlar ve tüm çalışanlar, personel yönetimi

> Tüm kişiler ve veriler uydurmadır, yalnızca deneme amaçlıdır.
