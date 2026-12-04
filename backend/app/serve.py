"""npm run demo: nyalakan server demo AGORA lalu buka browser."""

import socket
import threading
import webbrowser

import uvicorn

HOST, PORT = "127.0.0.1", 8765


def main() -> None:
    with socket.socket() as probe:
        if probe.connect_ex((HOST, PORT)) == 0:
            raise SystemExit(
                f"Port {PORT} sudah dipakai, kemungkinan server AGORA lain masih jalan.\n"
                "Tutup terminal server itu dengan Ctrl+C, atau di macOS/Linux jalankan:\n"
                f"  kill $(lsof -tiTCP:{PORT} -sTCP:LISTEN)\n"
                "lalu ulangi npm run demo."
            )
    url = f"http://{HOST}:{PORT}/"
    print(f"AGORA demo berjalan di {url}\nTekan Ctrl+C untuk berhenti.")
    threading.Timer(1.5, webbrowser.open, args=[url]).start()
    uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
