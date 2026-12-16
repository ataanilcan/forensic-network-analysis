import csv
import datetime
import random


def rastgele_2026_tarih(rng: random.Random) -> str:
    baslangic = datetime.date(2026, 1, 1)
    bitis = datetime.date(2026, 12, 31)
    gun_farki = (bitis - baslangic).days
    secilen_gun = baslangic + datetime.timedelta(days=rng.randint(0, gun_farki))
    return secilen_gun.strftime("%Y-%m-%d")


def deger_uret(
    rng: random.Random,
    tur: str,
    lider_transferi: bool = False,
    hucre_ici_para: bool = False,
    kisa_arama: bool = False,
) -> int:
    if tur == "Arama":
        if kisa_arama:
            return rng.randint(30, 120)
        return rng.randint(30, 1800)
    if tur == "Para_Transferi":
        if lider_transferi:
            return rng.randint(300000, 600000)
        if hucre_ici_para:
            return rng.randint(5000, 35000)
        return rng.randint(5000, 35000)
    if tur == "Ortak_Baz_Istasyonu":
        return rng.randint(1, 15)
    raise ValueError(f"Bilinmeyen ilişki türü: {tur}")


def kisileri_olustur(rng: random.Random) -> list[dict]:
    isimler = [
        "Ahmet Yılmaz", "Mehmet Kaya", "Ayşe Demir", "Fatma Çelik", "Mustafa Şahin",
        "Zeynep Yıldız", "Emre Yıldırım", "Elif Öztürk", "Burak Aydın", "Selin Özdemir",
        "Kaan Arslan", "Merve Doğan", "Hakan Kılıç", "Esra Aslan", "Deniz Çetin",
        "Cem Kara", "Buse Koç", "Onur Kurt", "İrem Özkan", "Tarık Şimşek",
        "Gizem Polat", "Yusuf Korkmaz", "Ece Erdoğan", "Oğuzhan Yavuz", "Cansu Aksoy",
        "Serkan Tekin", "Pınar Güneş", "Kadir Taş", "Melisa Bulut", "Tolga Kaplan",
        "Derya Bozkurt", "Umut Yalçın", "Seda Karahan", "Barış Sarı", "Aslıhan Tunç"
    ]
    sehirler = [
        "İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Adana", "Mersin",
        "Gaziantep", "Konya", "Kayseri", "Samsun", "Trabzon", "Eskişehir",
        "Diyarbakır", "Elazığ", "Malatya", "Erzurum", "Sivas", "Tekirdağ", "Muğla"
    ]

    kisiler = []
    for i in range(1, 36):
        kid = f"K{i:02d}"
        kisiler.append({
            "id": kid,
            "isim": isimler[i - 1],
            "sehir": rng.choice(sehirler),
            "onceki_sabika": rng.randint(0, 6),
        })
    return kisiler


