"""Varlık sınıfları."""
from dataclasses import dataclass
from datetime import date


@dataclass
class Departman:
    id: int
    ad: str


@dataclass
class IzinTuru:
    id: int
    ad: str
    bakiyeden_duser: bool
    azami_gun: int = None


@dataclass
class Personel:
    id: int
    sicil_no: str
    ad: str
    soyad: str
    eposta: str
    unvan: str
    ise_giris: date
    departman_id: int
    departman: str
    rol: str
    kayitli: bool
    tc_no: str = ""
    telefon: str = ""

    @property
    def ad_soyad(self):
        return f"{self.ad} {self.soyad}"

    def yillik_hak(self, yil):
        """4857 sayılı İş Kanunu m.53: 1-5 yıl (5 dahil) 14, 5-15 yıl 20, 15 ve üzeri 26 gün.
        Kıdem, ilgili takvim yılının sonunda tamamlanan yıl olarak alınır."""
        kidem = yil - self.ise_giris.year
        if kidem < 1:
            return 0
        if kidem <= 5:
            return 14
        return 20 if kidem < 15 else 26


@dataclass
class IzinTalebi:
    id: int
    personel_id: int
    personel: str
    departman_id: int
    departman: str
    tur_id: int
    tur: str
    baslangic: date
    bitis: date
    is_gunu: int
    aciklama: str
    durum: str
    red_gerekcesi: str
    karar_veren: str

    def cakisir(self, bas, bit):
        return self.baslangic <= bit and bas <= self.bitis

    # ---------- durum geçişleri: yalnızca 'Beklemede' olan talep değişebilir ----------
    def _gecis(self, yeni):
        if self.durum != "Beklemede":
            raise ValueError("Yalnızca beklemedeki talepler üzerinde işlem yapılabilir.")
        self.durum = yeni

    def onayla(self):
        self._gecis("Onaylandı")

    def reddet(self, gerekce):
        if not gerekce.strip():
            raise ValueError("Red gerekçesi zorunludur.")
        self._gecis("Reddedildi")
        self.red_gerekcesi = gerekce.strip()

    def iptal_et(self):
        self._gecis("İptal")
