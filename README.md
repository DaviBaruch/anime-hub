# Anime Hub

Dashboard visual de uma biblioteca de animes mantida em um vault do Obsidian.
Site em HTML, CSS e JavaScript puros — sem build, sem dependências, sem framework.
Um servidor local em Python (só biblioteca padrão) grava o progresso direto no
frontmatter das notas, e o vault continua sendo a fonte da verdade.

## Estrutura

```
Anime_Hub/
├── index.html                  site completo (KPIs, cards, modal, fila, atividade)
├── data/animes.js              dados das obras (gerado a partir do vault)
├── data/capas/                 capas normalizadas em JPEG 600px
├── icones/                     Anime_Hub.ico e imagens de origem
├── servir.py                   modo ao vivo: serve o site e grava no vault
├── sincronizar.py              vault ⇄ site (gerar, aplicar, gravar_ordem)
├── novo_anime.py               cria as quatro notas de uma obra nova
├── Abrir_Anime_Hub.bat         lançador do modo ao vivo
├── Abrir_Anime_Hub.vbs         abre o .bat sem janela preta
├── Encerrar_Anime_Hub.bat      encerra o servidor
├── Anime Hub.lnk               atalho com ícone (abre o site)
├── Encerrar Anime Hub.lnk      atalho com ícone (encerra o servidor)
└── README.md
```

Fora desta pasta, na raiz de `Entretenimento/Animes/`: `atualizar_estatisticas.py`
(recalcula os blocos do dashboard, das estatísticas e a atividade de cada obra),
`sincronizar_notas.py`, `verificar_animes.py` e `Verificar_Animes.bat`.

## Como usar

### Modo ao vivo (recomendado)

Duplo clique em **`Anime Hub.lnk`** (ou em `Abrir_Anime_Hub.bat`). O servidor sobe em
`http://127.0.0.1:8765` e o navegador abre o site. O rodapé mostra
*"Ao vivo: cada alteração é gravada no vault na hora"*.

Cada clique em −/+, mudança de status, nota ou data grava na hora no frontmatter da nota
e roda o `atualizar_estatisticas.py` em seguida.

Para parar, duplo clique em **`Encerrar Anime Hub.lnk`**.

### Modo estático

Abrir `index.html` direto no navegador (ou publicar no GitHub Pages). As marcações ficam
no `localStorage` do navegador e saem por **Exportar progresso** (botão oculto no modo ao
vivo), para aplicar depois:

```bash
python sincronizar.py aplicar progresso.json --animes "CAMINHO/Entretenimento/Animes"
```

## O que o site faz

| Recurso | Descrição |
|---|---|
| KPIs | Obras, concluídas, episódios vistos, tempo assistido, tempo restante e total da biblioteca |
| Cards | Capa real, inicial, status, ano, estúdio, episódios, tempo e barra de progresso |
| Modal | Hero com capa e título sobreposto, gêneros em chips, sinopse em destaque, ficha em cartões e barra lateral de progresso |
| Fila de maratona | Arrastar para reordenar; a ordem é gravada em `ordem` no frontmatter |
| Atividade | Painel lateral com episódios de hoje, total de 7 dias, barras por dia e últimas 8 atualizações |
| Temas | Noite (padrão), Claro, Floresta, Papel e Neon; a escolha fica em `localStorage` |
| Novo anime | Formulário que cria as quatro notas no vault (só no modo ao vivo) |
| Abrir no Obsidian | Botão no cabeçalho e quatro links no modal, via `obsidian://` |

## Temas

O seletor no cabeçalho troca entre **Noite** (padrão), **Claro**, **Floresta**, **Papel** e
**Neon**. A escolha fica em `localStorage` (`animehub.tema`) e vale para a próxima visita.

## Atualizar os dados do site

```bash
python sincronizar.py gerar --animes "CAMINHO/Entretenimento/Animes"
```

Lê as notas `*_Visao_Geral.md` e regrava `data/animes.js` com estúdio, gêneros, nota,
sinopse, duração, continuação, capa, episódios por temporada e datas. Também exporta
`window.VAULT` (nome do vault e caminho base) e `window.HISTORICO` (últimos 400 eventos
de episódios).

## Histórico de episódios