def iliskileri_olustur(rng: random.Random, kisiler: list[dict]) -> list[dict]:
    yonetim = [f"K{i:02d}" for i in range(1, 9)]      # K01 - K08
    saha_a = [f"K{i:02d}" for i in range(9, 22)]      # K09 - K21
    lojistik_b = [f"K{i:02d}" for i in range(22, 36)]  # K22 - K35

    yonetim_ic = [f"K{i:02d}" for i in range(2, 8)]    # K02 - K07 (K01 hariç iç üyeler)
    saha_a_ic = [f"K{i:02d}" for i in range(9, 21)]    # K09 - K20 (K21 hariç iç üyeler)

    hucre_haritasi: dict[str, str] = {}
    for k in yonetim:
        hucre_haritasi[k] = "yonetim"
    for k in saha_a:
        hucre_haritasi[k] = "saha_a"
    for k in lojistik_b:
        hucre_haritasi[k] = "lojistik_b"

    iliskiler: list[dict] = []
    eklenen_cift_sayaci: dict[tuple[str, str], int] = {}

    def baglanti_ekle(
        u: str,
        v: str,
        tur: str | None = None,
        lider_transferi: bool = False,
        hucre_ici_para: bool = False,
        kisa_arama: bool = False,
    ) -> bool:
        if u == v:
            return False

        # Gizli bağlantı testi: K10 ve K15 arasında hiçbir satırda doğrudan kayıt olmasın
        if {u, v} == {"K10", "K15"}:
            return False

        # Gölge lider K01 sadece K02, K03, K04 ile doğrudan temas kursun
        if "K01" in (u, v):
            diger = v if u == "K01" else u
            if diger not in {"K02", "K03", "K04"}:
                return False

        # Kesin hücre izolasyonu: hücreler arası geçiş sadece K08 (Yönetim<->Saha A)
        # ve K21 (Saha A<->Lojistik B) üzerinden yapılsın
        hucre_u = hucre_haritasi[u]
        hucre_v = hucre_haritasi[v]
        if hucre_u != hucre_v:
            if {hucre_u, hucre_v} == {"yonetim", "saha_a"} and "K08" not in (u, v):
                return False
            if {hucre_u, hucre_v} == {"saha_a", "lojistik_b"} and "K21" not in (u, v):
                return False
            if {hucre_u, hucre_v} == {"yonetim", "lojistik_b"}:
                return False

        if tur is not None:
            secilen_tur = tur
        else:
            secilen_tur = rng.choices(
                ["Arama", "Para_Transferi", "Ortak_Baz_Istasyonu"],
                weights=[0.50, 0.15, 0.35],
                k=1,
            )[0]

        para_modu = hucre_ici_para or (secilen_tur == "Para_Transferi" and not lider_transferi)
        deger = deger_uret(
            rng,
            secilen_tur,
            lider_transferi=lider_transferi,
            hucre_ici_para=para_modu,
            kisa_arama=kisa_arama,
        )
        tarih = rastgele_2026_tarih(rng)

        iliskiler.append({
            "kaynak_id": u,
            "hedef_id": v,
            "tur": secilen_tur,
            "deger": deger,
            "tarih": tarih,
        })
        cift = tuple(sorted((u, v)))
        eklenen_cift_sayaci[cift] = eklenen_cift_sayaci.get(cift, 0) + 1
        return True

    # 1. Gölge Lider (K01): Sadece K02, K03, K04 ile yüksek tutarlı (300k-600k TL) transferler
    for hedef in ["K02", "K03", "K04"]:
        for _ in range(rng.randint(3, 4)):
            if rng.random() < 0.5:
                baglanti_ekle("K01", hedef, tur="Para_Transferi", lider_transferi=True)
            else:
                baglanti_ekle(hedef, "K01", tur="Para_Transferi", lider_transferi=True)

    # 2. Gizli Bağlantı Testi (K10 ve K15): Saha A içinde en az 7 ortak kişiyle bağlantı
    ortak_adaylar = [k for k in saha_a_ic if k not in {"K10", "K15"}]
    ortak_kisiler = rng.sample(ortak_adaylar, k=8)
    for ortak in ortak_kisiler:
        baglanti_ekle("K10", ortak, tur="Arama")
        baglanti_ekle("K15", ortak, tur="Ortak_Baz_Istasyonu")
        if rng.random() < 0.5:
            baglanti_ekle(ortak, "K10", tur="Ortak_Baz_Istasyonu")
        if rng.random() < 0.5:
            baglanti_ekle(ortak, "K15", tur="Arama")

    # 3. Gürültü: K12 saha elemanının çok sayıda düşük süreli arama kaydı
    saha_a_diger = [k for k in saha_a_ic if k not in {"K12", "K15"}]
    for _ in range(28):
        hedef_k12 = rng.choice(saha_a_diger)
        if rng.random() < 0.5:
            baglanti_ekle("K12", hedef_k12, tur="Arama", kisa_arama=True)
        else:
            baglanti_ekle(hedef_k12, "K12", tur="Arama", kisa_arama=True)

    # 4. Köprü / Kuryeler:
    # K08 -> Yönetim içinden (K01-K07) en az 3 kişi ve Saha A içinden (K09-K20) en az 3 kişiyle bağlı
    k08_yonetim_baglari = rng.sample(yonetim_ic, k=3)
    k08_saha_baglari = rng.sample(saha_a_ic, k=3)
    for u in k08_yonetim_baglari:
        baglanti_ekle("K08", u) if rng.random() < 0.5 else baglanti_ekle(u, "K08")
    for v in k08_saha_baglari:
        baglanti_ekle("K08", v) if rng.random() < 0.5 else baglanti_ekle(v, "K08")

    # K21 -> Saha A içinden (K09-K20) en az 3 kişi ve Lojistik B içinden (K22-K35) en az 3 kişiyle bağlı
    k21_saha_baglari = rng.sample(saha_a_ic, k=3)
    k21_lojistik_baglari = rng.sample(lojistik_b, k=3)
    for u in k21_saha_baglari:
        baglanti_ekle("K21", u) if rng.random() < 0.5 else baglanti_ekle(u, "K21")
    for v in k21_lojistik_baglari:
        baglanti_ekle("K21", v) if rng.random() < 0.5 else baglanti_ekle(v, "K21")

    # Ek köprü temasları (sadece tanımlı hücreler arası)
    for _ in range(4):
        v = rng.choice(saha_a_ic)
        baglanti_ekle("K08", v) if rng.random() < 0.5 else baglanti_ekle(v, "K08")
    for _ in range(4):
        v = rng.choice(lojistik_b)
        baglanti_ekle("K21", v) if rng.random() < 0.5 else baglanti_ekle(v, "K21")

    # 5. Hücre içi yoğun ilişkiler (220 - 280 aralığında)
    hedef_toplam = rng.randint(235, 265)
    hucre_listeleri = [yonetim, saha_a, lojistik_b]

    while len(iliskiler) < hedef_toplam:
        hucre = rng.choices(hucre_listeleri, weights=[0.22, 0.42, 0.36], k=1)[0]
        u, v = rng.sample(hucre, k=2)
        cift = tuple(sorted((u, v)))
        if "K12" not in (u, v) and eklenen_cift_sayaci.get(cift, 0) >= 3:
            continue
        baglanti_ekle(u, v, hucre_ici_para=True)

    rng.shuffle(iliskiler)
    return iliskiler[:280]


