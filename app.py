import os
import networkx as nx
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

from analiz_motoru import (
    ILISKI_TURLERI,
    agi_olustur,
    alt_hucreleri_bul,
    gizli_baglantilari_tahmin_et,
    merkezilik_ve_rolleri_hesapla,
    tutuklama_simulasyonu,
)


st.set_page_config(
    page_title="Adli Ağ Analizi ve Suç Örgütü İstihbarat Sistemi",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .stApp {
            background-color: #0e1117;
            color: #f0f2f6;
        }
        div[data-testid="stMetric"] {
            background-color: #161b22;
            border: 1px solid #30363d;
            border-radius: 10px;
            padding: 14px 18px;
        }
        div[data-testid="stMetricLabel"] {
            color: #9ba3b4;
        }
        div[data-testid="stMetricValue"] {
            color: #f0f2f6;
        }
        .profil-karti {
            background-color: #161b22;
            border: 1px solid #30363d;
            border-radius: 10px;
            padding: 16px;
            margin-bottom: 12px;
        }
        .lejant-satiri {
            background-color: #161b22;
            border: 1px solid #2b2f3a;
            border-radius: 8px;
            padding: 10px 14px;
            margin-bottom: 10px;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 16px;
            font-size: 0.9rem;
        }
        .lejant-oge {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            color: #e6edf3;
        }
        .renk-nokta {
            width: 12px;
            height: 12px;
            border-radius: 50%;
            display: inline-block;
            border: 1px solid rgba(255, 255, 255, 0.25);
        }
    </style>
    """,
    unsafe_allow_html=True,
)


HUCRE_PALETI = [
    "#38bdf8",
    "#f97316",
    "#a855f7",
    "#22c55e",
    "#eab308",
    "#ec4899",
    "#14b8a6",
    "#f43f5e",
]

ROL_PALETI = {
    "Gölge Lider": "#ef4444",
    "Köprü / Kurye": "#f59e0b",
    "Aktif Saha / İletişimci": "#3b82f6",
    "Kilit Üye": "#a855f7",
    "Örgüt Üyesi": "#64748b",
}


def _varsayilan_veri_yukle() -> tuple[pd.DataFrame | None, pd.DataFrame | None, str | None]:
    kisiler_yolu = "kisiler.csv"
    iliskiler_yolu = "iliskiler.csv"
    if not (os.path.exists(kisiler_yolu) and os.path.exists(iliskiler_yolu)):
        return None, None, "Varsayılan 'kisiler.csv' veya 'iliskiler.csv' dosyası bulunamadı. Lütfen sol menüden CSV dosyaları yükleyin."
    try:
        k_df = pd.read_csv(kisiler_yolu, encoding="utf-8")
        i_df = pd.read_csv(iliskiler_yolu, encoding="utf-8")
        return k_df, i_df, None
    except Exception as exc:
        return None, None, f"Varsayılan CSV dosyaları okunurken hata oluştu: {exc}"


def _yuklenen_csv_oku(yuklenen_dosya, beklenen_sutunlar: list[str], etiket: str) -> tuple[pd.DataFrame | None, str | None]:
    try:
        df = pd.read_csv(yuklenen_dosya, encoding="utf-8")
    except Exception as exc:
        return None, f"{etiket} dosyası okunamadı: {exc}"

    eksik_sutunlar = [s for s in beklenen_sutunlar if s not in df.columns]
    if eksik_sutunlar:
        return None, f"{etiket} dosyasında eksik sütunlar var: {', '.join(eksik_sutunlar)}"
    return df, None


def _dugum_rengi_al(
    kisi_id: str,
    renklendirme_modu: str,
    hucre_haritasi: dict[str, int],
    rol_haritasi: dict[str, str],
) -> str:
    if renklendirme_modu == "Tahmini Role Göre":
        rol = rol_haritasi.get(kisi_id, "Örgüt Üyesi")
        return ROL_PALETI.get(rol, "#64748b")
    hucre_no = hucre_haritasi.get(kisi_id, 1)
    return HUCRE_PALETI[(hucre_no - 1) % len(HUCRE_PALETI)]


def _lejant_html_olustur(
    renklendirme_modu: str,
    hucre_haritasi: dict[str, int],
    analiz_df: pd.DataFrame,
) -> str:
    ogeler: list[str] = []

    if renklendirme_modu == "Tahmini Role Göre":
        mevcut_roller = (
            analiz_df["tahmini_rol"].dropna().astype(str).unique().tolist()
            if not analiz_df.empty
            else list(ROL_PALETI.keys())
        )
        sirali_roller = [r for r in ROL_PALETI.keys() if r in mevcut_roller] + [
            r for r in mevcut_roller if r not in ROL_PALETI
        ]
        for rol in sirali_roller:
            renk = ROL_PALETI.get(rol, "#64748b")
            ogeler.append(
                f'<span class="lejant-oge"><span class="renk-nokta" style="background-color:{renk};"></span>{rol}</span>'
            )
    else:
        hucre_nolari = sorted(set(hucre_haritasi.values())) if hucre_haritasi else [1]
        for h_no in hucre_nolari:
            renk = HUCRE_PALETI[(h_no - 1) % len(HUCRE_PALETI)]
            ogeler.append(
                f'<span class="lejant-oge"><span class="renk-nokta" style="background-color:{renk};"></span>Hücre {h_no}</span>'
            )

    return f'<div class="lejant-satiri">{"".join(ogeler)}</div>'


def _pyvis_agi_olustur(
    G: nx.Graph,
    analiz_df: pd.DataFrame,
    hucre_haritasi: dict[str, int],
    renklendirme_modu: str,
    yukseklik: str = "620px",
) -> str:
    net = Network(height=yukseklik, width="100%", bgcolor="#0e1117", font_color="white", notebook=False)
    net.barnes_hut(
        gravity=-4500,
        central_gravity=0.35,
        spring_length=150,
        spring_strength=0.05,
        damping=0.09,
    )

    metrik_haritasi: dict[str, dict] = {}
    if not analiz_df.empty:
        for _, satir in analiz_df.iterrows():
            metrik_haritasi[str(satir["id"])] = {
                "isim": str(satir["isim"]),
                "sehir": str(satir["sehir"]),
                "onceki_sabika": int(satir["onceki_sabika"]),
                "para_hacmi": float(satir["para_hacmi"]),
                "risk_skoru": float(satir["risk_skoru"]),
                "tahmini_rol": str(satir["tahmini_rol"]),
            }

    rol_haritasi = {kid: info["tahmini_rol"] for kid, info in metrik_haritasi.items()}

    for node_id, attr in G.nodes(data=True):
        kid = str(node_id)
        info = metrik_haritasi.get(
            kid,
            {
                "isim": str(attr.get("isim", kid)),
                "sehir": str(attr.get("sehir", "")),
                "onceki_sabika": int(attr.get("onceki_sabika", 0)),
                "para_hacmi": 0.0,
                "risk_skoru": 10.0,
                "tahmini_rol": "Örgüt Üyesi",
            },
        )
        risk = float(info["risk_skoru"])
        boyut = 14 + (risk * 0.42)
        hucre_no = hucre_haritasi.get(kid, 1)
        renk = _dugum_rengi_al(kid, renklendirme_modu, hucre_haritasi, rol_haritasi)

        tooltip = (
            f"Ad Soyad: {info['isim']} ({kid})\n"
            f"Şehir: {info['sehir']}\n"
            f"Tahmini Rol: {info['tahmini_rol']}\n"
            f"Alt Hücre: Hücre {hucre_no}\n"
            f"Risk Skoru: {risk:.2f} / 100\n"
            f"Toplam Para Hacmi: {info['para_hacmi']:,.0f} TL\n"
            f"Önceki Sabıka: {info['onceki_sabika']}"
        )

        net.add_node(
            kid,
            label=f"{kid} - {info['isim']}",
            title=tooltip,
            size=boyut,
            color=renk,
        )

    for u, v, edge_attr in G.edges(data=True):
        weight = float(edge_attr.get("weight", 1.0))
        islem_sayisi = int(edge_attr.get("islem_sayisi", 1))
        toplam_para = float(edge_attr.get("toplam_para", 0.0))
        turler = ", ".join(edge_attr.get("turler", []))

        kalinlik = max(1.5, min(12.0, 1.5 + (weight * 0.25)))
        edge_title = (
            f"Bağlantı: {u} - {v}\n"
            f"İlişki Türleri: {turler}\n"
            f"İşlem Sayısı: {islem_sayisi}\n"
            f"Toplam Para Tutarı: {toplam_para:,.0f} TL\n"
            f"Ağırlık (Weight): {weight:.2f}"
        )

        net.add_edge(
            str(u),
            str(v),
            value=kalinlik,
            width=kalinlik,
            title=edge_title,
            color="#4b5563",
        )

    ham_html = net.generate_html()
    koyu_cerceve_css = """
    <style>
        html, body {
            margin: 0;
            padding: 0;
            background-color: #0e1117;
            overflow: hidden;
        }
        #mynetwork, .card {
            background-color: #0e1117 !important;
            border: 1px solid #2b2f3a !important;
            border-radius: 10px !important;
            box-shadow: none !important;
        }
    </style>
    """
    if "</head>" in ham_html:
        return ham_html.replace("</head>", f"{koyu_cerceve_css}</head>", 1)
    return f"{koyu_cerceve_css}{ham_html}"


def _dogrudan_temaslari_getir(
    secilen_id: str,
    iliskiler_filtreli_df: pd.DataFrame,
    kisiler_df: pd.DataFrame,
) -> pd.DataFrame:
    isim_sozlugu = {
        str(satir["id"]): str(satir["isim"]) for _, satir in kisiler_df.iterrows()
    }
    if iliskiler_filtreli_df.empty:
        return pd.DataFrame(columns=["hedef_id", "hedef_isim", "tur", "deger", "tarih"])

    ilgili = iliskiler_filtreli_df[
        (iliskiler_filtreli_df["kaynak_id"].astype(str) == secilen_id)
        | (iliskiler_filtreli_df["hedef_id"].astype(str) == secilen_id)
    ].copy()

    if ilgili.empty:
        return pd.DataFrame(columns=["hedef_id", "hedef_isim", "tur", "deger", "tarih"])

    kayitlar = []
    for _, satir in ilgili.iterrows():
        k_id = str(satir["kaynak_id"])
        h_id = str(satir["hedef_id"])
        karsi_id = h_id if k_id == secilen_id else k_id
        tur = str(satir["tur"])
        deger = float(satir["deger"])

        if tur == "Para_Transferi":
            deger_gosterim = f"{deger:,.0f} TL"
        elif tur == "Arama":
            deger_gosterim = f"{int(deger)} sn"
        else:
            deger_gosterim = f"{int(deger)} sinyal"

        kayitlar.append({
            "hedef_id": karsi_id,
            "hedef_isim": isim_sozlugu.get(karsi_id, karsi_id),
            "tur": tur,
            "deger": deger_gosterim,
            "tarih": str(satir["tarih"]),
        })

    return pd.DataFrame(kayitlar)


def main() -> None:
    st.title("Adli Ağ Analizi ve Suç Örgütü İstihbarat Sistemi")

    with st.sidebar:
        st.header("Veri Kaynağı ve Filtreler")
        veri_kaynagi = st.radio(
            "Veri Kaynağı Seçimi",
            options=["Varsayılan CSV Dosyaları", "Özel CSV Yükle"],
            index=0,
        )

        kisiler_df: pd.DataFrame | None = None
        iliskiler_df: pd.DataFrame | None = None

        if veri_kaynagi == "Varsayılan CSV Dosyaları":
            kisiler_df, iliskiler_df, hata = _varsayilan_veri_yukle()
            if hata:
                st.error(hata)
                st.stop()
        else:
            yuklenen_kisiler = st.file_uploader("kisiler.csv Yükle", type=["csv"], key="kisiler_uploader")
            yuklenen_iliskiler = st.file_uploader("iliskiler.csv Yükle", type=["csv"], key="iliskiler_uploader")

            if yuklenen_kisiler is None or yuklenen_iliskiler is None:
                st.info("Analize başlamak için hem kisiler.csv hem de iliskiler.csv dosyalarını yükleyin.")
                st.stop()

            kisiler_df, k_hata = _yuklenen_csv_oku(
                yuklenen_kisiler,
                ["id", "isim", "sehir", "onceki_sabika"],
                "kisiler.csv",
            )
            iliskiler_df, i_hata = _yuklenen_csv_oku(
                yuklenen_iliskiler,
                ["kaynak_id", "hedef_id", "tur", "deger", "tarih"],
                "iliskiler.csv",
            )

            if k_hata or i_hata:
                if k_hata:
                    st.error(k_hata)
                if i_hata:
                    st.error(i_hata)
                st.stop()

        mevcut_turler = (
            sorted(iliskiler_df["tur"].dropna().astype(str).unique().tolist())
            if iliskiler_df is not None and not iliskiler_df.empty
            else ILISKI_TURLERI
        )
        secili_turler = st.multiselect(
            "İlişki Türü Filtresi",
            options=mevcut_turler if mevcut_turler else ILISKI_TURLERI,
            default=mevcut_turler if mevcut_turler else ILISKI_TURLERI,
        )

        renklendirme_modu = st.radio(
            "Düğüm Renklendirme",
            options=["Alt Hücrelere Göre", "Tahmini Role Göre"],
            index=0,
        )

    assert kisiler_df is not None and iliskiler_df is not None

    if not secili_turler:
        st.warning("En az bir ilişki türü seçmelisiniz. Şu anda hiçbir ilişki türü seçili değil.")
        st.stop()

    filtreli_iliskiler_df = iliskiler_df[iliskiler_df["tur"].astype(str).isin(secili_turler)].copy()

    if filtreli_iliskiler_df.empty:
        st.warning("Seçilen ilişki türlerine ait kayıt bulunamadı. Lütfen farklı bir filtre seçin.")
        st.stop()

    G = agi_olustur(kisiler_df, filtreli_iliskiler_df)
    analiz_df = merkezilik_ve_rolleri_hesapla(G, filtreli_iliskiler_df)
    hucre_haritasi = alt_hucreleri_bul(G)

    toplam_supheli = len(kisiler_df)
    toplam_iliski = len(filtreli_iliskiler_df)
    alt_hucre_sayisi = len(set(hucre_haritasi.values())) if hucre_haritasi else 0

    if not analiz_df.empty:
        en_riskli = analiz_df.iloc[0]
        en_riskli_isim = str(en_riskli["isim"])
        en_riskli_delta = f"{en_riskli['tahmini_rol']} • {float(en_riskli['risk_skoru']):.1f}"
    else:
        en_riskli_isim = "Veri Yok"
        en_riskli_delta = None

    kpi1, kpi2, kpi3, kpi4 = st.columns([1, 1, 1, 1.5])
    kpi1.metric("Toplam Şüpheli Sayısı", toplam_supheli)
    kpi2.metric("Toplam İlişki Kaydı", toplam_iliski)
    kpi3.metric("Tespit Edilen Alt Hücre Sayısı", alt_hucre_sayisi)
    kpi4.metric("En Yüksek Riskli Şüpheli", en_riskli_isim, delta=en_riskli_delta, delta_color="off")

    st.markdown("---")

    sekme1, sekme2, sekme3, sekme4 = st.tabs([
        "1. İnteraktif Ağ Haritası",
        "2. Şüpheli Risk Sıralaması ve Profil",
        "3. Gizli Bağlantı Tahmini (Link Prediction)",
        "4. Operasyon ve Çökertme Simülasyonu",
    ])

    with sekme1:
        st.subheader("İnteraktif Ağ Haritası")
        if G.number_of_edges() == 0:
            st.warning("Mevcut filtrelerle ağda görüntülenecek bağlantı bulunamadı.")
        else:
            lejant_html = _lejant_html_olustur(
                renklendirme_modu=renklendirme_modu,
                hucre_haritasi=hucre_haritasi,
                analiz_df=analiz_df,
            )
            st.markdown(lejant_html, unsafe_allow_html=True)

            ag_html = _pyvis_agi_olustur(
                G=G,
                analiz_df=analiz_df,
                hucre_haritasi=hucre_haritasi,
                renklendirme_modu=renklendirme_modu,
                yukseklik="640px",
            )
            components.html(ag_html, height=660, scrolling=True)

    with sekme2:
        st.subheader("Şüpheli Risk Sıralaması")
        gosterim_df = analiz_df.copy()
        gosterim_df["alt_hucre"] = gosterim_df["id"].map(lambda x: f"Hücre {hucre_haritasi.get(str(x), 1)}")
        gosterim_df["para_hacmi"] = gosterim_df["para_hacmi"].map(lambda x: f"{float(x):,.0f} TL")
        st.dataframe(
            gosterim_df[[
                "id",
                "isim",
                "sehir",
                "alt_hucre",
                "tahmini_rol",
                "risk_skoru",
                "derece",
                "betweenness",
                "pagerank",
                "para_hacmi",
                "onceki_sabika",
            ]],
            use_container_width=True,
            hide_index=True,
        )

        st.subheader("Şüpheli Profil Detayı")
        if analiz_df.empty:
            st.warning("Profil görüntülenecek şüpheli kaydı bulunamadı.")
        else:
            kisi_secenekleri = [
                f"{row['id']} - {row['isim']}" for _, row in analiz_df.iterrows()
            ]
            secilen_etiket = st.selectbox("Şüpheli Seçin", options=kisi_secenekleri, key="profil_secim")
            secilen_id = secilen_etiket.split(" - ", 1)[0].strip()

            secili_satir = analiz_df[analiz_df["id"].astype(str) == secilen_id].iloc[0]
            secili_hucre = hucre_haritasi.get(secilen_id, 1)

            st.markdown(
                f"""
                <div class="profil-karti">
                    <h4>{secili_satir['isim']} ({secili_satir['id']}) — {secili_satir['tahmini_rol']}</h4>
                    <p><strong>Şehir:</strong> {secili_satir['sehir']} | <strong>Alt Hücre:</strong> Hücre {secili_hucre} | <strong>Risk Skoru:</strong> {secili_satir['risk_skoru']} / 100</p>
                    <p><strong>Derece:</strong> {int(secili_satir['derece'])} | <strong>Betweenness:</strong> {float(secili_satir['betweenness']):.4f} | <strong>PageRank:</strong> {float(secili_satir['pagerank']):.4f}</p>
                    <p><strong>Toplam Para Hacmi:</strong> {float(secili_satir['para_hacmi']):,.0f} TL | <strong>Önceki Sabıka:</strong> {int(secili_satir['onceki_sabika'])}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.markdown("**Doğrudan Temas Kurduğu Kişiler ve İşlemler**")
            temas_df = _dogrudan_temaslari_getir(secilen_id, filtreli_iliskiler_df, kisiler_df)
            if temas_df.empty:
                st.info("Bu kişinin seçili filtrelerde doğrudan teması bulunmuyor.")
            else:
                st.dataframe(temas_df, use_container_width=True, hide_index=True)

    with sekme3:
        st.subheader("Gizli Bağlantı Tahmini (Link Prediction)")
        st.info(
            "Bu listedeki kişilerin mevcut kayıtlarda doğrudan teması bulunmamaktadır; "
            "ancak ortak komşu ve çevre yapısına (Adamic-Adar İndeksi) göre gizli işbirlikçi olma ihtimalleri yüksektir."
        )
        gizli_df = gizli_baglantilari_tahmin_et(G, top_n=10)
        if gizli_df.empty:
            st.warning("Mevcut ağ yapısında gizli bağlantı adayı bulunamadı.")
        else:
            st.dataframe(gizli_df, use_container_width=True, hide_index=True)

    with sekme4:
        st.subheader("Operasyon ve Çökertme Simülasyonu")
        if analiz_df.empty:
            st.warning("Simülasyon için şüpheli verisi bulunamadı.")
        else:
            varsayilan_hedefler = (
                analiz_df.sort_values(by="betweenness", ascending=False)["id"]
                .head(2)
                .astype(str)
                .tolist()
            )
            tum_idler = analiz_df["id"].astype(str).tolist()
            id_isim_haritasi = {
                str(row["id"]): f"{row['id']} - {row['isim']} ({row['tahmini_rol']})"
                for _, row in analiz_df.iterrows()
            }

            secilen_hedefler = st.multiselect(
                "Ağdan Çıkarılacak (Tutuklanacak) Şüphelileri Seçin",
                options=tum_idler,
                default=[hid for hid in varsayilan_hedefler if hid in tum_idler],
                format_func=lambda x: id_isim_haritasi.get(x, x),
                key="simulasyon_hedefler",
            )

            if not secilen_hedefler:
                st.warning("Simülasyon için en az bir şüpheli seçmelisiniz.")
            else:
                sim_sonuc = tutuklama_simulasyonu(G, secilen_hedefler)

                m1, m2, m3 = st.columns(3)
                m1.metric("Verimlilik Düşüşü (%)", f"%{sim_sonuc['verimlilik_dususu_yuzde']:.2f}")
                m2.metric(
                    "Parça Sayısı (Önce -> Sonra)",
                    f"{sim_sonuc['onceki_parca_sayisi']} -> {sim_sonuc['sonraki_parca_sayisi']}",
                )
                m3.metric(
                    "En Büyük Hücre Boyutu (Önce -> Sonra)",
                    f"{sim_sonuc['onceki_en_buyuk_bilesen']} -> {sim_sonuc['sonraki_en_buyuk_bilesen']}",
                )

                st.markdown("**Operasyon Sonrası Parçalanmış Ağ Haritası**")
                G_kalan = G.copy()
                G_kalan.remove_nodes_from([nid for nid in secilen_hedefler if nid in G_kalan])
                kalan_analiz_df = analiz_df[~analiz_df["id"].astype(str).isin(secilen_hedefler)].copy()
                kalan_hucre_haritasi = alt_hucreleri_bul(G_kalan)

                if G_kalan.number_of_nodes() == 0:
                    st.warning("Ağda hiç şüpheli kalmadı.")
                else:
                    kalan_html = _pyvis_agi_olustur(
                        G=G_kalan,
                        analiz_df=kalan_analiz_df,
                        hucre_haritasi=kalan_hucre_haritasi,
                        renklendirme_modu=renklendirme_modu,
                        yukseklik="580px",
                    )
                    components.html(kalan_html, height=600, scrolling=True)


if __name__ == "__main__":
    main()
