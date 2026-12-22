# Formato da watch face — Smart Band 8 Active (172×320)

Documento do que foi descoberto por análise de amostras oficiais obtidas
do cache do próprio aparelho e por testes de instalação no aparelho real
(M2302B1, firmware 7.1.21). Nenhum arquivo oficial acompanha este
repositório; os valores abaixo são constantes de formato observadas.

## Dois formatos de arquivo

### Contêiner da loja (`af af af 02`)

Faces oficiais chegam num contêiner comprimido:

| Offset | Campo |
|---|---|
| 0 | magic `af af af 02` |
| 4 | `f4` = tamanho do blob bruto (u32 LE) |
| 8 | `f8` = checksum validado pelo firmware (u32 LE) |
| 12 | tamanho do payload comprimido (u32 LE) |
| 16 | `f16` = checksum ignorado pelo firmware (u32 LE) |
| 20 | zero |
| 24 | número de blocos (u16 LE) |
| 26 | tabela de blocos: `0x8000 \| tamanho` (u16 LE cada) |
| … | blocos LZO1X, cada um descomprime para até 4096 bytes do blob |

- Codec: **LZO1X padrão**, blocos independentes de 4096 bytes do blob.
  Recomprimir com `lzo1x_1_compress` reproduz os bytes originais.
- `f8` é validado: alterar 1 byte do conteúdo (ou zerar o `f8`) faz a
  pulseira recusar. `f16` zerado instala normalmente.
- A fórmula do `f8` das faces da loja não foi encontrada (não é CRC
  padrão nem o CRCNew32 abaixo) — e não é necessária para conteúdo
  próprio, graças ao formato V.

### Formato V — blob cru + CRCNew32 (o que funciona p/ conteúdo próprio)

```
arquivo = blob bruto (535.200 bytes) + CRCNew32(blob) em u32 LE
        = 535.204 bytes, sem contêiner, sem compressão
```

- **CRCNew32**: CRC refletido, init/xorout `0xFFFFFFFF`, com tabela
  customizada de 256 entradas usadas (arquivo
  `tools/facegen/crcnew32_table.txt`; implementação em `packer_v7.py`).
  Não é CRC IEEE/Castagnoli/Koopman — a tabela é própria do ecossistema
  de foto-faces deste hardware.
- O mesmo blob dentro do contêiner comprimido com CRCNew32 nos campos
  `f8`/`f16` (formato W) só foi aceito com o layout original; com
  conteúdo próprio foi recusado. **Use sempre o formato V.**

## O blob bruto

```
[0:1136]      manifest
[1136:…]      preview 122×224 RGB565 big-endian
[55792:…]     fundo 172×320 RGB565 big-endian
[165872:…]    arrays de imagens (dígitos, ícones, barras), contíguos
```

Manifest:

- `[0:20]` ID da face em ASCII; `[20]` tamanho do nome; nome em seguida.
- `[93:97]` comprimento do blob (usado no fluxo de foto-face).
- `[100:153]` bloco global (dimensões 172×320, flags e o bitmap de
  widgets em `[114:122]` — um bit por entrada habilitada; ligar todos os
  bits acorda fontes desconhecidas desenhando na tela, então faces
  finais mantêm o bitmap original/mínimo).
- Entradas a partir do offset 153, em slots de offset fixo:
  `x u16LE, y u16LE, w u16LE, h u8, cnt u8, cnt× offset u32BE do array, 0x00`.
  Não há campo de fonte: **a fonte do dado é implícita pelo slot**.

## Mapa de slots confirmados

| Slot | Dado |
|---|---|
| 153 / 192 / 205 | bateria (barra / % / dígitos) |
| 265 / 282 / 295 | data (mês / separador / dia — trocar x p/ dia/mês) |
| 372 | dia da semana (cnt 21 = 7 dias × 3 idiomas) |
| 385 | AM/PM |
| 398 / 411 | hora (dezena / unidade) |
| 437 / 450 | minuto (dezena / unidade) |
| 476 / 489 | segundos |
| 502 / 554 | passos |
| 583 | **não usar**: 1 dígito parcial de fonte não identificada |
| 623 / 636 | batimento |
| 671 / 723 | calorias |

## Limites confirmados por sondas

- **Clima**: ~30 offsets candidatos testados em 4 sondas, bitmap de
  widgets ligado, temperatura confirmada no widget — nenhum slot
  desenhou temperatura nem ícone de clima. Conclusão: neste firmware
  não há slot de clima para watch face.
- **Estresse/SpO2**: nenhum slot desenha o valor inteiro; o 583 mostra
  só um dígito parcial (ex.: "3%" / "9"). Removido das faces finais
  para não exibir número enganoso.
