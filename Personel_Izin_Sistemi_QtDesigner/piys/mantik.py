"""İş kuralları. Arayüz hiçbir hesap veya yetki kararı vermez, buraya sorar."""
import hashlib
import hmac
import os
import re
import time
from datetime import date, timedelta

from modeller import Departman, IzinTalebi, IzinTuru, Personel

AKTIF_DURUMLAR = ("Beklemede", "Onaylandı")
ROLLER = ("Personel", "Yönetici", "İK")
AZAMI_DENEME, KILIT_SANIYE = 3, 30


class IsKuraliHatasi(Exception):
    pass


def gunler(bas, bit):
    for i in range((bit - bas).days + 1):
        yield bas + timedelta(days=i)


class IzinHesaplayici:
    def __init__(self, tatiller):
        self.tatiller = tatiller          # {date: ad}

    def is_gunu_mu(self, g):
        return g.weekday() < 5 and g not in self.tatiller

    def is_gunleri(self, bas, bit):
        return [g for g in gunler(bas, bit) if self.is_gunu_mu(g)]

    def ise_donus(self, bitis):
        g = bitis + timedelta(days=1)
        while not self.is_gunu_mu(g):
            g += timedelta(days=1)
        return g


class IzinServisi:
    def __init__(self, vt, bugun=None):
        self.vt = vt
        self._bugun = bugun

    @property
    def bugun(self):
        return self._bugun or date.today()

    @property
    def hesap(self):
        return IzinHesaplayici(self.tatiller())

    # ---------- okuma ----------
    def tatiller(self):
        return {date.fromisoformat(r["tarih"]): r["ad"] for r in self.vt.sorgu("SELECT * FROM resmi_tatil")}

    def departmanlar(self):
        return [Departman(r["id"], r["ad"]) for r in self.vt.sorgu("SELECT * FROM departman ORDER BY ad")]

    def turler(self):
        return [IzinTuru(r["id"], r["ad"], bool(r["bakiyeden_duser"]), r["azami_gun"])
                for r in self.vt.sorgu("SELECT * FROM izin_turu ORDER BY id")]

    def personeller(self, ara="", departman_id=None):
        satirlar = self.vt.sorgu(
            "SELECT p.*, d.ad AS dep FROM personel p JOIN departman d ON d.id=p.departman_id "
            "WHERE p.aktif=1 ORDER BY p.sicil_no")
        liste = [self._personel(r) for r in satirlar]
        ara = self._kucult(ara.strip())
        return [p for p in liste
                if (not ara or ara in self._kucult(f"{p.ad_soyad} {p.sicil_no}"))
                and (departman_id is None or p.departman_id == departman_id)]

    def personel(self, pid):
        r = self.vt.tek("SELECT p.*, d.ad AS dep FROM personel p JOIN departman d ON d.id=p.departman_id "
                        "WHERE p.id=?", (pid,))
        return self._personel(r)

    @staticmethod
    def _kucult(s):
        return s.replace("I", "ı").replace("İ", "i").lower()

    @staticmethod
    def _personel(r):
        return Personel(r["id"], r["sicil_no"], r["ad"], r["soyad"], r["eposta"], r["unvan"],
                        date.fromisoformat(r["ise_giris"]), r["departman_id"], r["dep"], r["rol"],
                        r["parola_ozeti"] is not None, r["tc_no"], r["telefon"])

    def talepler(self, personel_id=None, departman_id=None, durum=None, tur_id=None, bas=None, bit=None):
        satirlar = self.vt.sorgu(
            "SELECT t.*, p.ad||' '||p.soyad AS isim, p.departman_id AS dep_id, d.ad AS dep, i.ad AS tur, "
            "k.ad||' '||k.soyad AS karar FROM izin_talebi t JOIN personel p ON p.id=t.personel_id "
            "JOIN departman d ON d.id=p.departman_id JOIN izin_turu i ON i.id=t.tur_id "
            "LEFT JOIN personel k ON k.id=t.karar_veren ORDER BY t.baslangic, t.id")
        liste = [IzinTalebi(r["id"], r["personel_id"], r["isim"], r["dep_id"], r["dep"], r["tur_id"], r["tur"],
                            date.fromisoformat(r["baslangic"]), date.fromisoformat(r["bitis"]), r["is_gunu"],
                            r["aciklama"], r["durum"], r["red_gerekcesi"] or "", r["karar"] or "")
                 for r in satirlar]
        return [t for t in liste
                if (personel_id is None or t.personel_id == personel_id)
                and (departman_id is None or t.departman_id == departman_id)
                and (durum is None or t.durum == durum)
                and (tur_id is None or t.tur_id == tur_id)
                and (bas is None or t.bitis >= bas)
                and (bit is None or t.baslangic <= bit)]

    def gorunur_talepler(self, kullanici, **filtre):
        """Rol yetkisi: Personel kendini, Yönetici birimini, İK herkesi görür."""
        if kullanici.rol == "Personel":
            filtre["personel_id"] = kullanici.id
        elif kullanici.rol == "Yönetici":
            filtre["departman_id"] = kullanici.departman_id
        return self.talepler(**filtre)

    def bakiye(self, pid, yil, bekleyen_dahil=False, haric=None):
        """Kalan yıllık izin = hak edilen + devreden - onaylı (istenirse bekleyen) yıllık izin."""
        p = self.personel(pid)
        r = self.vt.tek("SELECT devreden FROM izin_hakki WHERE personel_id=? AND yil=?", (pid, yil))
        toplam = p.yillik_hak(yil) + (r["devreden"] if r else 0)
        dusen = {t.id for t in self.turler() if t.bakiyeden_duser}
        durumlar = AKTIF_DURUMLAR if bekleyen_dahil else ("Onaylandı",)
        hesap = self.hesap
        for t in self.talepler(personel_id=pid):
            if t.id != haric and t.tur_id in dusen and t.durum in durumlar:
                toplam -= sum(1 for g in hesap.is_gunleri(t.baslangic, t.bitis) if g.year == yil)
        return toplam

    def cakisanlar(self, pid, bas, bit, haric=None):
        """Aynı birimde aynı tarihlerde izinli (veya izin bekleyen) diğer kişiler."""
        p = self.personel(pid)
        return [t for t in self.talepler(departman_id=p.departman_id)
                if t.personel_id != pid and t.id != haric and t.durum in AKTIF_DURUMLAR and t.cakisir(bas, bit)]

    # ---------- talep işlemleri ----------
    def kontrol_et(self, pid, tur_id, bas, bit, haric=None):
        """Kurallara uymayan talepte IsKuraliHatasi fırlatır, uyuyorsa iş günü sayısını döndürür."""
        if bit < bas:
            raise IsKuraliHatasi("Bitiş tarihi başlangıç tarihinden önce olamaz.")
        if (bit - bas).days > 365:
            raise IsKuraliHatasi("Tek talep bir yıldan uzun olamaz.")
        tur = next((t for t in self.turler() if t.id == tur_id), None)
        if tur is None:
            raise IsKuraliHatasi("İzin türü seçin.")
        hesap = self.hesap
        is_gunleri = hesap.is_gunleri(bas, bit)
        if not is_gunleri:
            raise IsKuraliHatasi("Seçilen aralıkta iş günü yok (hafta sonu / resmi tatil).")
        if tur.azami_gun and len(is_gunleri) > tur.azami_gun:
            raise IsKuraliHatasi(f"{tur.ad} en fazla {tur.azami_gun} iş günü olabilir.")
        for t in self.talepler(personel_id=pid):
            if t.id != haric and t.durum in AKTIF_DURUMLAR and t.cakisir(bas, bit):
                raise IsKuraliHatasi(f"Bu tarihler {t.baslangic:%d.%m.%Y} - {t.bitis:%d.%m.%Y} "
                                     f"tarihli izninizle çakışıyor ({t.durum}).")
        if tur.bakiyeden_duser:
            for yil in sorted({g.year for g in is_gunleri}):
                istenen = sum(1 for g in is_gunleri if g.year == yil)
                kalan = self.bakiye(pid, yil, bekleyen_dahil=True, haric=haric)
                if istenen > kalan:
                    raise IsKuraliHatasi(f"{yil} yılı bakiyesi yetersiz: {istenen} gün istendi, "
                                         f"kullanılabilir {kalan} gün (bekleyen talepler düşülmüş).")
        return len(is_gunleri)

    def talep_olustur(self, pid, tur_id, bas, bit, aciklama=""):
        n = self.kontrol_et(pid, tur_id, bas, bit)
        return self.vt.calistir(
            "INSERT INTO izin_talebi(personel_id,tur_id,baslangic,bitis,is_gunu,aciklama,talep_tarihi) "
            "VALUES(?,?,?,?,?,?,?)",
            (pid, tur_id, bas.isoformat(), bit.isoformat(), n, aciklama.strip(), self.bugun.isoformat()))

    def _talep(self, tid):
        t = next((t for t in self.talepler() if t.id == tid), None)
        if t is None:
            raise IsKuraliHatasi("Talep bulunamadı.")
        return t

    @staticmethod
    def _gecis(islem, *args):
        try:
            islem(*args)
        except ValueError as e:
            raise IsKuraliHatasi(str(e))

    def karar_verebilir(self, kullanici, talep):
        if kullanici.id == talep.personel_id:
            return False                                   # kimse kendi iznini onaylayamaz
        if kullanici.rol == "İK":
            return True
        if kullanici.rol != "Yönetici":
            return False
        return (talep.departman_id == kullanici.departman_id
                or self.personel(talep.personel_id).rol == "İK")   # İK'nın izni yöneticiye gider

    def onay_listesi(self, kullanici, **filtre):
        return [t for t in self.talepler(**filtre)
                if self.karar_verebilir(kullanici, t)]

    def onayla(self, kullanici, tid):
        t = self._talep(tid)
        if not self.karar_verebilir(kullanici, t):
            raise IsKuraliHatasi("Bu talebi onaylama yetkiniz yok.")
        self._gecis(t.onayla)
        self.kontrol_et(t.personel_id, t.tur_id, t.baslangic, t.bitis, haric=t.id)
        self._karar(kullanici.id, tid, t.durum, None)

    def reddet(self, kullanici, tid, gerekce):
        t = self._talep(tid)
        if not self.karar_verebilir(kullanici, t):
            raise IsKuraliHatasi("Bu talebi reddetme yetkiniz yok.")
        self._gecis(t.reddet, gerekce)
        self._karar(kullanici.id, tid, t.durum, t.red_gerekcesi)

    def _karar(self, kid, tid, durum, gerekce):
        self.vt.calistir("UPDATE izin_talebi SET durum=?, karar_veren=?, karar_tarihi=?, red_gerekcesi=? "
                         "WHERE id=?", (durum, kid, self.bugun.isoformat(), gerekce, tid))

    def iptal_et(self, kullanici, tid):
        t = self._talep(tid)
        if t.personel_id != kullanici.id:
            raise IsKuraliHatasi("Yalnızca kendi talebinizi iptal edebilirsiniz.")
        self._gecis(t.iptal_et)
        self.vt.calistir("UPDATE izin_talebi SET durum=? WHERE id=?", (t.durum, tid))

    # ---------- personel yönetimi (yalnız İK) ----------
    @staticmethod
    def _ik_mi(kullanici):
        if kullanici.rol != "İK":
            raise IsKuraliHatasi("Bu işlem için İK yetkisi gerekir.")

    def _departman_id(self, ad):
        for d in self.departmanlar():
            if self._kucult(d.ad) == self._kucult(ad):
                return d.id
        return self.vt.calistir("INSERT INTO departman(ad) VALUES(?)", (ad,))

    def personel_kaydet(self, kullanici, pid, sicil, ad, soyad, eposta, departman, ise_giris, rol,
                        tc_no="", telefon="", devreden=None):
        self._ik_mi(kullanici)
        sicil, ad, soyad, eposta, departman = (s.strip() for s in (sicil, ad, soyad, eposta, departman))
        if not all((sicil, ad, soyad, eposta, departman)):
            raise IsKuraliHatasi("Tüm alanları doldurun.")
        if not re.fullmatch(r"[0-9]{3,10}", sicil):
            raise IsKuraliHatasi("Sicil no 3-10 rakamdan oluşmalı.")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", eposta):
            raise IsKuraliHatasi("Geçerli bir e-posta girin.")
        if ise_giris > self.bugun:
            raise IsKuraliHatasi("İşe giriş tarihi ileri bir tarih olamaz.")
        if rol not in ROLLER:
            raise IsKuraliHatasi("Geçersiz rol.")
        if pid == kullanici.id and rol != "İK":
            raise IsKuraliHatasi("Kendi İK yetkinizi kaldıramazsınız.")
        if self.vt.tek("SELECT 1 FROM personel WHERE sicil_no=? AND id IS NOT ?", (sicil, pid)):
            raise IsKuraliHatasi("Bu sicil no kullanılıyor (silinmiş kayıtlar dahil).")
        tc_no, telefon = tc_no.strip(), telefon.strip()
        if tc_no and not re.fullmatch(r"[1-9][0-9]{10}", tc_no):
            raise IsKuraliHatasi("TC No boş bırakılmalı veya 11 rakam olmalı.")
        if telefon and not re.fullmatch(r"[0-9 +()-]{7,20}", telefon):
            raise IsKuraliHatasi("Geçerli bir telefon girin.")
        if devreden is not None and not 0 <= devreden <= 365:
            raise IsKuraliHatasi("Devreden gün 0-365 arasında olmalı.")
        veri = (sicil, ad, soyad, eposta, self._departman_id(departman), ise_giris.isoformat(), rol, tc_no, telefon)
        if pid is None:
            pid = self.vt.calistir("INSERT INTO personel(sicil_no,ad,soyad,eposta,departman_id,ise_giris,rol,"
                                   "tc_no,telefon) VALUES(?,?,?,?,?,?,?,?,?)", veri)
        else:
            self.vt.calistir("UPDATE personel SET sicil_no=?,ad=?,soyad=?,eposta=?,departman_id=?,ise_giris=?,"
                             "rol=?,tc_no=?,telefon=? WHERE id=?", veri + (pid,))
        if devreden is not None:
            self.vt.calistir("INSERT OR REPLACE INTO izin_hakki VALUES(?,?,?)", (pid, self.bugun.year, devreden))
        return pid

    def devreden(self, pid, yil):
        r = self.vt.tek("SELECT devreden FROM izin_hakki WHERE personel_id=? AND yil=?", (pid, yil))
        return r["devreden"] if r else 0

    def tur_kaydet(self, kullanici, tid, ad, bakiyeden_duser, azami_gun):
        """azami_gun 0 ise sınır yoktur."""
        self._ik_mi(kullanici)
        ad = ad.strip()
        if not ad:
            raise IsKuraliHatasi("İzin türü adı yazın.")
        if any(self._kucult(t.ad) == self._kucult(ad) and t.id != tid for t in self.turler()):
            raise IsKuraliHatasi("Bu adda bir izin türü zaten var.")
        veri = (ad, int(bakiyeden_duser), azami_gun or None)
        if tid is None:
            self.vt.calistir("INSERT INTO izin_turu(ad,bakiyeden_duser,azami_gun) VALUES(?,?,?)", veri)
        else:
            self.vt.calistir("UPDATE izin_turu SET ad=?,bakiyeden_duser=?,azami_gun=? WHERE id=?", veri + (tid,))

    def _gunleri_yenile(self):
        """Tatil listesi değişince kayıtlı iş günü sayıları güncellenir."""
        hesap = self.hesap
        for t in self.talepler():
            self.vt.calistir("UPDATE izin_talebi SET is_gunu=? WHERE id=?",
                             (len(hesap.is_gunleri(t.baslangic, t.bitis)), t.id))

    def personel_sil(self, kullanici, pid):
        """Kayıt silinmez, pasife alınır; izin geçmişi korunur."""
        self._ik_mi(kullanici)
        if pid == kullanici.id:
            raise IsKuraliHatasi("Kendi kaydınızı silemezsiniz.")
        self.vt.calistir("UPDATE personel SET aktif=0 WHERE id=?", (pid,))
        self.vt.calistir("UPDATE izin_talebi SET durum='İptal' WHERE personel_id=? AND durum='Beklemede'", (pid,))

    def sifre_sifirla(self, kullanici, pid):
        self._ik_mi(kullanici)
        self.vt.calistir("UPDATE personel SET parola_ozeti=NULL, tuz=NULL, hatali_giris=0, kilit_bitis=0 "
                         "WHERE id=?", (pid,))

    def tatil_ekle(self, kullanici, gun, ad):
        self._ik_mi(kullanici)
        if not ad.strip():
            raise IsKuraliHatasi("Tatil adı yazın.")
        self.vt.calistir("INSERT OR REPLACE INTO resmi_tatil VALUES(?,?)", (gun.isoformat(), ad.strip()))
        self._gunleri_yenile()

    def tatil_sil(self, kullanici, gun):
        self._ik_mi(kullanici)
        self.vt.calistir("DELETE FROM resmi_tatil WHERE tarih=?", (gun.isoformat(),))
        self._gunleri_yenile()


