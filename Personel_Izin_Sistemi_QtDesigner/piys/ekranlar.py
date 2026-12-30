"""Ekran 2-6."""
import calendar
from datetime import date

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QFileDialog, QHeaderView, QMessageBox, QTableWidgetItem, QWidget

from arayuz_ortak import doldur, esnet, qtarih, secili, ui_yukle
from mantik import ROLLER, IsKuraliHatasi

AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
DURUMLAR = ["Beklemede", "Onaylandı", "Reddedildi", "İptal"]


def t(d):
    return f"{d:%d.%m.%Y}"


def doldur_kombo(k, secenekler, tumu=None):
    if tumu:
        k.addItem(tumu, None)
    for metin, veri in secenekler:
        k.addItem(metin, veri)


def bagla(dugme, islem):
    dugme.clicked.connect(lambda _=False: islem())


class Ekran(QWidget):
    ui = ""

    def __init__(self, uygulama):
        super().__init__()
        ui_yukle(self, self.ui)
        self.setAttribute(Qt.WA_StyledBackground)
        self.servis, self.rapor, self.k = uygulama.servis, uygulama.rapor, uygulama.kullanici

    def onay_sor(self, metin):
        return QMessageBox.question(self, "Onay", metin, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def bilgi(self, metin):
        QMessageBox.information(self, "Bilgi", metin)

    def dene(self, islem, basari=None):
        try:
            islem()
        except (IsKuraliHatasi, OSError) as e:
            QMessageBox.warning(self, "Uyarı", str(e))
            return False
        self.yenile()
        if basari:
            self.bilgi(basari)
        return True


class AnaPanel(Ekran):
    ui = "ana_panel.ui"

    def __init__(self, u):
        super().__init__(u)
        self.degerler = [self.degerToplam, self.degerKalan, self.degerBekleyen, self.degerIzinde, self.degerBuAy]
        esnet(self.liste)
        self.liste.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeToContents)

    def yenile(self):
        s, bugun = self.servis, self.servis.bugun
        talepler = s.gorunur_talepler(self.k)
        onayli = [x for x in talepler if x.durum == "Onaylandı"]
        ay_onay = [x for x in onayli if (x.baslangic.year, x.baslangic.month) == (bugun.year, bugun.month)]
        izinde = {x.personel_id for x in onayli if x.baslangic <= bugun <= x.bitis}
        kisiler = {p.id: p for p in s.personeller()}
        kapsam = [p for p in kisiler.values()
                  if self.k.rol == "İK" or (self.k.rol == "Yönetici" and p.departman_id == self.k.departman_id)
                  or p.id == self.k.id]
        for e, v in zip(self.degerler, (len(kapsam), f"{s.bakiye(self.k.id, bugun.year)} gün",
                                        sum(x.durum == "Beklemede" for x in talepler),
                                        f"{len(izinde)} kişi", len(ay_onay))):
            e.setText(str(v))
        hesap = s.hesap
        satirlar = []
        for x in (x for x in onayli if x.bitis >= bugun):
            if x.baslangic <= bugun:
                kalan = len(hesap.is_gunleri(bugun, x.bitis))
                durum = f"İzinde · {kalan} gün kaldı"
            else:
                durum = f"{(x.baslangic - bugun).days} gün sonra"
            sicil = kisiler[x.personel_id].sicil_no if x.personel_id in kisiler else "—"
            satirlar.append([sicil, x.personel, x.departman, x.tur, t(x.baslangic), t(x.bitis),
                             t(hesap.ise_donus(x.bitis)), durum])
        doldur(self.liste, satirlar)
        ilk = bugun.year * 12 + bugun.month - 1 - 6
        aylar = [(n // 12, n % 12 + 1) for n in range(ilk, ilk + 9)]
        self.grafik.ciz([f"{AYLAR[a - 1]}\n{y}" for y, a in aylar], self.rapor.aylik_gunler(talepler, aylar))


class PersonelEkrani(Ekran):
    ui = "personel.ui"

    def __init__(self, u):
        super().__init__(u)
        self.pid = None
        esnet(self.liste)
        self.liste.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        doldur_kombo(self.rol, [(r, r) for r in ROLLER])
        self.giris.setDate(qtarih(self.servis.bugun))
        self.ara.textChanged.connect(lambda _: self.listele())
        self.f_dep.currentIndexChanged.connect(lambda _: self.listele())
        self.liste.itemSelectionChanged.connect(self.sec)
        for d, islem in ((self.btnEkle, self.ekle), (self.btnGuncelle, self.guncelle), (self.btnSil, self.sil),
                         (self.btnSifirla, self.sifirla), (self.btnTemizle, self.temizle)):
            bagla(d, islem)

    def yenile(self):
        secim = self.f_dep.currentData()
        self.f_dep.blockSignals(True)
        self.f_dep.clear()
        self.f_dep.addItem("Tüm departmanlar", None)
        self.dep.clear()
        for d in self.servis.departmanlar():
            self.f_dep.addItem(d.ad, d.id)
            self.dep.addItem(d.ad)
        self.f_dep.setCurrentIndex(max(0, self.f_dep.findData(secim)))
        self.f_dep.blockSignals(False)
        self.temizle()
        self.listele()

    def listele(self):
        kisiler = self.servis.personeller(self.ara.text(), self.f_dep.currentData())
        yil = self.servis.bugun.year
        doldur(self.liste, [[p.sicil_no, p.ad_soyad, p.departman, t(p.ise_giris), p.rol,
                             f"{max(0, yil - p.ise_giris.year)} yıl", p.yillik_hak(yil),
                             f"{self.servis.bakiye(p.id, yil)} gün", "Var" if p.kayitli else "Yok"]
                            for p in kisiler], [p.id for p in kisiler])
        if self.pid is not None:
            self.temizle()

    def sec(self):
        pid = secili(self.liste)
        if pid is None:
            return
        p = self.servis.personel(pid)
        self.pid = pid
        for w, v in ((self.sicil, p.sicil_no), (self.ad, p.ad), (self.soyad, p.soyad), (self.eposta, p.eposta)):
            w.setText(v)
        self.tc.setText(p.tc_no)
        self.telefon.setText(p.telefon)
        self.devreden.setValue(self.servis.devreden(pid, self.servis.bugun.year))
        self.dep.setCurrentText(p.departman)
        self.giris.setDate(qtarih(p.ise_giris))
        self.rol.setCurrentText(p.rol)

    def temizle(self):
        self.pid = None
        self.liste.clearSelection()
        for w in (self.sicil, self.ad, self.soyad, self.eposta, self.tc, self.telefon):
            w.clear()
        self.devreden.setValue(0)
        self.dep.setCurrentIndex(-1)
        self.dep.setEditText("")
        self.giris.setDate(qtarih(self.servis.bugun))
        self.rol.setCurrentIndex(0)

    def _kaydet(self, pid, mesaj):
        self.dene(lambda: self.servis.personel_kaydet(
            self.k, pid, self.sicil.text(), self.ad.text(), self.soyad.text(), self.eposta.text(),
            self.dep.currentText(), self.giris.date().toPyDate(), self.rol.currentText(),
            self.tc.text(), self.telefon.text(), self.devreden.value()), mesaj)

    def ekle(self):
        self._kaydet(None, "Personel eklendi. Kişi giriş ekranından 'Kayıt Ol' ile şifresini belirlemeli.")

    def guncelle(self):
        if self.pid is None:
            return self.bilgi("Önce listeden bir personel seçin.")
        self._kaydet(self.pid, "Personel güncellendi.")

    def sil(self):
        if self.pid is None:
            return self.bilgi("Önce listeden bir personel seçin.")
        if self.onay_sor("Personel pasife alınacak ve bekleyen talepleri iptal edilecek. Emin misiniz?"):
            self.dene(lambda: self.servis.personel_sil(self.k, self.pid))

    def sifirla(self):
        if self.pid is None:
            return self.bilgi("Önce listeden bir personel seçin.")
        if self.pid == self.k.id:
            return self.bilgi("Kendi şifreniz için sol menüdeki 'Şifre Değiştir'i kullanın.")
        if self.onay_sor("Kişinin şifresi silinecek; yeniden kayıt olması gerekecek. Devam edilsin mi?"):
            self.dene(lambda: self.servis.sifre_sifirla(self.k, self.pid), "Şifre sıfırlandı.")


class IzinTalepEkrani(Ekran):
    ui = "izin_talep.ui"

    def __init__(self, u):
        super().__init__(u)
        esnet(self.liste)
        self.lblKisi.setVisible(self.k.rol == "İK")
        self.kisi.setVisible(self.k.rol == "İK")
        ilk_is_gunu = self.servis.hesap.ise_donus(self.servis.bugun)
        self.bas.setDate(qtarih(ilk_is_gunu))
        self.bit.setDate(qtarih(ilk_is_gunu))
        doldur_kombo(self.filtre, [(d, d) for d in DURUMLAR], "Tüm durumlar")
        self.tur.currentIndexChanged.connect(lambda _: self.hesapla())
        self.kisi.currentIndexChanged.connect(lambda _: self.yenile_secim())
        self.bas.dateChanged.connect(self.bas_degisti)
        self.bit.dateChanged.connect(lambda _: self.hesapla())
        self.filtre.currentIndexChanged.connect(lambda _: self.listele())
        bagla(self.gonder_dugmesi, self.gonder)
        bagla(self.btnIptal, self.iptal)

    def pid(self):
        return self.kisi.currentData() if self.k.rol == "İK" else self.k.id

    def bas_degisti(self, d):
        if self.bit.date() < d:
            self.bit.setDate(d)
        self.hesapla()

    def yenile_secim(self):
        self.listele()
        self.hesapla()

    def _degerler(self):
        return (self.tur.currentData(), self.bas.date().toPyDate(), self.bit.date().toPyDate())

    def hesapla(self):
        tur, bas, bit = self._degerler()
        try:
            n = self.servis.kontrol_et(self.pid(), tur, bas, bit)
        except IsKuraliHatasi as e:
            self.ozet.setStyleSheet("background:#fee2e2; color:#991b1b; padding:8px; border-radius:7px;")
            self.ozet.setText(str(e))
            self.gonder_dugmesi.setEnabled(False)
            return
        satirlar = [f"Hesaplanan iş günü: {n}",
                    f"İşe dönüş: {t(self.servis.hesap.ise_donus(bit))}",
                    f"{bas.year} kullanılabilir yıllık izin: "
                    f"{self.servis.bakiye(self.pid(), bas.year, bekleyen_dahil=True)} gün"]
        cakisan = sorted({x.personel for x in self.servis.cakisanlar(self.pid(), bas, bit)})
        if cakisan:
            satirlar.append("Uyarı: aynı tarihlerde biriminizde izinli/talepli: " + ", ".join(cakisan))
        if bas < self.servis.bugun:
            satirlar.append("Uyarı: geçmiş tarihli talep.")
        renk = "#fef3c7" if cakisan or bas < self.servis.bugun else "#dcfce7"
        self.ozet.setStyleSheet(f"background:{renk}; padding:8px; border-radius:7px;")
        self.ozet.setText("\n".join(satirlar))
        self.gonder_dugmesi.setEnabled(True)

    def listele(self):
        liste = self.servis.talepler(personel_id=self.pid(), durum=self.filtre.currentData())[::-1]
        doldur(self.liste, [[x.tur, t(x.baslangic), t(x.bitis), x.is_gunu, x.durum, x.red_gerekcesi]
                            for x in liste], [x.id for x in liste])

    def yenile(self):
        secim_kisi, secim_tur = self.kisi.currentData(), self.tur.currentData()
        for kutu, secenekler, secim in (
                (self.kisi, [(f"{p.sicil_no} · {p.ad_soyad}", p.id) for p in self.servis.personeller()],
                 secim_kisi or self.k.id),
                (self.tur, [(x.ad, x.id) for x in self.servis.turler()], secim_tur)):
            kutu.blockSignals(True)
            kutu.clear()
            for metin, veri in secenekler:
                kutu.addItem(metin, veri)
            kutu.setCurrentIndex(max(0, kutu.findData(secim)))
            kutu.blockSignals(False)
        self.yenile_secim()

    def gonder(self):
        tur, bas, bit = self._degerler()
        if bas < self.servis.bugun and not self.onay_sor("Geçmiş tarihli izin talebi. Yine de gönderilsin mi?"):
            return
        if self.dene(lambda: self.servis.talep_olustur(self.pid(), tur, bas, bit, self.aciklama.toPlainText()),
                     "Talebiniz onaya gönderildi."):
            self.aciklama.clear()

    def iptal(self):
        tid = secili(self.liste)
        if tid is None:
            return self.bilgi("Önce bir talep seçin.")
        if self.onay_sor("Seçili talep iptal edilsin mi?"):
            self.dene(lambda: self.servis.iptal_et(self.k, tid))  # yalnız kendi talebi


class IzinOnayEkrani(Ekran):
    ui = "izin_onay.ui"

    def __init__(self, u):
        super().__init__(u)
        esnet(self.liste)
        doldur_kombo(self.durum, [(d, d) for d in DURUMLAR], "Tüm durumlar")
        self.durum.setCurrentIndex(1)
        self.durum.currentIndexChanged.connect(lambda _: self.yenile())
        self.liste.itemSelectionChanged.connect(self.sec)
        bagla(self.btnOnayla, self.onayla)
        bagla(self.btnReddet, self.reddet)

    def yenile(self):
        liste = self.servis.onay_listesi(self.k, durum=self.durum.currentData())
        satirlar = []
        for x in liste:
            n = len({c.personel_id for c in self.servis.cakisanlar(x.personel_id, x.baslangic, x.bitis, x.id)})
            satirlar.append([x.personel, x.tur, t(x.baslangic), t(x.bitis), x.is_gunu,
                             self.servis.bakiye(x.personel_id, x.baslangic.year),
                             f"⚠ {n} kişi" if n else "—", x.durum])
        doldur(self.liste, satirlar, [x.id for x in liste])
        self.gerekce.clear()
        self.detay.setText("Listeden bir talep seçin." if liste else "Bu filtrede talep yok.")

    def sec(self):
        tid = secili(self.liste)
        x = next((x for x in self.servis.talepler() if x.id == tid), None)
        if x is None:
            return
        metin = (f"{x.personel} ({x.departman}) · {x.tur} · {t(x.baslangic)} - {t(x.bitis)} ({x.is_gunu} iş günü)\n"
                 f"Açıklama: {x.aciklama or '—'}")
        for c in self.servis.cakisanlar(x.personel_id, x.baslangic, x.bitis, x.id):
            metin += f"\n⚠ Çakışma: {c.personel} {t(c.baslangic)} - {t(c.bitis)} ({c.durum})"
        if x.karar_veren:
            metin += f"\nKararı veren: {x.karar_veren}"
        if x.red_gerekcesi:
            metin += f"\nRed gerekçesi: {x.red_gerekcesi}"
        self.detay.setText(metin)

    def onayla(self):
        tid = secili(self.liste)
        if tid is None:
            return self.bilgi("Önce bir talep seçin.")
        self.dene(lambda: self.servis.onayla(self.k, tid), "Talep onaylandı.")

    def reddet(self):
        tid = secili(self.liste)
        if tid is None:
            return self.bilgi("Önce bir talep seçin.")
        metin = self.gerekce.text()
        self.dene(lambda: self.servis.reddet(self.k, tid, metin), "Talep reddedildi.")


class RaporEkrani(Ekran):
    ui = "rapor.ui"

    def __init__(self, u):
        super().__init__(u)
        bugun = self.servis.bugun
        doldur_kombo(self.yil, [(str(y), y) for y in range(bugun.year - 2, bugun.year + 3)])
        self.yil.setCurrentIndex(2)
        doldur_kombo(self.ay, [(a, i + 1) for i, a in enumerate(AYLAR)])
        self.ay.setCurrentIndex(bugun.month - 1)
        doldur_kombo(self.durum, [(d, d) for d in DURUMLAR], "Tüm durumlar")
        self.r_bas.setDate(qtarih(date(bugun.year, 1, 1)))
        self.r_bit.setDate(qtarih(date(bugun.year, 12, 31)))
        self.tatil_tarihi.setDate(qtarih(bugun))
        for w in (self.yil, self.ay, self.dep, self.tur, self.durum):
            w.currentIndexChanged.connect(lambda _: self.guncelle())
        self.ara.textChanged.connect(lambda _: self.guncelle())
        self.aralik.toggled.connect(lambda _: self.guncelle())
        self.r_bas.dateChanged.connect(lambda _: self.guncelle())
        self.r_bit.dateChanged.connect(lambda _: self.guncelle())
        self.tur_sec.currentIndexChanged.connect(lambda _: self.tur_secildi())
        for d, islem in ((self.btnCsv, lambda: self.aktar("csv")), (self.btnPdf, lambda: self.aktar("pdf")),
                         (self.btnTatilEkle, self.tatil_ekle), (self.btnTatilSil, self.tatil_sil),
                         (self.btnTurKaydet, self.tur_kaydet)):
            bagla(d, islem)
        ik = self.k.rol == "İK"
        for w in (self.dep, self.kartTatil, self.kartTur):
            w.setVisible(ik)
        esnet(self.takvim)
        self.takvim.setSelectionMode(self.takvim.NoSelection)
        self.takvim.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        esnet(self.liste)

    def filtrelenmis(self):
        y = self.yil.currentData()
        filtre = dict(durum=self.durum.currentData(), tur_id=self.tur.currentData(),
                      bas=date(y, 1, 1), bit=date(y, 12, 31))
        if self.k.rol == "İK":
            filtre["departman_id"] = self.dep.currentData()
        if self.aralik.isChecked():
            filtre.update(bas=max(filtre["bas"], self.r_bas.date().toPyDate()),
                          bit=min(filtre["bit"], self.r_bit.date().toPyDate()))
            if filtre["bas"] > filtre["bit"]:
                return []
        liste = self.servis.gorunur_talepler(self.k, **filtre)
        if self.ara.text().strip():
            kisiler = {p.id for p in self.servis.personeller(self.ara.text())}
            liste = [x for x in liste if x.personel_id in kisiler]
        return liste

    def yenile(self):
        secim = self.dep.currentData()
        self.dep.blockSignals(True)
        self.dep.clear()
        self.dep.addItem("Tüm departmanlar", None)
        for d in self.servis.departmanlar():
            self.dep.addItem(d.ad, d.id)
        self.dep.setCurrentIndex(max(0, self.dep.findData(secim)))
        self.dep.blockSignals(False)
        turler = [(x.ad, x.id) for x in self.servis.turler()]
        kutular = [(self.tur, "Tüm türler")]
        if self.k.rol == "İK":
            kutular.append((self.tur_sec, "— Yeni tür —"))
        for kutu, ilk in kutular:
            secim = kutu.currentData()
            kutu.blockSignals(True)
            kutu.clear()
            kutu.addItem(ilk, None)
            for metin, veri in turler:
                kutu.addItem(metin, veri)
            kutu.setCurrentIndex(max(0, kutu.findData(secim)))
            kutu.blockSignals(False)
        if self.k.rol == "İK":
            self.tur_secildi()
        self.guncelle()

    def tur_secildi(self):
        x = next((x for x in self.servis.turler() if x.id == self.tur_sec.currentData()), None)
        self.tur_adi.setText(x.ad if x else "")
        self.tur_duser.setChecked(bool(x and x.bakiyeden_duser))
        self.tur_azami.setValue((x.azami_gun or 0) if x else 0)

    def tur_kaydet(self):
        self.dene(lambda: self.servis.tur_kaydet(
            self.k, self.tur_sec.currentData(), self.tur_adi.text(), self.tur_duser.isChecked(),
            self.tur_azami.value()), "İzin türü kaydedildi.")

    def guncelle(self):
        yil, ay = self.yil.currentData(), self.ay.currentData()
        liste = self.filtrelenmis()
        doldur(self.liste, self.rapor.satirlar(liste))
        aylar = [(yil, a) for a in range(1, 13)]
        gunler = self.rapor.aylik_gunler(liste, aylar)
        self.g_ay.ciz(AYLAR, gunler)
        dep = self.rapor.departman_gunleri(liste, yil)
        self.g_dep.ciz(list(dep), list(dep.values()), pasta=True)
        say = lambda d: sum(x.durum == d for x in liste)
        self.ozet.setText(f"{yil}: toplam onaylı izin {sum(gunler)} iş günü · onaylanan {say('Onaylandı')} · "
                          f"reddedilen {say('Reddedildi')} · bekleyen {say('Beklemede')}")
        self.takvim_ciz(yil, ay, liste)

    def takvim_ciz(self, yil, ay, liste):
        haftalar = calendar.Calendar().monthdatescalendar(yil, ay)
        tatiller = self.servis.tatiller()
        self.takvim.clearContents()
        self.takvim.setRowCount(len(haftalar))
        for i, hafta in enumerate(haftalar):
            for j, g in enumerate(hafta):
                if g.month != ay:
                    continue
                satirlar, renk = [str(g.day)], None
                if g in tatiller:
                    satirlar.append(tatiller[g])
                    renk = "#fecaca"
                elif g.weekday() >= 5:
                    renk = "#e5e7eb"
                else:
                    o_gun = [x for x in liste if x.durum in ("Onaylandı", "Beklemede") and x.cakisir(g, g)]
                    satirlar += [x.personel for x in o_gun]
                    if o_gun:
                        renk = "#bfdbfe" if any(x.durum == "Onaylandı" for x in o_gun) else "#fde68a"
                h = QTableWidgetItem("\n".join(satirlar))
                h.setTextAlignment(Qt.AlignTop | Qt.AlignLeft)
                h.setToolTip(h.text())
                if renk:
                    h.setBackground(QColor(renk))
                self.takvim.setItem(i, j, h)
        self.takvim.resizeRowsToContents()
        yukseklik = self.takvim.horizontalHeader().sizeHint().height() + 12
        yukseklik += sum(self.takvim.rowHeight(i) for i in range(len(haftalar)))
        self.takvim.setFixedHeight(yukseklik)

    def aktar(self, tur):
        yol, _ = QFileDialog.getSaveFileName(self, "Kaydet", f"izin_raporu.{tur}", f"{tur.upper()} (*.{tur})")
        if not yol:
            return
        if not yol.lower().endswith("." + tur):
            yol += "." + tur
        yaz = self.rapor.csv_yaz if tur == "csv" else self.rapor.pdf_yaz
        self.dene(lambda: yaz(yol, self.filtrelenmis()), f"Rapor kaydedildi:\n{yol}")

    def tatil_ekle(self):
        if self.dene(lambda: self.servis.tatil_ekle(self.k, self.tatil_tarihi.date().toPyDate(),
                                                    self.tatil_adi.text()), "Tatil eklendi."):
            self.tatil_adi.clear()

    def tatil_sil(self):
        g = self.tatil_tarihi.date().toPyDate()
        if g not in self.servis.tatiller():
            return self.bilgi("Seçili tarihte tanımlı tatil yok.")
        if self.onay_sor(f"{t(g)} tatili silinsin mi?"):
            self.dene(lambda: self.servis.tatil_sil(self.k, g))
