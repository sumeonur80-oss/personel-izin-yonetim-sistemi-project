"""Personel İzin Yönetim Sistemi - çalıştır: python main.py"""
import os
import sys
import traceback

from PyQt5.QtCore import QLocale, Qt
from PyQt5.QtWidgets import QApplication, QDialog, QMainWindow, QMessageBox, QScrollArea

import ornek_veri
from arayuz_ortak import ui_yukle
from ekranlar import AnaPanel, IzinOnayEkrani, IzinTalepEkrani, PersonelEkrani, RaporEkrani
from giris import GirisPenceresi, rakam_kutusu
from mantik import IsKuraliHatasi, IzinServisi, KimlikServisi
from rapor import RaporServisi
from veritabani import VeritabaniYoneticisi


class SifreDegistir(QDialog):
    def __init__(self, ust, kimlik, pid):
        super().__init__(ust)
        ui_yukle(self, "sifre_degistir.ui")
        self.kimlik, self.pid = kimlik, pid
        self.kutular = [self.k_eski, self.k_yeni, self.k_tekrar]
        for k in self.kutular:
            rakam_kutusu(k, 8, gizli=True)
        self.btnKaydet.clicked.connect(lambda _: self.kaydet())

    def kaydet(self):
        try:
            self.kimlik.sifre_degistir(self.pid, *(k.text() for k in self.kutular))
        except IsKuraliHatasi as e:
            QMessageBox.warning(self, "Uyarı", str(e))
            return
        QMessageBox.information(self, "Bilgi", "Şifreniz değiştirildi.")
        self.accept()


class AnaPencere(QMainWindow):
    def __init__(self, vt_yolu, bugun=None):
        super().__init__()
        ui_yukle(self, "ana_pencere.ui")
        self.servis = IzinServisi(VeritabaniYoneticisi(vt_yolu), bugun)
        self.kimlik = KimlikServisi(self.servis)
        self.rapor = RaporServisi(self.servis)
        ornek_veri.yukle(self.servis, self.kimlik)
        self.yanMenu.setAttribute(Qt.WA_StyledBackground)
        self.kullanici = self.giris = None
        self.ekranlar, self.menu_dugmeleri = [], []
        for d in (self.btnPanel, self.btnPersonel, self.btnTalep, self.btnOnay, self.btnRapor):
            d.clicked.connect(lambda _, d=d: self.goster(self.menu_dugmeleri.index(d)))
        self.btnSifre.clicked.connect(
            lambda _: SifreDegistir(self, self.kimlik, self.kullanici.id).exec_())
        self.btnCikis.clicked.connect(lambda _: self.cikis())
        self.cikis()

    def _temizle(self):
        """Önceki oturumun ekranlarını ve giriş sayfasını kaldırır."""
        while self.yigin.count():
            w = self.yigin.widget(0)
            self.yigin.removeWidget(w)
            w.deleteLater()
        duzen = self.girisSayfasi.layout()
        while duzen.count():
            duzen.takeAt(0).widget().deleteLater()
        self.ekranlar, self.menu_dugmeleri = [], []

    def cikis(self):
        self._temizle()
        self.kullanici = None
        self.giris = GirisPenceresi(self.kimlik)
        self.giris.giris_basarili.connect(self.oturum_ac)
        kaydirma = QScrollArea()
        kaydirma.setWidgetResizable(True)
        kaydirma.setWidget(self.giris)
        self.girisSayfasi.layout().addWidget(kaydirma)
        self.kok.setCurrentWidget(self.girisSayfasi)

    def oturum_ac(self, kullanici):
        self._temizle()
        self.kullanici = kullanici
        ik, yetkili = kullanici.rol == "İK", kullanici.rol != "Personel"
        for dugme, sinif, izinli in ((self.btnPanel, AnaPanel, True), (self.btnPersonel, PersonelEkrani, ik),
                                     (self.btnTalep, IzinTalepEkrani, True), (self.btnOnay, IzinOnayEkrani, yetkili),
                                     (self.btnRapor, RaporEkrani, True)):
            dugme.setVisible(izinli)
            if not izinli:
                continue
            ekran = sinif(self)
            self.ekranlar.append(ekran)
            self.menu_dugmeleri.append(dugme)
            kaydirma = QScrollArea()
            kaydirma.setWidgetResizable(True)
            kaydirma.setWidget(ekran)
            self.yigin.addWidget(kaydirma)
        self.kok.setCurrentWidget(self.oturumSayfasi)
        self.goster(0)

    def goster(self, i):
        # Kullanıcının kendi bilgisi değişmiş olabilir
        self.kullanici = self.servis.personel(self.kullanici.id)
        k = self.kullanici
        self.kimlikEtiketi.setText(f"{k.ad_soyad}\n{k.rol} · {k.departman}")
        self.ekranlar[i].k = k
        self.ekranlar[i].yenile()
        self.yigin.setCurrentIndex(i)
        for j, d in enumerate(self.menu_dugmeleri):
            d.setChecked(i == j)


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    uygulama = QApplication(sys.argv)
    QLocale.setDefault(QLocale(QLocale.Turkish, QLocale.Turkey))
    uygulama.setStyle("Fusion")

    def hata_yakala(tip, deger, iz):     # beklenmeyen hatada program kapanmasın
        traceback.print_exception(tip, deger, iz)
        QMessageBox.critical(None, "Beklenmeyen hata", str(deger))

    sys.excepthook = hata_yakala
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "piys.db")
    pencere = AnaPencere(yol)
    pencere.show()
    sys.exit(uygulama.exec_())


if __name__ == "__main__":
    main()
