#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Cria as quatro notas de um anime novo em Biblioteca/<Pasta>/, no molde da biblioteca.

Uso (dentro de Entretenimento/Animes) - pergunta o que faltar:
    python novo_anime.py
    python novo_anime.py --pasta Frieren --titulo "Frieren: Beyond Journey's End" --ano 2023 \\
        --estudio Madhouse --generos "Fantasia, Aventura, Drama" --status quero_assistir \\
        --temporada 28:2023 --continuacao confirmada \\
        --personagem "Frieren|Protagonista" --personagem "Fern|Aprendiz"
    python novo_anime.py ... --simular   # so mostra o que criaria

Nada e inventado: sinopse, observacoes e personagens ficam como "A preencher" ate voce escrever.
Depois de criar, roda atualizar_estatisticas.py para a obra entrar nos indices e no dashboard.
Nao sobrescreve pasta existente.
"""
import argparse
import datetime
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

AQUI = Path(__file__).resolve().parent
# Roda tanto de Entretenimento/Animes/ quanto de Entretenimento/Animes/Anime_Hub/:
# a pasta Animes e a que tem Biblioteca/ dentro.
BASE = AQUI if (AQUI / "Biblioteca").is_dir() else AQUI.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import sincronizar_notas as sn

HOJE = datetime.date.today().isoformat()


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def perguntar(rotulo, padrao=None):
    resp = input(f"{rotulo}{f' [{padrao}]' if padrao else ''}: ").strip()
    return resp or padrao or ""


def montar(d):
    nome, titulo = d["pasta"], d["titulo"]
    eps = sum(e for e, _ in d["temporadas"])
    filmes_min = sum(f[3] for f in d["filmes"])
    minutos = eps * d["duracao"] + filmes_min
    st, cont = d["status"], d["continuacao"]
    label, rotulo_cont = sn.LABEL[st], sn.CONT[cont]
    generos = [g.strip() for g in d["generos"].split(",") if g.strip()]
    tags = ["anime", sn.TAG[st]] + [slug(g) for g in generos]
    original = d["original"] or titulo
    ntemp = len(d["temporadas"])
    ordem = [f"{n}. Temporada {n} — {e} episódios ({a})" for n, (e, a) in enumerate(d["temporadas"], 1)]
    ordem += [f"{len(ordem) + n}. {f[0]} — {f[1].lower()} ({f[2]})" for n, f in enumerate(d["filmes"], 1)]
    if not ordem:
        ordem = ["1. A preencher"]
    link = lambda s, rot: f"[[{nome}_{s}|{rot}]]"
    verif = f"continuacao_verificada_em: {HOJE}\n" if d["cont_informada"] else ""

    visao = f"""---
tipo: nota
titulo: {titulo}
criado: {HOJE}
tags:
{chr(10).join('  - ' + t for t in tags)}
anime: {titulo}
ano: {d['ano']}
estudio: {d['estudio']}
status: {st}
temporadas: {ntemp}
episodios_total: {eps}
duracao_ep_min: {d['duracao']}
tempo_total_min: {minutos}
episodios_assistidos: 0
progresso: 0
nota_pessoal:
continuacao: {cont}
{verif}---

# {titulo}

> {original} · {d['ano']} · {d['estudio']} · **{label}**

← [[{sn.INDICE[st]}]] | [[00_Dashboard_Animes]] | [[Entretenimento]]

## Ficha técnica

| Campo | Valor |
|---|---|
| Título original | {original} |
| Título internacional | {titulo} |
| Ano de lançamento | {d['ano']} |
| Estúdio | {d['estudio']} |
| Gêneros | {', '.join(generos) or '—'} |
| Temporadas | {ntemp} |
| Episódios | {eps if eps else '— (filme)'} |
| Duração média por episódio | {d['duracao']} min |
| Tempo total estimado | {sn.hhmm(minutos)} |
| Continuação | {rotulo_cont} |
| Status na biblioteca | {label} |
| Prioridade | {'Máxima' if st == 'proximo' else '—'} |

## Sinopse

{d['sinopse'] or 'A preencher.'}

## Ordem de exibição

{chr(10).join(ordem)}

## Progresso

| Métrica | Valor |
|---|---|
| Episódios assistidos | 0 de {eps} |
| Episódios restantes | {eps} |
| Progresso | {sn.barra(0)} 0% |
| Tempo assistido | 0h00 |
| Tempo restante | {sn.hhmm(minutos)} |

## Notas desta obra

- {link('Temporadas', 'Temporadas e Episódios')}
- {link('Personagens', 'Personagens')}
- {link('Experiencia', 'Minha Experiência')}

