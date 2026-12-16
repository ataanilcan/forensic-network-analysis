from collections import Counter
import networkx as nx
import pandas as pd


ILISKI_TURLERI = ["Arama", "Para_Transferi", "Ortak_Baz_Istasyonu"]


def _iliski_agirligi_hesapla(tur: str, deger: float) -> float:
    deger_sayi = float(deger)
    if tur == "Para_Transferi":
        return deger_sayi / 10000.0
    if tur == "Arama":
        return deger_sayi / 1200.0
    if tur == "Ortak_Baz_Istasyonu":
        return deger_sayi * 0.4
    raise ValueError(f"Desteklenmeyen ilişki türü: {tur}")


def _normalize_seri(seri: pd.Series) -> pd.Series:
    if seri.empty:
        return seri.astype(float)
    min_val = float(seri.min())
    max_val = float(seri.max())
    if max_val == min_val:
        return pd.Series(0.0, index=seri.index, dtype=float)
    return ((seri.astype(float) - min_val) / (max_val - min_val)) * 100.0


def agi_olustur(kisiler_df: pd.DataFrame, iliskiler_df: pd.DataFrame) -> nx.Graph:
    G = nx.Graph()

    for _, satir in kisiler_df.iterrows():
        kisi_id = str(satir["id"])
        G.add_node(
            kisi_id,
            isim=str(satir["isim"]),
            sehir=str(satir["sehir"]),
            onceki_sabika=int(satir["onceki_sabika"]),
        )

    for _, satir in iliskiler_df.iterrows():
        u = str(satir["kaynak_id"])
        v = str(satir["hedef_id"])
        if u == v or u not in G or v not in G:
            continue

        tur = str(satir["tur"])
        deger = float(satir["deger"])
        ek_agirlik = _iliski_agirligi_hesapla(tur, deger)
        para_ek = deger if tur == "Para_Transferi" else 0.0

        if G.has_edge(u, v):
            kenar = G[u][v]
            kenar["weight"] = float(kenar.get("weight", 0.0)) + ek_agirlik
            kenar["islem_sayisi"] = int(kenar.get("islem_sayisi", 0)) + 1
            kenar["toplam_para"] = float(kenar.get("toplam_para", 0.0)) + para_ek
            turler = list(kenar.get("turler", []))
            if tur not in turler:
                turler.append(tur)
            kenar["turler"] = turler
        else:
            G.add_edge(
                u,
                v,
                weight=ek_agirlik,
                islem_sayisi=1,
                toplam_para=para_ek,
                turler=[tur],
            )

    return G


