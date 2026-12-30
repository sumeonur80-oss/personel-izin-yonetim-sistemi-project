"""Testler: python -m unittest -v"""
import os
import tempfile
import unittest
from datetime import date

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication, QMessageBox

from main import AnaPencere
from mantik import IsKuraliHatasi
from ornek_veri import DEMO_SIFRE

app = QApplication.instance() or QApplication([])
QMessageBox.information = QMessageBox.warning = lambda *a, **k: None
QMessageBox.question = lambda *a, **k: QMessageBox.Yes
BUGUN = date(2026, 12, 24)


class Temel(unittest.TestCase):
    bugun = BUGUN

    def setUp(self):
        self.dizin = tempfile.TemporaryDirectory()
        self.p = AnaPencere(os.path.join(self.dizin.name, "t.db"), self.bugun)
        self.s, self.kim = self.p.servis, self.p.kimlik
        self.kisi = {x.sicil_no: x for x in self.s.personeller()}

    def tearDown(self):
        self.s.vt.kapat()
        self.dizin.cleanup()

    def hata(self, f, *a):
        with self.assertRaises(IsKuraliHatasi):
            f(*a)


class Mantik(Temel):
    def test_kayit_ve_giris(self):
        self.hata(self.kim.giris_yap, "1005", "58203917")
        for sifre in ("1234567", "12345678", "11111111", "abcdefgh"):
            self.hata(self.kim.kayit_ol, "1005", "mehmet@ornek.com", sifre, sifre)
        self.hata(self.kim.kayit_ol, "1005", "yanlis@ornek.com", "58203917", "58203917")
        self.hata(self.kim.kayit_ol, "1005", "mehmet@ornek.com", "58203917", "58203918")
        self.kim.kayit_ol("1005", "mehmet@ornek.com", "58203917", "58203917")
        self.assertEqual(self.kim.giris_yap("1005", "58203917").ad, "Mehmet")
        self.hata(self.kim.kayit_ol, "1005", "mehmet@ornek.com", "58203917", "58203917")

    def test_kilit(self):
        for _ in range(3):
            self.hata(self.kim.giris_yap, "1001", "00000001")
        self.hata(self.kim.giris_yap, "1001", DEMO_SIFRE)

    def test_hak_ve_is_gunu(self):
        self.assertEqual([self.kisi[s].yillik_hak(2026) for s in ("1001", "1002", "1003", "1004", "1005")],
                         [20, 20, 26, 14, 14])
        h = self.s.hesap
        self.assertEqual(len(h.is_gunleri(date(2026, 12, 31), date(2027, 1, 4))), 2)   # yılbaşı + hafta sonu
        self.assertEqual(h.ise_donus(date(2026, 12, 31)), date(2027, 1, 4))

    def test_talep_kurallari(self):
        z = self.kisi["1001"].id
        self.hata(self.s.talep_olustur, z, 1, date(2027, 2, 5), date(2027, 2, 1))
        self.hata(self.s.talep_olustur, z, 1, date(2027, 2, 6), date(2027, 2, 7))      # hafta sonu
        self.hata(self.s.talep_olustur, z, 2, date(2027, 2, 1), date(2027, 2, 15))     # mazeret > 5
        self.hata(self.s.talep_olustur, z, 1, date(2027, 2, 1), date(2027, 3, 31))     # bakiye
        self.s.talep_olustur(z, 1, date(2027, 2, 1), date(2027, 2, 5))
        self.hata(self.s.talep_olustur, z, 1, date(2027, 2, 5), date(2027, 2, 8))      # çakışma
        self.assertEqual(self.s.bakiye(z, 2027, bekleyen_dahil=True) , 20 - 5 - self._bekleyen_2027(z) + 5)

    def _bekleyen_2027(self, pid):
        h = self.s.hesap
        return sum(1 for x in self.s.talepler(personel_id=pid) if x.durum == "Beklemede" and x.tur_id == 1
                   for g in h.is_gunleri(x.baslangic, x.bitis) if g.year == 2027)

    def test_onay_yetkileri(self):
        z, a, yon, ik = (self.kisi[s] for s in ("1001", "1002", "1003", "1004"))
        bekleyen = {x.personel_id: x for x in self.s.talepler(durum="Beklemede")}
        self.hata(self.s.onayla, z, bekleyen[a.id].id)
        self.hata(self.s.onayla, ik, bekleyen[ik.id].id)                 # kendi izni
        self.hata(self.s.onayla, yon, bekleyen[self.kisi["1005"].id].id)  # başka birim
        self.hata(self.s.reddet, yon, bekleyen[z.id].id, "  ")
        once = self.s.bakiye(z.id, 2027)
        self.s.onayla(yon, bekleyen[z.id].id)
        self.assertLess(self.s.bakiye(z.id, 2027), once)
        self.hata(self.s.onayla, yon, bekleyen[z.id].id)
        self.s.onayla(yon, bekleyen[ik.id].id)
        self.hata(self.s.iptal_et, z, bekleyen[a.id].id)
        self.s.iptal_et(a, bekleyen[a.id].id)

    def test_ornek_veri_tutarli(self):
        for x in self.s.talepler():
            self.assertEqual(x.is_gunu, len(self.s.hesap.is_gunleri(x.baslangic, x.bitis)))
            if x.durum in ("Onaylandı", "Beklemede"):
                self.s.kontrol_et(x.personel_id, x.tur_id, x.baslangic, x.bitis, haric=x.id)

    def test_personel_yonetimi(self):
        ik = self.kisi["1004"]
        args = ("1006", "Can", "Aydın", "can@ornek.com", "Satış", date(2025, 1, 6), "Personel")
        self.hata(self.s.personel_kaydet, self.kisi["1001"], None, *args)
        pid = self.s.personel_kaydet(ik, None, *args)
        self.hata(self.s.personel_kaydet, ik, None, *args)
        self.hata(self.s.personel_sil, ik, ik.id)
        self.s.personel_sil(ik, pid)
        self.assertEqual(len(self.s.personeller()), 5)


