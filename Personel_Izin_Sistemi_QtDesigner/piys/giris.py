"""Ekran 1: Giriş / Kayıt."""
from PyQt5.QtCore import QRegExp, Qt, pyqtSignal
from PyQt5.QtGui import QRegExpValidator
from PyQt5.QtWidgets import QLineEdit, QWidget

from arayuz_ortak import ui_yukle
from mantik import IsKuraliHatasi


def rakam_kutusu(kutu, uzunluk, gizli=False):
    kutu.setMaxLength(uzunluk)
    kutu.setValidator(QRegExpValidator(QRegExp(f"[0-9]{{0,{uzunluk}}}"), kutu))
    if gizli:
        kutu.setEchoMode(QLineEdit.Password)


class GirisPenceresi(QWidget):
    giris_basarili = pyqtSignal(object)

    def __init__(self, kimlik):
        super().__init__()
        ui_yukle(self, "giris.ui")
        self.kimlik = kimlik
        self.setAttribute(Qt.WA_StyledBackground)
        for kutu in (self.sicil, self.k_sicil):
            rakam_kutusu(kutu, 10)
        for kutu in (self.sifre, self.k_sifre, self.k_tekrar):
            rakam_kutusu(kutu, 8, gizli=True)
        for i in range(10):
            getattr(self, f"tus{i}").clicked.connect(lambda _, t=str(i): self._tus(t))
        self.tusTemizle.clicked.connect(lambda _: self._tus("Temizle"))
        self.tusSil.clicked.connect(lambda _: self._tus("Sil"))
        self.goster.toggled.connect(lambda a: self.sifre.setEchoMode(QLineEdit.Normal if a else QLineEdit.Password))
        self.btnGiris.clicked.connect(lambda _: self.giris())
        self.btnKayitSayfasi.clicked.connect(lambda _: self._sayfa(1))
        self.btnKaydet.clicked.connect(lambda _: self.kayit())
        self.btnGeri.clicked.connect(lambda _: self._sayfa(0))
        self.sicil.returnPressed.connect(self.sifre.setFocus)
        self.sifre.returnPressed.connect(self.giris)
        self.k_tekrar.returnPressed.connect(self.kayit)
        self.sayfalar.setCurrentIndex(0)

    def _tus(self, t):
        if t == "Temizle":
            self.sifre.clear()
        elif t == "Sil":
            self.sifre.setText(self.sifre.text()[:-1])
        elif len(self.sifre.text()) < 8:
            self.sifre.setText(self.sifre.text() + t)

    def _sayfa(self, i):
        self.sayfalar.setCurrentIndex(i)
        self.mesaj.clear()
        for k in (self.sifre, self.k_sifre, self.k_tekrar):
            k.clear()

    def _bildir(self, metin, hata=True):
        self.mesaj.setStyleSheet(f"color: {'#b91c1c' if hata else '#15803d'};")
        self.mesaj.setText(metin)

    def giris(self):
        try:
            kullanici = self.kimlik.giris_yap(self.sicil.text(), self.sifre.text())
        except IsKuraliHatasi as e:
            self.sifre.clear()
            self._bildir(str(e))
            return
        self.sifre.clear()
        self.mesaj.clear()
        self.giris_basarili.emit(kullanici)

    def kayit(self):
        try:
            self.kimlik.kayit_ol(self.k_sicil.text(), self.k_eposta.text(),
                                 self.k_sifre.text(), self.k_tekrar.text())
        except IsKuraliHatasi as e:
            self._bildir(str(e))
            return
        sicil = self.k_sicil.text()
        self.k_sicil.clear()
        self.k_eposta.clear()
        self._sayfa(0)
        self.sicil.setText(sicil)
        self.sifre.setFocus()
        self._bildir("Kaydınız tamamlandı. Şifrenizle giriş yapabilirsiniz.", hata=False)