def merkezilik_ve_rolleri_hesapla(G: nx.Graph, iliskiler_df: pd.DataFrame) -> pd.DataFrame:
    if G.number_of_nodes() == 0:
        return pd.DataFrame(
            columns=[
                "id",
                "isim",
                "sehir",
                "onceki_sabika",
                "derece",
                "betweenness",
                "pagerank",
                "para_hacmi",
                "islem_sayisi",
                "risk_skoru",
                "tahmini_rol",
            ]
        )

    derece_sozluk = dict(G.degree())
    betweenness_sozluk = nx.betweenness_centrality(G)

    try:
        pagerank_sozluk = nx.pagerank(G, weight="weight")
    except Exception:
        pagerank_sozluk = {n: 1.0 / G.number_of_nodes() for n in G.nodes()}

    para_hacmi_sozluk = {str(n): 0.0 for n in G.nodes()}
    if not iliskiler_df.empty:
        para_df = iliskiler_df[iliskiler_df["tur"] == "Para_Transferi"]
        for _, satir in para_df.iterrows():
            tutar = float(satir["deger"])
            kaynak = str(satir["kaynak_id"])
            hedef = str(satir["hedef_id"])
            if kaynak in para_hacmi_sozluk:
                para_hacmi_sozluk[kaynak] += tutar
            if hedef in para_hacmi_sozluk:
                para_hacmi_sozluk[hedef] += tutar

    islem_sayisi_sozluk = {str(n): 0 for n in G.nodes()}
    for u, v, veri in G.edges(data=True):
        adet = int(veri.get("islem_sayisi", 1))
        if u in islem_sayisi_sozluk:
            islem_sayisi_sozluk[u] += adet
        if v in islem_sayisi_sozluk:
            islem_sayisi_sozluk[v] += adet

    satirlar = []
    for node_id, attr in G.nodes(data=True):
        nid = str(node_id)
        satirlar.append({
            "id": nid,
            "isim": str(attr.get("isim", nid)),
            "sehir": str(attr.get("sehir", "")),
            "onceki_sabika": int(attr.get("onceki_sabika", 0)),
            "derece": int(derece_sozluk.get(nid, 0)),
            "betweenness": float(betweenness_sozluk.get(nid, 0.0)),
            "pagerank": float(pagerank_sozluk.get(nid, 0.0)),
            "para_hacmi": float(para_hacmi_sozluk.get(nid, 0.0)),
            "islem_sayisi": int(islem_sayisi_sozluk.get(nid, 0)),
        })

    df = pd.DataFrame(satirlar)

    n_pr = _normalize_seri(df["pagerank"])
    n_bw = _normalize_seri(df["betweenness"])
    n_para = _normalize_seri(df["para_hacmi"])
    n_sabika = _normalize_seri(df["onceki_sabika"])

    ham_risk = (0.30 * n_pr) + (0.25 * n_bw) + (0.30 * n_para) + (0.15 * n_sabika)
    df["risk_skoru"] = _normalize_seri(ham_risk).round(2)

    roller: dict[str, str] = {}

    # 1. Gölge Lider: Yüksek para_hacmi ve yüksek pagerank, düşük/orta temas (derece <= 5)
    aday_lider = df[df["derece"] <= 5].copy()
    if aday_lider.empty:
        aday_lider = df.copy()
    aday_lider["_lider_puan"] = (0.55 * _normalize_seri(aday_lider["para_hacmi"])) + (
        0.45 * _normalize_seri(aday_lider["pagerank"])
    )
    golge_lider_id = str(aday_lider.sort_values(by=["_lider_puan", "para_hacmi"], ascending=False).iloc[0]["id"])
    roller[golge_lider_id] = "Gölge Lider"

    # 2. Köprü / Kurye: betweenness değeri en yüksek ilk 2 kişi
    kopru_adaylari = df[~df["id"].isin(roller.keys())].sort_values(
        by=["betweenness", "derece"], ascending=False
    )
    for _, satir in kopru_adaylari.head(2).iterrows():
        roller[str(satir["id"])] = "Köprü / Kurye"

    # 3. Aktif Saha / İletişimci: derece veya işlem sayısı en yüksek ama para hacmi görece düşük
    medyan_para = float(df["para_hacmi"].median())
    saha_adaylari = df[~df["id"].isin(roller.keys())].copy()
    dusuk_para_adaylari = saha_adaylari[saha_adaylari["para_hacmi"] <= medyan_para]
    if dusuk_para_adaylari.empty:
        dusuk_para_adaylari = saha_adaylari

    if not dusuk_para_adaylari.empty:
        dusuk_para_adaylari = dusuk_para_adaylari.copy()
        dusuk_para_adaylari["_iletisim_puan"] = (
            0.5 * _normalize_seri(dusuk_para_adaylari["islem_sayisi"])
            + 0.5 * _normalize_seri(dusuk_para_adaylari["derece"])
        )
        aktif_saha_id = str(
            dusuk_para_adaylari.sort_values(
                by=["_iletisim_puan", "islem_sayisi", "derece"], ascending=False
            ).iloc[0]["id"]
        )
        roller[aktif_saha_id] = "Aktif Saha / İletişimci"

    # 4. Kalanları risk skoruna göre "Kilit Üye" veya "Örgüt Üyesi" yap
    esik_risk = float(df["risk_skoru"].quantile(0.65))
    for _, satir in df.iterrows():
        kid = str(satir["id"])
        if kid not in roller:
            if float(satir["risk_skoru"]) >= esik_risk:
                roller[kid] = "Kilit Üye"
            else:
                roller[kid] = "Örgüt Üyesi"

    df["tahmini_rol"] = df["id"].map(roller)
    df = df.sort_values(by=["risk_skoru", "para_hacmi"], ascending=False).reset_index(drop=True)
    return df


def alt_hucreleri_bul(G: nx.Graph) -> dict[str, int]:
    if G.number_of_nodes() == 0:
        return {}

    topluluklar = list(nx.community.greedy_modularity_communities(G))
    hucre_haritasi: dict[str, int] = {}

    for hucre_no, topluluk in enumerate(topluluklar, start=1):
        for dugum in topluluk:
            hucre_haritasi[str(dugum)] = hucre_no

    # İzole veya topluluğa düşmemiş düğüm kalırsa en son hücre numarasına ata
    son_hucre = len(topluluklar) if topluluklar else 1
    for dugum in G.nodes():
        kisi_id = str(dugum)
        if kisi_id not in hucre_haritasi:
            hucre_haritasi[kisi_id] = son_hucre

    return hucre_haritasi


def gizli_baglantilari_tahmin_et(G: nx.Graph, top_n: int = 5) -> pd.DataFrame:
    sutunlar = [
        "kisi1_id",
        "kisi1_isim",
        "kisi2_id",
        "kisi2_isim",
        "skor",
        "ortak_komsu_sayisi",
    ]
    if G.number_of_nodes() < 2:
        return pd.DataFrame(columns=sutunlar)

    aday_ciftler = []
    for u, v, skor in nx.adamic_adar_index(G):
        u_str = str(u)
        v_str = str(v)
        ortak_komsular = set(G.neighbors(u_str)).intersection(set(G.neighbors(v_str)))
        aday_ciftler.append({
            "kisi1_id": u_str,
            "kisi1_isim": str(G.nodes[u_str].get("isim", u_str)),
            "kisi2_id": v_str,
            "kisi2_isim": str(G.nodes[v_str].get("isim", v_str)),
            "skor": round(float(skor), 4),
            "ortak_komsu_sayisi": int(len(ortak_komsular)),
        })

    if not aday_ciftler:
        return pd.DataFrame(columns=sutunlar)

    aday_df = pd.DataFrame(aday_ciftler).sort_values(
        by=["skor", "ortak_komsu_sayisi"], ascending=False
    )
    return aday_df.head(top_n).reset_index(drop=True)