class Ekler(Temel):
    def test_tur_devreden_tatil(self):
        ik, z = self.kisi["1004"], self.kisi["1001"]
        self.hata(self.s.tur_kaydet, z, None, "Doğum İzni", False, 0)
        self.hata(self.s.tur_kaydet, ik, None, "yıllık izin", False, 0)
        self.s.tur_kaydet(ik, None, "Doğum İzni", False, 0)
        self.assertEqual(len(self.s.turler()), 5)
        once = self.s.bakiye(z.id, 2026)
        self.s.personel_kaydet(ik, z.id, z.sicil_no, z.ad, z.soyad, z.eposta, z.departman, z.ise_giris,
                               z.rol, "", "", 4)
        self.assertEqual(self.s.bakiye(z.id, 2026), once + 4)
        x = self.s.talepler(personel_id=z.id, durum="Beklemede")[0]
        self.s.tatil_ekle(ik, x.baslangic, "Deneme")
        self.assertEqual(self.s.talepler(personel_id=z.id, durum="Beklemede")[0].is_gunu, x.is_gunu - 1)

    def test_yeni_arayuz_islevleri(self):
        self.p.oturum_ac(self.kisi["1004"])
        ana, personel, talep, onay, rapor = self.p.ekranlar
        self.p.goster(2)
        talep.kisi.setCurrentIndex(talep.kisi.findData(self.kisi["1005"].id))
        talep.bas.setDate(talep.bas.date().addDays(90))
        self.assertEqual(talep.bit.date(), talep.bas.date())
        n = len(self.s.talepler(personel_id=self.kisi["1005"].id))
        talep.gonder()
        self.assertEqual(len(self.s.talepler(personel_id=self.kisi["1005"].id)), n + 1)
        self.p.goster(4)
        rapor.ara.setText("ahmet")
        self.assertEqual({x.personel for x in rapor.filtrelenmis()}, {"Ahmet Kaya"})
        rapor.aralik.setChecked(True)
        rapor.r_bit.setDate(rapor.r_bas.date())
        self.assertEqual(rapor.liste.rowCount(), 0)
        rapor.tur_adi.setText("Evlilik İzni")
        rapor.tur_kaydet()
        self.assertIn("Evlilik İzni", [x.ad for x in self.s.turler()])


class Tasarim(unittest.TestCase):
    def test_ui_dosyalari_derlenir(self):
        import glob
        import io
        from PyQt5 import uic
        dosyalar = glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "*.ui"))
        self.assertEqual(len(dosyalar), 8)
        for yol in dosyalar:
            cikti = io.StringIO()
            uic.compileUi(yol, cikti)
            compile(cikti.getvalue(), yol, "exec")


