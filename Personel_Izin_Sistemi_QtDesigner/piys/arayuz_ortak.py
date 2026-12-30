"""Ortak görünüm bileşenleri."""
import os

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from PyQt5 import uic
from PyQt5.QtCore import QDate, Qt
from PyQt5.QtWidgets import QHeaderView, QTableWidgetItem

UI_DIZINI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")


def ui_yukle(pencere, dosya):
    """Qt Designer dosyasını verilen pencereye yükler (görünüm .ui içindedir)."""
    uic.loadUi(os.path.join(UI_DIZINI, dosya), pencere)


DURUM_RENKLERI = {"Onaylandı": "#15803d", "Beklemede": "#b45309", "Reddedildi": "#b91c1c", "İptal": "#6b7280"}


def qtarih(d):
    return QDate(d.year, d.month, d.day)


def esnet(t):
    """Sütunları tablo genişliğine yayar (Designer'da ayarlanamayan özellik)."""
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)


def doldur(t, satirlar, kimlikler=None):
    """Tabloyu doldurur; her satırın kayıt kimliği ilk hücrede saklanır."""
    from PyQt5.QtGui import QColor
    t.blockSignals(True)
    t.clearContents()
    t.setRowCount(len(satirlar))
    for i, satir in enumerate(satirlar):
        for j, v in enumerate(satir):
            h = QTableWidgetItem(str(v))
            h.setToolTip(str(v))
            if str(v) in DURUM_RENKLERI:
                h.setForeground(QColor(DURUM_RENKLERI[str(v)]))
            if j == 0 and kimlikler:
                h.setData(Qt.UserRole, kimlikler[i])
            t.setItem(i, j, h)
    t.clearSelection()
    t.setCurrentCell(-1, -1)
    t.blockSignals(False)


def secili(t):
    satirlar = t.selectionModel().selectedRows()
    return t.item(satirlar[0].row(), 0).data(Qt.UserRole) if satirlar else None


class Grafik(FigureCanvasQTAgg):
    """Matplotlib tuvali. Designer'da QWidget'tan 'yükseltilmiş' (promoted) bileşendir."""

    def __init__(self, parent=None):
        super().__init__(Figure(figsize=(4, 2.8), tight_layout=True))
        self.setParent(parent)

    def ciz(self, etiketler, degerler, pasta=False):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        if not sum(degerler):
            ax.text(0.5, 0.5, "Gösterilecek onaylı izin yok", ha="center", va="center")
            ax.axis("off")
        elif pasta:
            ax.pie(degerler, labels=etiketler, autopct="%1.0f%%", textprops={"fontsize": 8})
        else:
            cubuklar = ax.bar(range(len(degerler)), degerler, color="#2563eb")
            ax.bar_label(cubuklar, labels=[str(d) if d else "" for d in degerler], fontsize=8)
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))
            ax.set_xticks(range(len(etiketler)))
            ax.set_xticklabels(etiketler, fontsize=8)
            ax.set_ylim(0, max(degerler) * 1.2)
            ax.set_ylabel("İş günü", fontsize=8)
            ax.tick_params(axis="y", labelsize=8)
            ax.spines[["top", "right"]].set_visible(False)
        self.draw()