def csv_yaz(dosya_adi: str, satirlar: list[dict], alanlar: list[str]) -> None:
    with open(dosya_adi, mode="w", newline="", encoding="utf-8") as f:
        yazici = csv.DictWriter(f, fieldnames=alanlar)
        yazici.writeheader()
        yazici.writerows(satirlar)


def main() -> None:
    rng = random.Random(42)

    kisiler = kisileri_olustur(rng)
    iliskiler = iliskileri_olustur(rng, kisiler)

    csv_yaz("kisiler.csv", kisiler, ["id", "isim", "sehir", "onceki_sabika"])
    csv_yaz("iliskiler.csv", iliskiler, ["kaynak_id", "hedef_id", "tur", "deger", "tarih"])

    kisi_sozlugu = {k["id"]: k["isim"] for k in kisiler}

    print(f"Üretilen kişi sayısı: {len(kisiler)}")
    print(f"Üretilen ilişki sayısı: {len(iliskiler)}")
    print("Cevap Anahtarı:")
    print(f"- Gölge Lider: K01 - {kisi_sozlugu['K01']}")
    print(f"- Köprü / Kuryeler: K08 - {kisi_sozlugu['K08']}, K21 - {kisi_sozlugu['K21']}")
    print(f"- Gizli Bağlantı Çifti: K10 - {kisi_sozlugu['K10']} ve K15 - {kisi_sozlugu['K15']}")


if __name__ == "__main__":
    main()