def _en_buyuk_bilesen_boyutu(G: nx.Graph) -> int:
    if G.number_of_nodes() == 0:
        return 0
    bilesenler = list(nx.connected_components(G))
    if not bilesenler:
        return 0
    return max(len(b) for b in bilesenler)


def tutuklama_simulasyonu(G: nx.Graph, cikarilacak_idler: list[str]) -> dict:
    onceki_verimlilik = float(nx.global_efficiency(G)) if G.number_of_nodes() > 1 else 0.0
    onceki_parca_sayisi = int(nx.number_connected_components(G)) if G.number_of_nodes() > 0 else 0
    onceki_en_buyuk_bilesen = _en_buyuk_bilesen_boyutu(G)

    G_sonrasi = G.copy()
    temiz_idler = [str(k) for k in cikarilacak_idler if str(k) in G_sonrasi]
    G_sonrasi.remove_nodes_from(temiz_idler)

    sonraki_verimlilik = (
        float(nx.global_efficiency(G_sonrasi)) if G_sonrasi.number_of_nodes() > 1 else 0.0
    )
    sonraki_parca_sayisi = (
        int(nx.number_connected_components(G_sonrasi)) if G_sonrasi.number_of_nodes() > 0 else 0
    )
    sonraki_en_buyuk_bilesen = _en_buyuk_bilesen_boyutu(G_sonrasi)

    if onceki_verimlilik > 0:
        verimlilik_dususu_yuzde = round(
            ((onceki_verimlilik - sonraki_verimlilik) / onceki_verimlilik) * 100.0, 2
        )
    else:
        verimlilik_dususu_yuzde = 0.0

    return {
        "cikarilan_idler": temiz_idler,
        "onceki_verimlilik": round(onceki_verimlilik, 4),
        "sonraki_verimlilik": round(sonraki_verimlilik, 4),
        "verimlilik_dususu_yuzde": verimlilik_dususu_yuzde,
        "onceki_parca_sayisi": onceki_parca_sayisi,
        "sonraki_parca_sayisi": sonraki_parca_sayisi,
        "onceki_en_buyuk_bilesen": onceki_en_buyuk_bilesen,
        "sonraki_en_buyuk_bilesen": sonraki_en_buyuk_bilesen,
    }


if __name__ == "__main__":
    kisiler_df = pd.read_csv("kisiler.csv", encoding="utf-8")
    iliskiler_df = pd.read_csv("iliskiler.csv", encoding="utf-8")

    graf = agi_olustur(kisiler_df, iliskiler_df)
    analiz_df = merkezilik_ve_rolleri_hesapla(graf, iliskiler_df)
    hucreler = alt_hucreleri_bul(graf)
    gizli_df = gizli_baglantilari_tahmin_et(graf, top_n=5)

    en_yuksek_betweenness_idler = (
        analiz_df.sort_values(by="betweenness", ascending=False)["id"].head(2).tolist()
    )
    simulasyon = tutuklama_simulasyonu(graf, en_yuksek_betweenness_idler)

    print("=== 1. EN RİSKLİ İLK 5 KİŞİ ===")
    for _, satir in analiz_df.head(5).iterrows():
        print(
            f"- {satir['id']} | {satir['isim']} | Risk: {satir['risk_skoru']} | Rol: {satir['tahmini_rol']}"
        )

    hucre_sayilari = Counter(hucreler.values())
    print("\n=== 2. ALT HÜCRE ANALİZİ ===")
    print(f"Toplam Alt Hücre Sayısı: {len(hucre_sayilari)}")
    for hucre_no in sorted(hucre_sayilari.keys()):
        print(f"- Hücre {hucre_no}: {hucre_sayilari[hucre_no]} kişi")

    print("\n=== 3. TAHMİN EDİLEN İLK 3 GİZLİ BAĞLANTI ===")
    for _, satir in gizli_df.head(3).iterrows():
        print(
            f"- {satir['kisi1_id']} ({satir['kisi1_isim']}) <-> {satir['kisi2_id']} ({satir['kisi2_isim']}) "
            f"| Skor: {satir['skor']} | Ortak Komşu: {satir['ortak_komsu_sayisi']}"
        )

    print("\n=== 4. TUTUKLAMA SİMÜLASYONU (EN YÜKSEK BETWEENNESS İLK 2) ===")
    print(f"Hedeflenen ID'ler: {', '.join(en_yuksek_betweenness_idler)}")
    print(f"Verimlilik Düşüşü: %{simulasyon['verimlilik_dususu_yuzde']}")
    print(f"Parça Sayısı: {simulasyon['onceki_parca_sayisi']} -> {simulasyon['sonraki_parca_sayisi']}")
    print(
        f"En Büyük Bağlı Bileşen: {simulasyon['onceki_en_buyuk_bilesen']} -> "
        f"{simulasyon['sonraki_en_buyuk_bilesen']}"
    )