## Observações

- Criada em {HOJE} com novo_anime.py; sinopse e observações a preencher.

← [[{sn.INDICE[st]}]] | [[00_Dashboard_Animes]] | [[Entretenimento]]
"""

    if d["temporadas"]:
        acum, linhas = 0, []
        for n, (e, a) in enumerate(d["temporadas"], 1):
            t = e * d["duracao"]
            acum += t
            linhas.append(f"| {n} | Temporada {n} | {e} | {a} | {d['duracao']} min | {sn.hhmm(t)} | {sn.hhmm(acum)} |")
        tabela_temp = ("| # | Temporada | Episódios | Ano | Duração/ep | Tempo | Acumulado |\n|---|---|---|---|---|---|---|\n"
                       + "\n".join(linhas)
                       + f"\n| — | **Total** | **{eps}** | — | — | **{sn.hhmm(eps * d['duracao'])}** | — |")
    else:
        tabela_temp = "Esta obra não tem temporadas — é um filme."
    if d["filmes"]:
        tabela_fil = ("| Título | Tipo | Ano | Duração |\n|---|---|---|---|\n"
                      + "\n".join(f"| {f[0]} | {f[1]} | {f[2]} | {sn.hhmm(f[3])} |" for f in d["filmes"]))
    else:
        tabela_fil = "Nenhum filme, OVA ou especial registrado."
    voltar = f"[[{nome}_Visao_Geral|Visão Geral]] | [[00_Dashboard_Animes]]"
    temporadas = f"""---
tipo: nota
titulo: {titulo} — Temporadas e Episódios
criado: {HOJE}
tags:
  - anime
  - temporadas
  - episodios
anime: {titulo}
episodios_total: {eps}
tempo_total_min: {minutos}
---

# {titulo} — Temporadas e Episódios

← {voltar}

## Temporadas

{tabela_temp}

## Filmes, OVAs e especiais

{tabela_fil}

## Continuação

**{rotulo_cont}.** {d['texto_cont'] or 'A verificar.'}

## Ordem de exibição

{chr(10).join(ordem)}

## Como atualizar

1. Abra [[{nome}_Visao_Geral|Visão Geral]] e edite `episodios_assistidos` no frontmatter.
2. Rode `python "Entretenimento/Animes/atualizar_estatisticas.py"` para recalcular o dashboard.
3. Se uma temporada nova for anunciada, acrescente a linha na tabela acima e atualize `continuacao`.

← {voltar}
"""

    pers = "\n".join(f"| {n} | {p} | |" for n, p in d["personagens"]) or "| A preencher | | |"
    personagens = f"""---
tipo: nota
titulo: {titulo} — Personagens
criado: {HOJE}
tags:
  - anime
  - personagens
anime: {titulo}
---

# {titulo} — Personagens

← {voltar}

## Elenco principal

| Personagem | Papel | Favorito |
|---|---|---|
{pers}

> A coluna **Favorito** fica vazia até Davi marcar. Nada aqui é opinião — é só a lista factual de personagens.

## Favoritos de Davi

- **Personagem favorito:**
- **Personagem que menos gostei:**
- **Casal ou relacionamento que mais me marcou:**

← {voltar}
"""

    ligacoes = f"← [[{nome}_Visao_Geral|Visão Geral]] | [[{nome}_Personagens|Personagens]] | [[00_Dashboard_Animes]]"
    perguntas = ["O que achei da história?", "Qual personagem mais gostei?", "Qual personagem menos gostei?",
                 "Qual casal ou relacionamento mais me marcou?", "Qual foi o momento mais emocionante?",
                 "O final me agradou?", "Fiquei triste, feliz, surpreso ou decepcionado?",
                 "O que senti depois de terminar?", "O que mais gostei", "O que menos gostei",
                 "Recomendaria este anime?", "Comentários livres"]
    experiencia = f"""---
tipo: nota
titulo: {titulo} — Minha Experiência
criado: {HOJE}
tags:
  - anime
  - experiencia
  - diario
anime: {titulo}
nota_pessoal:
---

# {titulo} — Minha Experiência

{ligacoes}

> **Campos em branco de propósito.** Só Davi preenche. Nenhuma opinião foi inventada.

## Diário

{chr(10).join(f'### {p}{chr(10)}' for p in perguntas)}
## Nota pessoal

| Campo | Valor |
|---|---|
| Nota (0 a 10) | |
| Data em que terminei | |
| Reassistiria? | |

