#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Anime Hub ao vivo: serve o site em localhost e grava as marcacoes no vault.

  python servir.py                         # usa a pasta-mae se ela tiver Biblioteca/
  python servir.py --animes "CAMINHO/Entretenimento/Animes" --porta 8765

Seguranca: ouve so em 127.0.0.1, aceita so requisicoes vindas do proprio site e
altera apenas episodios_assistidos, progresso, status, nota_pessoal, data_inicio e data_conclusao das notas
*_Visao_Geral.md. Depois de cada gravacao roda atualizar_estatisticas.py.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import sincronizar as sync
import novo_anime

AQUI = Path(__file__).resolve().parent
TRAVA = threading.Lock()
ANIMES = None
PORTA = 8765


def depois_de_gravar():
    script = ANIMES / "atualizar_estatisticas.py"
    if script.exists():
        subprocess.run([sys.executable, str(script)], capture_output=True, check=False)
    sync.gerar(ANIMES)


class Servidor(ThreadingHTTPServer):
    # No Windows SO_REUSEADDR deixa duas copias ocuparem a mesma porta em silencio,
    # e a requisicao cai na copia antiga (sem /api/ordem). Falhar alto e melhor.
    allow_reuse_address = False
    daemon_threads = True


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(AQUI), **k)

    def _json(self, codigo, obj):
        corpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _origem_ok(self):
        o = self.headers.get("Origin")
        return o is None or o in (f"http://127.0.0.1:{PORTA}", f"http://localhost:{PORTA}")

    def do_GET(self):
        if self.path == "/api/ping":
            return self._json(200, {"ok": True})
        return super().do_GET()

    def do_POST(self):
        if self.path == "/api/novo":
            if not self._origem_ok():
                return self._json(403, {"erro": "negado"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                dados = json.loads(self.rfile.read(n).decode("utf-8"))
                with TRAVA:
                    pasta = novo_anime.criar(ANIMES, dados)
                    depois_de_gravar()
                return self._json(200, {"ok": True, "pasta": pasta.name})
            except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
                return self._json(400, {"erro": str(e)})
        if self.path == "/api/ordem":
            if not self._origem_ok():
                return self._json(403, {"erro": "negado"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                dados = json.loads(self.rfile.read(n).decode("utf-8"))
                with TRAVA:
                    total = sync.gravar_ordem(ANIMES, dados["pastas"])
                    depois_de_gravar()
                return self._json(200, {"ok": True, "total": total})
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
                return self._json(400, {"erro": str(e)})
        if self.path == "/api/encerrar":
            if not self._origem_ok():
                return self._json(403, {"erro": "negado"})
            self._json(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if self.path != "/api/salvar" or not self._origem_ok():
            return self._json(403, {"erro": "negado"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            dados = json.loads(self.rfile.read(n).decode("utf-8"))
            with TRAVA:
                resultados = []
                for alt in dados["alteracoes"]:
                    resultados.append({"pasta": alt.get("pasta"), **sync.gravar_alteracao(ANIMES, alt)})
                depois_de_gravar()
            self._json(200, {"ok": True, "resultados": resultados})
        except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
            self._json(400, {"erro": str(e)})

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


def ja_rodando(porta):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/ping", timeout=3) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def pedir_encerramento(porta):
    """Pede a uma instancia do Anime Hub que se encerre. False se ela for antiga."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{porta}/api/encerrar", data=b"{}",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=4) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--animes", help="pasta Entretenimento/Animes do vault")
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--sem-navegador", action="store_true")
    a = ap.parse_args()
    ANIMES = Path(a.animes) if a.animes else AQUI.parent
    if not (ANIMES / "Biblioteca").is_dir():
        sys.exit(f"Nao achei {ANIMES / 'Biblioteca'}. Use --animes com o caminho da pasta Animes.")
    PORTA = a.porta
    sync.gerar(ANIMES)
    url = f"http://127.0.0.1:{PORTA}/index.html"
    try:
        srv = Servidor(("127.0.0.1", PORTA), H)
    except OSError:
        if ja_rodando(PORTA):
            if pedir_encerramento(PORTA):
                print("Fechei a instancia anterior do Anime Hub. Subindo de novo...", flush=True)
                for _ in range(40):
                    if not ja_rodando(PORTA):
                        break
                    time.sleep(0.25)
                for _ in range(40):
                    try:
                        srv = Servidor(("127.0.0.1", PORTA), H)
                        break
                    except OSError:
                        time.sleep(0.25)
                else:
                    srv = None
            else:
                srv = None
                print(f"A porta {PORTA} esta com uma versao antiga do Anime Hub, que nao "
                      f"consegue se encerrar sozinha.", flush=True)
        else:
            srv = None
            print(f"A porta {PORTA} esta ocupada por outro programa.", flush=True)
        if srv is None:
            for p in range(PORTA + 1, PORTA + 10):
                try:
                    srv = Servidor(("127.0.0.1", p), H)
                    PORTA = p
                    url = f"http://127.0.0.1:{PORTA}/index.html"
                    print(f"Usei a porta {PORTA} em vez disso.", flush=True)
                    break
                except OSError:
                    continue
        if srv is None:
            sys.exit(f"Nao consegui abrir nenhuma porta entre {PORTA} e {PORTA + 9}. "
                     f"Feche o python.exe antigo no Gerenciador de Tarefas.")
    print(f"Anime Hub ao vivo em {url}\nVault: {ANIMES}\nCtrl+C para encerrar.", flush=True)
    if not a.sem_navegador:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    pidfile = AQUI / "data" / "servidor.pid"
    try:
        pidfile.parent.mkdir(parents=True, exist_ok=True)
        pidfile.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        pidfile = None
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
        if pidfile is not None:
            try:
                if pidfile.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    pidfile.unlink()
            except OSError:
                pass
