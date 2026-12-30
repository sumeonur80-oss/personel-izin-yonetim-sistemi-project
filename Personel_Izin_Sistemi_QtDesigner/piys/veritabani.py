"""SQLite veritabanı katmanı."""
import sqlite3
from datetime import date

SEMA = """
CREATE TABLE IF NOT EXISTS departman(id INTEGER PRIMARY KEY, ad TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS personel(
  id INTEGER PRIMARY KEY, sicil_no TEXT UNIQUE NOT NULL, ad TEXT NOT NULL, soyad TEXT NOT NULL,
  eposta TEXT NOT NULL, unvan TEXT NOT NULL DEFAULT '', tc_no TEXT NOT NULL DEFAULT '',
  telefon TEXT NOT NULL DEFAULT '', ise_giris TEXT NOT NULL,
  departman_id INTEGER NOT NULL REFERENCES departman(id),
  rol TEXT NOT NULL CHECK(rol IN ('Personel','Yönetici','İK')),
  parola_ozeti TEXT, tuz TEXT, hatali_giris INTEGER NOT NULL DEFAULT 0,
  kilit_bitis REAL NOT NULL DEFAULT 0, aktif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS izin_turu(id INTEGER PRIMARY KEY, ad TEXT UNIQUE NOT NULL,
  bakiyeden_duser INTEGER NOT NULL, azami_gun INTEGER);
CREATE TABLE IF NOT EXISTS izin_hakki(personel_id INTEGER REFERENCES personel(id), yil INTEGER,
  devreden INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(personel_id, yil));
CREATE TABLE IF NOT EXISTS izin_talebi(
  id INTEGER PRIMARY KEY, personel_id INTEGER NOT NULL REFERENCES personel(id),
  tur_id INTEGER NOT NULL REFERENCES izin_turu(id), baslangic TEXT NOT NULL, bitis TEXT NOT NULL,
  is_gunu INTEGER NOT NULL, aciklama TEXT NOT NULL DEFAULT '', talep_tarihi TEXT NOT NULL,
  durum TEXT NOT NULL DEFAULT 'Beklemede'
    CHECK(durum IN ('Beklemede','Onaylandı','Reddedildi','İptal')),
  karar_veren INTEGER REFERENCES personel(id), karar_tarihi TEXT, red_gerekcesi TEXT);
CREATE TABLE IF NOT EXISTS resmi_tatil(tarih TEXT PRIMARY KEY, ad TEXT NOT NULL);
"""

SABIT_TATILLER = [("01-01", "Yılbaşı"), ("04-23", "Ulusal Egemenlik ve Çocuk Bayramı"),
                  ("05-01", "Emek ve Dayanışma Günü"), ("05-19", "Atatürk'ü Anma, Gençlik ve Spor Bayramı"),
                  ("07-15", "Demokrasi ve Millî Birlik Günü"), ("08-30", "Zafer Bayramı"),
                  ("10-29", "Cumhuriyet Bayramı")]
DINI_TATILLER = {
    "Ramazan Bayramı": ["2026-03-20", "2026-03-21", "2026-03-22", "2027-03-09", "2027-03-10", "2027-03-11"],
    "Kurban Bayramı": ["2026-05-27", "2026-05-28", "2026-05-29", "2026-05-30",
                       "2027-05-16", "2027-05-17", "2027-05-18", "2027-05-19"]}


class VeritabaniYoneticisi:
    def __init__(self, yol):
        self.baglanti = sqlite3.connect(yol)
        self.baglanti.row_factory = sqlite3.Row
        self.baglanti.execute("PRAGMA foreign_keys = ON")
        with self.baglanti:
            self.baglanti.executescript(SEMA)
        if not self.tek("SELECT 1 FROM izin_turu"):
            self._temel_veriler()

    def _temel_veriler(self):
        with self.baglanti as b:
            b.executemany("INSERT INTO izin_turu(ad,bakiyeden_duser,azami_gun) VALUES(?,?,?)",
                          [("Yıllık İzin", 1, None), ("Mazeret İzni", 0, 5),
                           ("Raporlu İzin", 0, None), ("Ücretsiz İzin", 0, None)])
            for yil in range(date.today().year - 1, date.today().year + 6):
                for gun, ad in SABIT_TATILLER:
                    b.execute("INSERT OR IGNORE INTO resmi_tatil VALUES(?,?)", (f"{yil}-{gun}", ad))
            for ad, gunler in DINI_TATILLER.items():
                for g in gunler:
                    b.execute("INSERT OR IGNORE INTO resmi_tatil VALUES(?,?)", (g, ad))

    def sorgu(self, sql, p=()):
        return self.baglanti.execute(sql, p).fetchall()

    def tek(self, sql, p=()):
        return self.baglanti.execute(sql, p).fetchone()

    def calistir(self, sql, p=()):
        with self.baglanti:
            return self.baglanti.execute(sql, p).lastrowid

    def kapat(self):
        self.baglanti.close()
