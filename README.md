cat << 'EOF' > README.md
# Forensic Network Analysis & Criminal Intelligence System

A multi-layer graph analytics desktop application built with **Python, NetworkX, SciPy, PyVis, Streamlit, and PyWebView** to uncover hidden hierarchies, sub-cells, unreported links, and disruption impact in criminal investigation data.

> **Note / Uyarı:** All phone (HTS), financial transfer, and cell tower records in this repository (`kisiler.csv`, `iliskiler.csv`, and `vaka2/`) are **100% synthetic** datasets created strictly for educational and portfolio demonstration purposes.

---

## English Overview

Traditional frequency- or criminal-record-based filtering often flags loud field operatives while missing low-contact "Shadow Leaders." This tool fuses three forensic data layers into a single undirected weighted graph $G = (V, E, W)$:

| Layer | Edge Weight Formula | Forensic Rationale |
| :--- | :--- | :--- |
| `Para_Transferi` (TL) | `value / 10000` | Financial command chain |
| `Arama` (Seconds) | `value / 1200` | Operational communication intensity |
| `Ortak_Baz_Istasyonu` | `value * 0.4` | Physical co-location evidence |

### Core Modules & Algorithms
* **Role Detection (Weighted PageRank):** Identifies low-degree, zero-record "Shadow Leaders" controlling major financial flow.
* **Broker / Courier Detection (Betweenness Centrality):** Finds bottleneck actors bridging separate cells.
* **Cell Discovery (Greedy Modularity):** Unsupervised clustering of organizational sub-cells without predefined labels.
* **Hidden Link Prediction (Adamic-Adar Index):** Ranks unrecorded pairs likely to collaborate based on shared neighbors in closed circles.
* **Disruption Simulation (Global Efficiency & LCC):** Measures network fragmentation and communication loss after removing selected suspects.

### Validation Results (2 Synthetic Cases)
| Metric | Case 1 (Default) | Case 2 (`vaka2/` External CSV) |
| :--- | :---: | :---: |
| Suspects / Records | 35 / 257 | 16 / 101 |
| Detected Sub-Cells | 3 (`14 – 13 – 8`) | 2 (`9 – 7`) |
| Shadow Leader (0 record, deg=3) | `K01` Ahmet Yılmaz (`100.0`, PR `0.0803`) | `S01` Hakan Karaca (`100.0`, PR `0.1765`) |
| Key Bridges (Betweenness) | `K21` (`0.5011`), `K08` | `S08` (`0.5384`), `S07` (`0.5143`) |
| Hidden Link Check (0 direct records) | `K10 ↔ K15` (8 common, `3.4386`) | `S10 ↔ S14` (Rank #1, `3.8272`) |
| 2-Bridge Removal Impact | `-43.66%` efficiency (`1→3` parts, `35→14` LCC) | `-29.32%` efficiency (`1→2` parts, `16→8` LCC) |

---

## Türkçe Özet

Geleneksel arama sıklığı veya sabıka kaydı filtreleri sahadaki gürültülü elemanları öne çıkarırken, az kişiyle temas eden ve finansı arka plandan yöneten **Gölge Liderleri** kaçırabilir. Bu uygulama telefon (`Arama`), para transferi (`Para_Transferi`) ve ortak baz istasyonu (`Ortak_Baz_Istasyonu`) verilerini tek bir ağırlıklı graf üzerinde birleştirir.

* **Otomatik Rol & Risk Skorlaması:** Ağırlıklı PageRank ve Betweenness Centrality ile 0–100 arası risk skoru (önceliklendirme / *triage* amaçlıdır, kesin suçluluk kararı değildir).
* **Alt Hücre Keşfi:** Greedy Modularity ile sabit sayı vermeden otomatik hücre ayrımı (Vaka 1'de 3, Vaka 2'de 2 hücre).
* **Gizli Bağlantı Tahmini:** Adamic-Adar indeksi ile mevcut kayıtlarda görünmeyen muhtemel işbirlikçiler.
* **Operasyon / Çökertme Simülasyonu:** Seçilen düğümler çıkarıldığında Global Efficiency düşüşü ve En Büyük Bağlı Bileşen (LCC) daralması.
* **Harici CSV Desteği:** Arayüzden `kisiler.csv` ve `iliskiler.csv` yükleyerek farklı veri setleriyle anında test edilebilir (`vaka2/` klasörü hazır örnek içerir).

---

## Quick Start / Kurulum ve Çalıştırma

`masaustu_baslat.py` automatically creates a virtual environment (`venv`), installs `requirements.txt`, and launches the app inside a native desktop window (PyWebView).

```bash
# macOS / Linux
python3 masaustu_baslat.py

# Windows
python masaustu_baslat.py