{ligacoes}
"""
    return {"Visao_Geral": visao, "Temporadas": temporadas, "Personagens": personagens, "Experiencia": experiencia}


def ler_argumentos():
    ap = argparse.ArgumentParser(description="Cria as 4 notas de um anime novo.")
    ap.add_argument("--pasta", help="PascalCase_Com_Underscore, ex.: Frieren")
    ap.add_argument("--titulo")
    ap.add_argument("--original", help="título original (opcional)")
    ap.add_argument("--ano", type=int)
    ap.add_argument("--estudio")
    ap.add_argument("--generos", help='ex.: "Romance, Comédia"')
    ap.add_argument("--status", choices=sorted(sn.LABEL))
    ap.add_argument("--temporada", action="append", help="EPISODIOS:ANO, repetir por temporada (ex.: 12:2023)")
    ap.add_argument("--filme", action="append", help='"Título|Tipo|Ano|minutos" (filme, OVA, especial)')
    ap.add_argument("--duracao", type=int, default=24, help="minutos por episódio (padrão 24)")
    ap.add_argument("--continuacao", choices=sorted(sn.CONT))
    ap.add_argument("--texto-continuacao", dest="texto_cont")
    ap.add_argument("--sinopse")
    ap.add_argument("--personagem", action="append", help='"Nome|Papel"')
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--sem-atualizar", action="store_true")
    return ap.parse_args()


def _normalizar(d):
    """Valida e limpa os dados vindos do site ou da linha de comando (levanta ValueError)."""
    um = lambda v: " ".join(str(v or "").split())  # uma linha so: impede quebra de linha no frontmatter
    out = dict(d)
    for k in ("titulo", "original", "estudio", "generos", "texto_cont"):
        out[k] = um(d.get(k)) or None
    try:
        out["ano"] = int(d.get("ano"))
        out["duracao"] = int(d.get("duracao") or 24)
        out["temporadas"] = [(int(t[0]), int(t[1])) for t in (d.get("temporadas") or [])]
        out["filmes"] = [(um(f[0]), um(f[1]), int(f[2]), int(f[3])) for f in (d.get("filmes") or [])]
    except (TypeError, ValueError, IndexError):
        raise ValueError("Confira os números: ano, duração, temporadas (EPISÓDIOS:ANO) e filmes (Título|Tipo|Ano|minutos).")
    if not 1900 <= out["ano"] <= 2100:
        raise ValueError("Ano de lançamento inválido.")
    if not 1 <= out["duracao"] <= 300:
        raise ValueError("Duração por episódio inválida (1 a 300 min).")
    if any(e < 1 or not 1900 <= a <= 2100 for e, a in out["temporadas"]):
        raise ValueError("Cada temporada precisa de EPISÓDIOS:ANO com valores válidos (ex.: 12:2023).")
    if not out["temporadas"] and not out["filmes"]:
        raise ValueError("Informe ao menos uma temporada (EPISÓDIOS:ANO) ou um filme.")
    pers = []
    for p in d.get("personagens") or []:
        n, r = (p.split("|", 1) + [""])[:2] if isinstance(p, str) else (list(p) + [""])[:2]
        n, r = um(n).replace("|", "/"), um(r).replace("|", "/")
        if n:
            pers.append((n, r))
    out["personagens"] = pers
    out["sinopse"] = str(d.get("sinopse") or "").strip() or None
    out["estudio"] = out["estudio"] or ""
    out["generos"] = out["generos"] or ""
    return out


def criar(base, d, atualizar=True):
    """Cria as quatro notas de uma obra nova em base/Biblioteca. Devolve a pasta criada.

    d: pasta, titulo, original, ano, estudio, generos (str), status, temporadas
    [(eps, ano)], filmes [(titulo, tipo, ano, min)], duracao, continuacao,
    texto_cont, sinopse, personagens [(nome, papel)].
    Levanta ValueError com mensagem pronta para o usuario.
    """
    d = _normalizar(d)
    pasta = (d.get("pasta") or "").strip()
    if not re.fullmatch(r"(\d+_)?[A-Za-z0-9]+(_[A-Za-z0-9]+)*", pasta):
        raise ValueError("Nome de pasta inválido. Use PascalCase_Com_Underscore, sem acentos nem espaços.")
    destino = base / "Biblioteca" / pasta
    if destino.exists():
        raise ValueError(f"Já existe {pasta}. Nada foi criado.")
    if d.get("status") not in sn.LABEL:
        raise ValueError(f"Status inválido: {d.get('status')}")
    if d.get("continuacao") not in sn.CONT:
        raise ValueError(f"Continuação inválida: {d.get('continuacao')}")
    if not d.get("titulo"):
        raise ValueError("Título é obrigatório.")

    notas = montar({"pasta": pasta, "titulo": d["titulo"], "original": d.get("original"),
                    "ano": d["ano"], "estudio": d.get("estudio", ""), "generos": d.get("generos", ""),
                    "status": d["status"], "temporadas": d.get("temporadas") or [],
                    "filmes": d.get("filmes") or [], "duracao": d.get("duracao") or 24,
                    "continuacao": d["continuacao"],
                    "cont_informada": d["continuacao"] != "sem_confirmacao",
                    "texto_cont": d.get("texto_cont"), "sinopse": d.get("sinopse"),
                    "personagens": d.get("personagens") or []})
    destino.mkdir(parents=True)
    for n, texto in notas.items():
        (destino / f"{pasta}_{n}.md").write_text(texto, encoding="utf-8")
    (destino / "Imagens_e_Referencias").mkdir()

    if atualizar:
        script = base / "atualizar_estatisticas.py"
        if script.exists():
            subprocess.run([sys.executable, str(script)], capture_output=True, check=False)
        try:
            import importlib.util
            alvo = AQUI / "sincronizar.py"
            if alvo.is_file():
                esp = importlib.util.spec_from_file_location("sincronizar_hub", alvo)
                mod = importlib.util.module_from_spec(esp)
                esp.loader.exec_module(mod)
                mod.gerar(base)
            else:
                import sincronizar
                sincronizar.gerar(base)
        except Exception as e:
            print(f"aviso: nao consegui regerar o data/animes.js ({e}). Rode sincronizar.py gerar.")
    return destino


def main():
    a = ler_argumentos()
    pasta = a.pasta or perguntar("Nome da pasta (PascalCase_Com_Underscore)")
    if not re.fullmatch(r"(\d+_)?[A-Za-z0-9]+(_[A-Za-z0-9]+)*", pasta or ""):
        sys.exit("Nome de pasta inválido. Use PascalCase_Com_Underscore, sem acentos nem espaços.")
    destino = BASE / "Biblioteca" / pasta
    if destino.exists():
        sys.exit(f"Já existe {destino}. Nada foi criado.")
    titulo = a.titulo or perguntar("Título (nome usado no vault)")
    ano = a.ano or int(perguntar("Ano de lançamento"))
    estudio = a.estudio or perguntar("Estúdio")
    generos = a.generos or perguntar("Gêneros separados por vírgula")
    status = a.status or perguntar(f"Status ({', '.join(sorted(sn.LABEL))})", "quero_assistir")
    if status not in sn.LABEL:
        sys.exit(f"Status inválido: {status}")
    temporadas = a.temporada
    if temporadas is None and not a.filme:
        temporadas = perguntar("Temporadas como EPISODIOS:ANO separadas por vírgula (ex.: 12:2023,12:2025)").split(",")
    try:
        temporadas = [(int(t.split(":")[0]), int(t.split(":")[1])) for t in (temporadas or []) if t.strip()]
        filmes = [(f.split("|")[0], f.split("|")[1], int(f.split("|")[2]), int(f.split("|")[3])) for f in (a.filme or [])]
    except (ValueError, IndexError):
        sys.exit("Formato inválido em --temporada (EPISODIOS:ANO) ou --filme (Título|Tipo|Ano|minutos).")
    continuacao = a.continuacao or perguntar(f"Continuação ({', '.join(sorted(sn.CONT))}; Enter = sem_confirmacao)", "sem_confirmacao")
    if continuacao not in sn.CONT:
        sys.exit(f"Continuação inválida: {continuacao}")
    personagens = [tuple(p.split("|", 1)) if "|" in p else (p, "") for p in (a.personagem or [])]

    if a.simular:
        print(f"[simular] criaria {destino} com:")
        for n in ("Visao_Geral", "Temporadas", "Personagens", "Experiencia"):
            print(f"  {pasta}_{n}.md")
        return
    try:
        criar(BASE, {"pasta": pasta, "titulo": titulo, "original": a.original, "ano": ano,
                     "estudio": estudio, "generos": generos, "status": status,
                     "temporadas": temporadas, "filmes": filmes, "duracao": a.duracao,
                     "continuacao": continuacao, "texto_cont": a.texto_cont,
                     "sinopse": a.sinopse, "personagens": personagens},
              atualizar=not a.sem_atualizar)
    except ValueError as e:
        sys.exit(str(e))
    print(f"Criado: {destino}")
    print("\nFalta preencher à mão: sinopse, observações, texto da continuação e favoritos (se houver).")


if __name__ == "__main__":
    main()
