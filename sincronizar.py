#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Liga o Anime Hub ao vault do Obsidian.

  python sincronizar.py gerar  --animes "CAMINHO/Entretenimento/Animes"
      Le Biblioteca/*/*_Visao_Geral.md (e *_Temporadas.md) e reescreve data/animes.js.

  python sincronizar.py aplicar progresso.json --animes "CAMINHO/Entretenimento/Animes"
      Grava no frontmatter o que foi marcado no site (episodios_assistidos, progresso,
      status, nota_pessoal, datas) e roda atualizar_estatisticas.py. --check so mostra.

Datas (AAAA-MM-DD), automaticas e sem inventar nada:
  - data_inicio: quando uma obra que NAO tinha comecado passa para `assistindo` ou ganha o
    primeiro episodio. Obras que ja estavam em andamento (episodios ou status de andamento)
    nao ganham data inventada.
  - Clique por engano: se voltar para fila/proximo/em_avaliacao/quero_assistir sem nenhum
    episodio assistido, a data_inicio e removida.
  - data_conclusao: na transicao para `concluido`; reabrir a obra a remove.
  - Data digitada no site (modal) sempre vence a automatica.

Historico de episodios: cada vez que episodios_assistidos muda, uma linha (dia, hora, obra,
de -> para) e acrescentada a Historico_Episodios.jsonl, ao lado do atualizar_estatisticas.py.
O site e as tabelas do Obsidian (Dashboard e Estatisticas) leem esse arquivo.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
STATUS = {"concluido", "proximo", "fila", "em_avaliacao", "quero_assistir",
          "continuacao_pendente", "a_confirmar", "assistindo", "pausado"}
DATA_RE = re.compile(r"\d{4}-\d{2}-\d{2}$")
INICIADOS = {"assistindo", "continuacao_pendente", "pausado", "concluido"}   # implicam que ja comecou
NAO_INICIADOS = {"fila", "proximo", "em_avaliacao", "quero_assistir"}         # ainda nao comecou
LOG = "Historico_Episodios.jsonl"
MOMENTO_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$")


def frontmatter(texto):
    m = re.match(r"^---\r?\n(.*?)\r?\n---", texto, re.S)
    campos = {}
    if m:
        for linha in m.group(1).splitlines():
            if not linha.startswith(" ") and ":" in linha:
                k, v = linha.split(":", 1)
                campos[k.strip()] = v.strip()
    return campos


def num(v):
    return int(float(v)) if v not in ("", None) else None


def temporadas(animes, pasta):
    p = animes / "Biblioteca" / pasta / f"{pasta}_Temporadas.md"
    if not p.exists():
        return []
    t = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    return [int(x) for x in re.findall(r"^\| \d+ \| [^|]+ \| (\d+) \|", t, re.M)]


CONT = {"confirmada": "Temporada confirmada", "anunciada": "Temporada anunciada",
        "em_producao": "Em produção", "sem_confirmacao": "Sem confirmação",
        "concluida": "Obra concluída"}
EXT_CAPA = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif")
NOMES_CAPA = ("capa", "cover", "poster")


def sinopse(texto):
    """Texto da secao ## Sinopse, com paragrafos separados por linha em branco."""
    m = re.search(r"^## Sinopse\s*\n(.*?)(?=^## |\Z)", texto, re.S | re.M)
    if not m:
        return ""
    blocos = [" ".join(b.split()) for b in re.split(r"\n\s*\n", m.group(1).strip())]
    return "\n\n".join(b for b in blocos if b)


def capa(animes, pasta, destino):
    """Copia capa.jpg/png/... de Imagens_e_Referencias para data/capas. Devolve o caminho web ou None."""
    pasta_img = animes / "Biblioteca" / pasta / "Imagens_e_Referencias"
    if not pasta_img.is_dir():
        return None
    for nome in NOMES_CAPA:
        for ext in EXT_CAPA:
            origem = pasta_img / f"{nome}{ext}"
            if origem.is_file():
                destino.mkdir(parents=True, exist_ok=True)
                (destino / f"{pasta}{ext}").write_bytes(origem.read_bytes())
                return f"data/capas/{pasta}{ext}"
    return None


def vault_info(animes):
    """Nome do vault (pasta com .obsidian) e caminho de Animes dentro dele."""
    animes = Path(animes).resolve()
    for p in [animes, *animes.parents]:
        if (p / ".obsidian").is_dir():
            return p.name, animes.relative_to(p).as_posix()
    return animes.parent.parent.name, f"{animes.parent.name}/{animes.name}"


def ler_historico(animes, limite=None):
    """Eventos do historico, do mais antigo para o mais recente. Linhas invalidas sao ignoradas."""
    p = Path(animes) / LOG
    if not p.is_file():
        return []
    eventos = []
    for linha in p.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(linha)
        except ValueError:
            continue
        if isinstance(ev, dict) and isinstance(ev.get("ts"), str) and ev.get("f"):
            eventos.append(ev)
    eventos.sort(key=lambda e: e["ts"])
    return eventos[-limite:] if limite else eventos


def registrar_evento(animes, ev):
    with open(Path(animes) / LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def gerar(animes):
    itens = []
    destino_js = AQUI / "data" / "animes.js"
    pasta_capas = AQUI / "data" / "capas"
    usadas = set()
    for p in sorted((animes / "Biblioteca").glob("*/*_Visao_Geral.md")):
        texto = p.read_text(encoding="utf-8")
        d = frontmatter(texto)
        g = re.search(r"\|\s*Gêneros\s*\|\s*(.*?)\s*\|", texto)
        nota = d.get("nota_pessoal", "")
        img = capa(animes, p.parent.name, pasta_capas)
        if img:
            usadas.add(Path(img).name)
        itens.append({
            "f": p.parent.name,
            "t": d.get("anime") or p.parent.name.replace("_", " "),
            "y": num(d.get("ano")) or 0,
            "s": d.get("status", ""),
            "e": num(d.get("episodios_total")) or 0,
            "m": num(d.get("tempo_total_min")) or 0,
            "a": num(d.get("episodios_assistidos")),
            "g": [x.strip() for x in g.group(1).split(",")] if g and g.group(1) != "—" else [],
            "st": d.get("estudio", ""),
            "n": float(nota) if nota else None,
            "tp": temporadas(animes, p.parent.name),
            "di": d.get("data_inicio") or None,
            "dc": d.get("data_conclusao") or None,
            "sn": sinopse(texto),
            "du": num(d.get("duracao_ep_min")) or 0,
            "co": CONT.get(d.get("continuacao", ""), ""),
            "img": img,
            "o": num(d.get("ordem")) or 0,
        })
    if pasta_capas.is_dir():
        for f in pasta_capas.iterdir():
            if f.is_file() and f.name not in usadas:
                f.unlink()
    destino_js.parent.mkdir(exist_ok=True)
    nome, base = vault_info(animes)
    cab = "window.VAULT = " + json.dumps({"nome": nome, "base": base}, ensure_ascii=False) + ";\n"
    cab += "window.HISTORICO = " + json.dumps(ler_historico(animes, 400), ensure_ascii=False) + ";\n"
    destino_js.write_text(cab + "window.ANIMES = " + json.dumps(itens, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    print(f"{len(itens)} obras gravadas em {destino_js}")


def definir(texto, chave, valor):
    linha = f"{chave}: {'' if valor is None else valor}"
    padrao = re.compile(rf"^{chave}:.*$", re.M)
    if padrao.search(texto):
        return padrao.sub(lambda _: linha, texto, count=1)
    return re.sub(r"\n---", f"\n{linha}\n---", texto, count=1)


def definir_opcional(texto, chave, valor):
    """Campo opcional: so cria a linha se houver valor; se ja existe, atualiza ou esvazia."""
    if valor:
        return definir(texto, chave, valor)
    if re.search(rf"^{chave}:", texto, re.M):
        return definir(texto, chave, None)
    return texto


def gravar_ordem(animes, pastas):
    """Grava a ordem da fila no frontmatter (ordem: 1, 2, 3...) de cada Visao_Geral.
    Valida todas as pastas antes de escrever; nada e gravado se alguma for invalida."""
    if not isinstance(pastas, list) or not pastas:
        raise ValueError("lista de pastas vazia")
    alvos = []
    for i, pasta in enumerate(pastas, start=1):
        if not isinstance(pasta, str) or not re.fullmatch(r"[A-Za-z0-9_]+", pasta):
            raise ValueError(f"pasta invalida: {pasta!r}")
        nota = animes / "Biblioteca" / pasta / f"{pasta}_Visao_Geral.md"
        if not nota.is_file():
            raise ValueError(f"nota nao encontrada: {pasta}")
        alvos.append((nota, i))
    for nota, i in alvos:
        texto = nota.read_text(encoding="utf-8")
        nota.write_text(definir(texto, "ordem", i), encoding="utf-8")
    return len(alvos)


def _data(v, campo):
    if v in (None, ""):
        return ""
    if not isinstance(v, str) or not DATA_RE.match(v):
        raise ValueError(f"{campo} deve ser AAAA-MM-DD")
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        raise ValueError(f"{campo} invalida")
    return v


def gravar_alteracao(animes, alt, hoje=None):
    """Valida e grava uma alteracao na Visao_Geral. Retorna {'di':..., 'dc':...}.
    Levanta ValueError se algo for invalido (nada e gravado)."""
    pasta = alt.get("pasta", "")
    if not re.fullmatch(r"[A-Za-z0-9_]+", pasta):
        raise ValueError("pasta invalida")
    nota = animes / "Biblioteca" / pasta / f"{pasta}_Visao_Geral.md"
    if not nota.is_file():
        raise ValueError(f"nota nao encontrada: {pasta}")
    st = alt.get("status")
    if st not in STATUS:
        raise ValueError("status invalido")
    texto = nota.read_text(encoding="utf-8")
    d0 = frontmatter(texto)
    total = num(d0.get("episodios_total")) or 0
    ass, nt = alt.get("episodios_assistidos"), alt.get("nota_pessoal")
    if ass is not None and not (isinstance(ass, int) and 0 <= ass <= total):
        raise ValueError("episodios fora do intervalo")
    if nt is not None and not (isinstance(nt, (int, float)) and 0 <= nt <= 10):
        raise ValueError("nota fora do intervalo")
    quando = alt.get("data_alteracao")
    hoje = quando if isinstance(quando, str) and DATA_RE.match(quando) else (hoje or datetime.date.today().isoformat())

    di, dc = d0.get("data_inicio", ""), d0.get("data_conclusao", "")
    st0, ass0 = d0.get("status", ""), num(d0.get("episodios_assistidos")) or 0
    ja_comecou = ass0 > 0 or st0 in INICIADOS
    if "data_inicio" in alt:
        di = _data(alt["data_inicio"], "data_inicio")
    elif not di and not ja_comecou and (st == "assistindo" or (ass or 0) > 0):
        di = hoje  # comecou agora, pelo status ou pelo primeiro episodio
    elif di and st in NAO_INICIADOS and not (ass or 0):
        di = ""    # clique por engano: voltou para antes de comecar
    if "data_conclusao" in alt:
        dc = _data(alt["data_conclusao"], "data_conclusao")
    elif st == "concluido" and d0.get("status") != "concluido" and not dc:
        dc = hoje
    elif st != "concluido" and dc:
        dc = ""  # obra reaberta: a data de conclusao deixa de valer
    if di and dc and di > dc:
        raise ValueError("data_inicio depois de data_conclusao")

    novo = texto
    if ass is not None:
        novo = definir(novo, "episodios_assistidos", ass)
        if total:
            novo = definir(novo, "progresso", round(ass / total * 100))
    novo = definir(novo, "status", st)
    novo = definir(novo, "nota_pessoal", nt)
    novo = definir_opcional(novo, "data_inicio", di)
    novo = definir_opcional(novo, "data_conclusao", dc)
    if novo != texto:
        nota.write_text(novo, encoding="utf-8")
    ev = None
    de = num(d0.get("episodios_assistidos"))  # None = progresso ainda nao informado
    if ass is not None and ass != de:
        momento = alt.get("momento")
        if isinstance(momento, str) and MOMENTO_RE.match(momento):
            ts = momento if len(momento) > 16 else momento + ":00"
        else:
            ts = datetime.datetime.now().isoformat(timespec="seconds")
        ev = {"ts": ts, "f": pasta, "t": d0.get("anime") or pasta.replace("_", " "),
              "de": de, "para": ass, "d": 0 if de is None else ass - de}
        registrar_evento(animes, ev)
    return {"di": di or None, "dc": dc or None, "ev": ev}


def aplicar(animes, arquivo, check):
    dados = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    for alt in dados["alteracoes"]:
        print(f"{'[check] ' if check else ''}{alt['pasta']}: eps={alt.get('episodios_assistidos')} "
              f"status={alt['status']} nota={alt.get('nota_pessoal')}")
        if check:
            continue
        try:
            gravar_alteracao(animes, alt)
        except ValueError as e:
            print(f"  aviso: {e}")
    script = animes / "atualizar_estatisticas.py"
    if not check and script.exists():
        subprocess.run([sys.executable, str(script)], check=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["gerar", "aplicar"])
    ap.add_argument("arquivo", nargs="?")
    ap.add_argument("--animes", required=True, help="pasta Entretenimento/Animes do vault")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    pasta = Path(a.animes)
    if a.modo == "gerar":
        gerar(pasta)
    else:
        if not a.arquivo:
            ap.error("informe o progresso.json")
        aplicar(pasta, a.arquivo, a.check)
