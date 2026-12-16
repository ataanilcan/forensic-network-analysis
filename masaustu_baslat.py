import os
import socket
import subprocess
import sys
import time
import urllib.request


def bos_port_bul(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        s.listen(1)
        return int(s.getsockname()[1])


def sunucu_hazir_mi(url: str, zaman_asimi: float = 20.0) -> bool:
    baslangic = time.monotonic()
    while time.monotonic() - baslangic < zaman_asimi:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as yanit:
                if yanit.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def sureci_kapat(surec: subprocess.Popen | None) -> None:
    if surec is None:
        return
    if surec.poll() is not None:
        return

    surec.terminate()
    try:
        surec.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        surec.kill()
        try:
            surec.wait(timeout=3.0)
        except Exception:
            pass


def venv_hazirla_ve_gec(betik_klasoru: str) -> None:
    venv_klasoru = os.path.join(betik_klasoru, "venv")
    if sys.platform == "win32":
        venv_python = os.path.join(venv_klasoru, "Scripts", "python.exe")
    else:
        venv_python = os.path.join(venv_klasoru, "bin", "python")

    if not os.path.exists(venv_python):
        print("Sanal ortam (venv) bulunamadı, oluşturuluyor...")
        subprocess.check_call([sys.executable, "-m", "venv", venv_klasoru])

        gereksinimler_yolu = os.path.join(betik_klasoru, "requirements.txt")
        if os.path.exists(gereksinimler_yolu):
            print("Gerekli paketler yükleniyor (requirements.txt)...")
            subprocess.check_call([venv_python, "-m", "pip", "install", "-r", gereksinimler_yolu])
        else:
            print("Uyarı: requirements.txt bulunamadı, paket kurulumu atlandı.")

    venv_icinde_mi = os.path.abspath(sys.prefix) == os.path.abspath(venv_klasoru)
    if not venv_icinde_mi:
        cikis_kodu = subprocess.call(
            [venv_python, os.path.abspath(__file__), *sys.argv[1:]],
            cwd=betik_klasoru,
        )
        sys.exit(cikis_kodu)


def main() -> None:
    betik_klasoru = os.path.dirname(os.path.abspath(__file__))
    venv_hazirla_ve_gec(betik_klasoru)

    import webview

    app_yolu = os.path.join(betik_klasoru, "app.py")
    port = bos_port_bul("127.0.0.1")
    sunucu_url = f"http://127.0.0.1:{port}"
    saglik_url = f"{sunucu_url}/_stcore/health"

    komut = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        app_yolu,
        "--server.port",
        str(port),
        "--server.headless",
        "true",
        "--browser.gatherUsageStats",
        "false",
    ]

    popen_argumanlari: dict = {
        "cwd": betik_klasoru,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }

    if sys.platform == "win32":
        popen_argumanlari["creationflags"] = subprocess.CREATE_NO_WINDOW

    streamlit_sureci: subprocess.Popen | None = None

    try:
        streamlit_sureci = subprocess.Popen(komut, **popen_argumanlari)

        if not sunucu_hazir_mi(saglik_url, zaman_asimi=20.0):
            raise RuntimeError(
                f"Streamlit sunucusu 20 saniye içinde yanıt vermedi ({saglik_url})."
            )

        webview.create_window(
            title="Adli Ağ Analizi ve Suç Örgütü İstihbarat Sistemi",
            url=sunucu_url,
            width=1400,
            height=860,
            min_size=(1000, 650),
            background_color="#0e1117",
        )
        webview.start()
    finally:
        sureci_kapat(streamlit_sureci)


if __name__ == "__main__":
    main()