class Arayuz(Temel):
    def test_yerlesim_pencereyi_doldurur(self):
        self.p.show()
        self.p.resize(1150, 760)
        app.processEvents()
        self.assertIsNotNone(self.p.centralWidget())
        self.assertGreater(self.p.kok.width(), 1100)
        self.assertGreater(self.p.giris.width(), 1000)
        self.p.oturum_ac(self.kisi["1004"])
        app.processEvents()
        for i, ekran in enumerate(self.p.ekranlar):
            self.p.goster(i)
            app.processEvents()
            self.assertGreater(ekran.width(), 850)
            self.assertIsNotNone(ekran.layout())

    def test_tekrarli_giris_cikis(self):
        for i in range(30):
            self.p.cikis()
            self.p.oturum_ac(self.kisi[("1001", "1003", "1004")[i % 3]])
            for j in range(len(self.p.ekranlar)):
                self.p.menu_dugmeleri[j].click()
            app.processEvents()
        self.assertEqual(self.p.yigin.count(), len(self.p.ekranlar))
        self.p.btnCikis.click()
        app.processEvents()
        self.assertEqual(self.p.yigin.count(), 0)
        self.assertEqual(self.p.girisSayfasi.layout().count(), 1)

    def test_tum_ekranlar_her_rolde(self):
        for sicil, adet in (("1001", 3), ("1003", 4), ("1004", 5)):
            self.p.cikis()
            self.p.giris.sicil.setText(sicil)
            for r in DEMO_SIFRE:
                self.p.giris._tus(r)
            self.p.giris.giris()
            self.assertEqual(len(self.p.ekranlar), adet)
            for i in range(adet):
                self.p.goster(i)
                for tablo_adi in ("liste",):
                    tbl = getattr(self.p.ekranlar[i], tablo_adi)
                    if tbl.rowCount():
                        tbl.selectRow(0)

    def test_dugmeler(self):
        self.p.oturum_ac(self.kisi["1004"])
        ana, personel, talep, onay, rapor = self.p.ekranlar
        self.p.goster(1)
        personel.ekle()                       # boş form: uyarı, çökme yok
        personel.guncelle(); personel.sil(); personel.sifirla()
        personel.liste.selectRow(0)
        personel.guncelle()
        personel.ara.setText("ZEYNEP")
        self.assertEqual(personel.liste.rowCount(), 1)
        self.p.goster(2)
        talep.iptal()
        onceki = talep.liste.rowCount()
        talep.bas.setDate(talep.bas.date().addDays(70))
        talep.bit.setDate(talep.bas.date())
        talep.gonder()
        self.assertEqual(talep.liste.rowCount(), onceki + 1)
        talep.liste.selectRow(0)
        talep.iptal()
        self.p.goster(3)
        onay.onayla()
        onay.liste.selectRow(0); onay.reddet()          # gerekçesiz: uyarı
        onay.liste.selectRow(0); onay.onayla()
        onay.liste.selectRow(0); onay.gerekce.setText("Yoğunluk"); onay.reddet()
        onay.durum.setCurrentIndex(0)
        self.p.goster(4)
        for i in range(12):
            rapor.ay.setCurrentIndex(i)
        for i in range(5):
            rapor.yil.setCurrentIndex(i)
        rapor.yil.setCurrentIndex(2)
        for tur, yaz in (("csv", self.p.rapor.csv_yaz), ("pdf", self.p.rapor.pdf_yaz)):
            yol = os.path.join(self.dizin.name, "r." + tur)
            yaz(yol, rapor.filtrelenmis())
            self.assertGreater(os.path.getsize(yol), 100)


class BaskaTarihler(unittest.TestCase):
    def test_her_acilis_gununde_ornek_veri_gecerli(self):
        for g in (date(2026, 1, 2), date(2026, 3, 20), date(2026, 5, 30), date(2027, 1, 1), date(2027, 6, 15)):
            with self.subTest(g=g), tempfile.TemporaryDirectory() as d:
                p = AnaPencere(os.path.join(d, "t.db"), g)
                for x in p.servis.talepler():
                    if x.durum in ("Onaylandı", "Beklemede"):
                        p.servis.kontrol_et(x.personel_id, x.tur_id, x.baslangic, x.bitis, haric=x.id)
                p.servis.vt.kapat()


if __name__ == "__main__":
    unittest.main()
