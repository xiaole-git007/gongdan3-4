from settings import *
import threading, webbrowser, time, sys

url = "http://127.0.0.1:8344/"


def online():
    try:
        return "cases" in ask(url + "api/cases", timeout=2)
    except Exception:
        return False


def browse():
    for _ in range(60):
        if online():
            webbrowser.open(url)
            break
        time.sleep(0.5)


if __name__ == "__main__":
    if online():
        webbrowser.open(url)
    else:
        import uvicorn

        if "--quiet" not in sys.argv:
            threading.Thread(target=browse, daemon=True).start()
        uvicorn.run("src.api:app", host="127.0.0.1", port=8344)