class KimlikServisi:
    """Mobil bankacılık tarzı kayıt ve 8 haneli şifre ile giriş."""

    def __init__(self, servis):
        self.servis, self.vt = servis, servis.vt

    @staticmethod
    def _ozet(sifre, tuz):
        return hashlib.pbkdf2_hmac("sha256", sifre.encode(), bytes.fromhex(tuz), 100_000).hex()

    @staticmethod
    def sifre_kontrol(sifre):
        if not re.fullmatch(r"[0-9]{8}", sifre):
            raise IsKuraliHatasi("Şifre tam 8 rakamdan oluşmalıdır.")
        adimlar = {int(b) - int(a) for a, b in zip(sifre, sifre[1:])}
        if len(set(sifre)) == 1 or adimlar in ({1}, {-1}):
            raise IsKuraliHatasi("Kolay tahmin edilen şifre (11111111, 12345678 gibi) kullanılamaz.")

    def _sifre_yaz(self, pid, sifre):
        tuz = os.urandom(16).hex()
        self.vt.calistir("UPDATE personel SET parola_ozeti=?, tuz=?, hatali_giris=0, kilit_bitis=0 WHERE id=?",
                         (self._ozet(sifre, tuz), tuz, pid))

    def kayit_ol(self, sicil, eposta, sifre, tekrar):
        r = self.vt.tek("SELECT * FROM personel WHERE sicil_no=? AND aktif=1", (sicil.strip(),))
        if not r or r["eposta"].lower() != eposta.strip().lower():
            raise IsKuraliHatasi("Sicil no ve e-posta eşleşmedi. İK ile görüşün.")
        if r["parola_ozeti"]:
            raise IsKuraliHatasi("Bu sicil no zaten kayıtlı. Giriş yapın.")
        self.sifre_kontrol(sifre)
        if sifre != tekrar:
            raise IsKuraliHatasi("Şifreler birbiriyle aynı değil.")
        self._sifre_yaz(r["id"], sifre)

    def giris_yap(self, sicil, sifre):
        r = self.vt.tek("SELECT * FROM personel WHERE sicil_no=? AND aktif=1", (sicil.strip(),))
        if not r:
            raise IsKuraliHatasi("Sicil no veya şifre hatalı.")
        if not r["parola_ozeti"]:
            raise IsKuraliHatasi("Henüz kayıt olmadınız. 'Kayıt Ol' bölümünü kullanın.")
        kalan = r["kilit_bitis"] - time.time()
        if kalan > 0:
            raise IsKuraliHatasi(f"Çok fazla hatalı deneme. {int(kalan) + 1} saniye bekleyin.")
        if not hmac.compare_digest(self._ozet(sifre, r["tuz"]), r["parola_ozeti"]):
            n = r["hatali_giris"] + 1
            if n >= AZAMI_DENEME:
                self.vt.calistir("UPDATE personel SET hatali_giris=0, kilit_bitis=? WHERE id=?",
                                 (time.time() + KILIT_SANIYE, r["id"]))
                raise IsKuraliHatasi(f"3 kez hatalı giriş. Hesap {KILIT_SANIYE} saniye kilitlendi.")
            self.vt.calistir("UPDATE personel SET hatali_giris=? WHERE id=?", (n, r["id"]))
            raise IsKuraliHatasi(f"Sicil no veya şifre hatalı. Kalan deneme: {AZAMI_DENEME - n}")
        self.vt.calistir("UPDATE personel SET hatali_giris=0, kilit_bitis=0 WHERE id=?", (r["id"],))
        return self.servis.personel(r["id"])

    def sifre_degistir(self, pid, eski, yeni, tekrar):
        r = self.vt.tek("SELECT * FROM personel WHERE id=?", (pid,))
        if not hmac.compare_digest(self._ozet(eski, r["tuz"]), r["parola_ozeti"]):
            raise IsKuraliHatasi("Mevcut şifre hatalı.")
        self.sifre_kontrol(yeni)
        if yeni != tekrar:
            raise IsKuraliHatasi("Yeni şifreler aynı değil.")
        self._sifre_yaz(pid, yeni)
