# Como o Bassist foi feito

[English](README.md)

As anotações, os programas de medição e os gráficos por trás do bloco **Bassist**: entra violão ou guitarra, sai uma nota de baixo uma oitava abaixo. O bloco em si está em [`tools/suboct/block`](../../tools/suboct/block) e [`tools/patch_bass.py`](../../tools/patch_bass.py).

| Pasta | O que tem |
|---|---|
| [`SOURCES.md`](SOURCES.md) | Todas as gravações usadas, com página, autores e licença |
| [`notes/FINDINGS.md`](notes/FINDINGS.md) | Por que as primeiras versões não soavam como baixo, com medidas, e o que foi tentado (em inglês) |
| [`prototype/`](prototype) | O bloco como modelo em Python, da primeira à sexta versão, e as medidas. Comece por `BLOCK.md`, `CHAIN.md` e `METRICS.txt` |
| [`prototype/learn/`](prototype/learn) | As regras que escolhem a nota, testadas contra as notas escritas do GuitarSet |
| [`voices/`](voices) | Como os cinco timbres foram ajustados a gravações de baixos reais |
| [`follower/`](follower) | Batidas rápidas, notas erradas e atraso, uma causa por vez |
| [`compare/`](compare) | A comparação com os blocos originais de oitava e pitch, e o vídeo |
| [`graphs/`](graphs) | Cada timbre ao lado do baixo real |

## Antes de usar

- **Isto é a oficina, não um produto.** Os programas estão como foram usados e não foram rodados de novo a partir daqui. `PATH_TO` marca uma pasta a preencher.
- **Nenhum som está guardado aqui**, só onde buscar. Os números vêm dessas gravações e de um HX Stomp, não de toda guitarra.
- **Não há firmware nem código da Line 6 aqui.** Os blocos originais foram medidos por fora: som que entra, som que sai.
- As anotações são do dia em que foram escritas. Onde diferem do bloco, vale o bloco.
- Um timbre é uma tabela de números ajustada a gravações. Nenhum contém uma amostra.