Cada mudança em `episodios_assistidos` grava uma linha em `Historico_Episodios.jsonl`,
ao lado do `atualizar_estatisticas.py`:

```json
{"momento": "2026-12-13T02:38:00", "pasta": "Tokyo_Ghoul", "de": 10, "para": 12, "delta": 2}
```

O `atualizar_estatisticas.py` consome esse arquivo e escreve três lugares:

- `## Atividade recente` no `00_Dashboard_Animes.md` — últimos 7 dias.
- `## Histórico de episódios` no `02_Estatisticas.md` — 30 dias, média por dia e as 25
  atualizações mais recentes.
- `## Atividade de episódios` em cada `*_Visao_Geral.md` — tabela por dia com faixa de
  episódios, delta líquido e horários. Delimitada por marcadores, então nunca duplica.

## Modo ao vivo (servidor)

```bash
python servir.py --animes "CAMINHO/Entretenimento/Animes"
```

Opções: `--porta` (padrão 8765) e `--sem-navegador`. Se a pasta do projeto ficar dentro de
`Entretenimento/Animes/`, o `--animes` pode ser omitido.

O servidor ouve só em `127.0.0.1`, aceita requisições apenas do próprio site e altera só
`episodios_assistidos`, `progresso`, `status`, `nota_pessoal`, `data_inicio` e
`data_conclusao`.

### Porta ocupada

Se a porta estiver com uma instância anterior do Anime Hub, o servidor pede que ela se
encerre e assume a porta. Se estiver com uma versão antiga (sem `/api/encerrar`) ou com
outro programa, ele cai para a próxima porta livre e avisa qual usou. `allow_reuse_address`
fica desligado para que dois processos nunca dividam a mesma porta em silêncio.

### Datas automáticas

- `data_inicio` na primeira marcação com episódios maior que zero.
- `data_conclusao` ao mudar para `concluido`.
- Reabrir a obra esvazia `data_conclusao`.
- Data digitada no site vence a automática; o formato é validado como `AAAA-MM-DD`.

## Adicionar uma obra nova

```bash
python novo_anime.py --pasta Frieren --titulo "Frieren: Beyond Journey's End" \
  --ano 2023 --estudio Madhouse --generos "Fantasia, Aventura, Drama" \
  --status quero_assistir --temporada 28:2023 --continuacao confirmada \
  --personagem "Frieren|Protagonista"
```

Sem flags ele pergunta o que faltar. Cria as quatro notas e a pasta `Imagens_e_Referencias`,
roda o `atualizar_estatisticas.py` e regera o `data/animes.js`. Use `--simular` para só ver o
que criaria e `--sem-atualizar` para não rodar os scripts. Recusa pasta existente.
Sinopse, observações e favoritos ficam como "A preencher" — nada é inventado.

## Capas

As capas ficam em `Biblioteca/<Pasta>/Imagens_e_Referencias/capa.jpg` e são copiadas para
`data/capas/<Pasta>.jpg` na geração. O padrão é JPEG, 600px de largura, qualidade 85,
progressivo — cerca de 70 KB por obra. No site cada `<img>` usa `loading="lazy"`, então a
abertura carrega só o HTML e os dados; as capas chegam conforme a rolagem.

## Segurança

- Ouve apenas em `127.0.0.1` — não fica exposto na rede.
- Aceita `POST` só com `Origin` do próprio site.
- Valida `status` contra a lista de nove valores, episódios entre 0 e o total da obra, e
  nota entre 0 e 10.
- Rejeita nome de pasta fora de `[A-Za-z0-9_]`, o que barra travessia de caminho.
- Grava com trava de thread, uma alteração por vez.

## Regras

- O vault é a fonte da verdade; o site só propõe alterações.
- Progresso e nota são sempre decisão do dono do vault.
- "Marcar concluído" fica a cargo do usuário, porque inclui filmes e especiais.

## Cuidados

- **Não editar o mesmo campo no Obsidian e no site ao mesmo tempo.** O site sobrescreve os
  seis campos com o que foi marcado nele.
- Se a gravação falhar, o aviso aparece no rodapé e a alteração continua salva no navegador.
- O `obsidian://` exige o Obsidian instalado e o vault registrado com o mesmo nome.
