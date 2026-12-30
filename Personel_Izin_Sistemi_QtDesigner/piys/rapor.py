"""İstatistik hazırlama ve CSV / PDF dışa aktarma."""
import csv
import html

BASLIKLAR = ["Personel", "Departman", "İzin Türü", "Başlangıç", "Bitiş", "İş Günü", "Durum", "Açıklama"]


class RaporServisi:
    def __init__(self, servis):
        self.servis = servis

    def aylik_gunler(self, talepler, aylar):
        """aylar: [(yıl, ay)] -> onaylı izinlerin iş günü sayıları."""
        hesap = self.servis.hesap
        sayac = dict.fromkeys(aylar, 0)
        for t in talepler:
            if t.durum == "Onaylandı":
                for g in hesap.is_gunleri(t.baslangic, t.bitis):
                    if (g.year, g.month) in sayac:
                        sayac[(g.year, g.month)] += 1
        return [sayac[a] for a in aylar]

    def departman_gunleri(self, talepler, yil):
        hesap = self.servis.hesap
        sonuc = {}
        for t in talepler:
            if t.durum == "Onaylandı":
                n = sum(1 for g in hesap.is_gunleri(t.baslangic, t.bitis) if g.year == yil)
                if n:
                    sonuc[t.departman] = sonuc.get(t.departman, 0) + n
        return sonuc

    @staticmethod
    def satirlar(talepler):
        return [[t.personel, t.departman, t.tur, f"{t.baslangic:%d.%m.%Y}", f"{t.bitis:%d.%m.%Y}",
                 t.is_gunu, t.durum, t.aciklama] for t in talepler]

    def csv_yaz(self, yol, talepler):
        def guvenli(v):     # Excel'de formül çalıştırılmasını engeller
            s = str(v)
            return "'" + s if s.startswith(("=", "+", "-", "@")) else s
        with open(yol, "w", newline="", encoding="utf-8-sig") as f:
            y = csv.writer(f, delimiter=";")
            y.writerow(BASLIKLAR)
            y.writerows([guvenli(v) for v in s] for s in self.satirlar(talepler))

    def pdf_yaz(self, yol, talepler):
        from PyQt5.QtGui import QTextDocument
        from PyQt5.QtPrintSupport import QPrinter
        satir = lambda h, et: "<tr>" + "".join(f"<{et}>{html.escape(str(v))}</{et}>" for v in h) + "</tr>"
        belge = QTextDocument()
        belge.setHtml("<h2>Personel İzin Raporu</h2><table border='1' cellspacing='0' cellpadding='4' width='100%'>"
                      + satir(BASLIKLAR, "th") + "".join(satir(s, "td") for s in self.satirlar(talepler))
                      + "</table>")
        yazici = QPrinter()
        yazici.setOutputFormat(QPrinter.PdfFormat)
        yazici.setOutputFileName(yol)
        yazici.setOrientation(QPrinter.Landscape)
        belge.print_(yazici)
