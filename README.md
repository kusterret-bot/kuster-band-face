# Kuster Band Face

Watch faces personalizadas para a **Xiaomi Smart Band 8 Active** (172×320),
enviadas direto do celular por Bluetooth — sem EasyFace, sem Mi Create,
sem Notify e sem truque de cache.

> A Smart Band 8 Active não é suportada pelo EasyFace nem pelo Mi Create.
> Este projeto descobriu, por engenharia reversa de interoperabilidade e
> testes no aparelho real, um caminho que funciona: gerar a face no
> **formato V** e enviá-la com um aplicativo Android próprio que fala o
> protocolo BLE da pulseira.

![Interface do aplicativo](previews/preview-interface-limpa.png)
![Watch faces](previews/preview-novas-cores-todas.png)

## O que tem aqui

- `app/` — aplicativo Android (Kotlin, sem dependências externas).
  Tela única: conectar na pulseira, escolher uma das 12 faces e enviar.
  Também importa um arquivo `.bin` gerado pelos scripts.
- `tools/facegen/` — geradores Python das faces (Pillow; um deles usa NumPy).
- `docs/FORMATO.md` — o formato do arquivo da watch face, como foi descoberto.
- `docs/PROTOCOLO-BLE.md` — o protocolo Bluetooth usado pelo aplicativo.
- `previews/` — imagens das faces e da interface.

Temperatura, estresse e demais dados de saúde continuam no aplicativo
original (Mi Fitness). Este aplicativo faz uma coisa só: enviar watch faces.

## Como conseguimos

1. **Amostras oficiais.** Faces oficiais baixadas pela pulseira ficam em
   cache no celular. Analisando duas delas, o contêiner `af af af 02` foi
   decodificado: cabeçalho + tabela de blocos, cada bloco é uma fatia de
   até 4096 bytes de um *blob* bruto comprimida com **LZO1X** padrão.
2. **O blob.** Descomprimido, ele é um *manifest* de 1136 bytes seguido de
   imagens cruas **RGB565 big-endian**: preview, fundo 172×320 e arrays de
   dígitos/ícones. Cada entrada do manifest aponta para um *slot* de offset
   fixo — a fonte do dado (hora, passos, batimento…) é implícita pelo slot.
3. **O bloqueio.** Modificar qualquer byte de uma face oficial fazia a
   pulseira recusar a instalação. Testes de bissecção no aparelho real
   mostraram que um campo do cabeçalho (`f8`) é validado e outro (`f16`)
   é ignorado. Milhões de hipóteses de checksum padrão não casaram.
4. **A virada.** Estudando como o ecossistema gera *foto-faces* localmente,
   apareceu um checksum próprio, o **CRCNew32** (CRC refletido com tabela
   customizada), e uma regra importante: quando o blob é grande, o arquivo
   enviado é **o blob cru com o CRCNew32 anexado no final** — sem contêiner.
5. **Formato V.** Aplicando essa regra ao nosso conteúdo próprio
   (blob de 535.200 bytes + 4 bytes de CRCNew32 = 535.204 bytes), a
   pulseira aceitou, instalou e ativou a face. O mesmo conteúdo dentro do
   contêiner comprimido (formato W) foi recusado. **Conteúdo próprio vai
   sempre no formato V.**
6. **Aplicativo próprio.** Como nenhum aplicativo de terceiros enviava esse
   formato para este modelo, escrevemos um: BLE cifrado, autenticação com a
   chave do próprio aparelho do usuário, upload em partes e ativação —
   tudo implementado do zero a partir do comportamento observado e de
   referências públicas do protocolo (ver `docs/PROTOCOLO-BLE.md`).

Detalhes, mapa de slots e limites conhecidos: [`docs/FORMATO.md`](docs/FORMATO.md).

## O que a face consegue mostrar

Dados dinâmicos confirmados no aparelho real: hora, minutos, segundos,
data (dia/mês), dia da semana, passos, batimento, calorias e bateria.

Limites descobertos com sondas no aparelho:

- **Sem clima na face.** Quatro sondas cobrindo cerca de 30 offsets
  candidatos, com o dado de clima confirmado no widget da pulseira,
  não encontraram nenhum slot que desenhe temperatura ou ícone de clima.
  Neste firmware, clima só existe no widget (sincronizado pelo Mi Fitness).
- **Estresse/SpO2 não têm slot utilizável.** O candidato mais próximo
  (offset 583) desenha um único dígito parcial — mostrar isso como
  estresse ou SpO2 seria um número enganoso, então ele foi removido de
  todas as faces finais.

## Uso

1. Instale o aplicativo (compile a partir de `app/`; ver abaixo).
2. Conecte na pulseira. A autenticação usa a chave do seu próprio
   aparelho, digitada ou importada **dentro do aplicativo** e guardada
   cifrada só no seu celular. Nunca compartilhe essa chave.
3. Antes de enviar uma face, ative outra face na pulseira e remova a
   face de mesmo ID, se existir.
4. Escolha a face e toque em **Enviar para a pulseira**.

## Compilação

O aplicativo é Kotlin + Views, sem dependências externas
(`minSdk 26`, `targetSdk 35`, pacote `com.kustergames.bandface`).
Ele foi compilado manualmente com as ferramentas oficiais do Android SDK
(`aapt2`, `kotlinc`, `d8`, `zipalign`, `apksigner`); qualquer ambiente
Android padrão com esses componentes reproduz o APK a partir de `app/`.

As faces são geradas pelos scripts em `tools/facegen/` (Python 3 + Pillow).
Os arquivos `.bin` já gerados acompanham o aplicativo em
`app/app/src/main/assets/`.

## Avisos

- Projeto pessoal, de interoperabilidade, testado em uma Smart Band 8
  Active (modelo M2302B1, firmware 7.1.21). Outros modelos/firmwares
  podem se comportar diferente.
- Não instale firmware ou face de outro modelo na pulseira.
- Se algo travar, aplique uma face oficial pelo Mi Fitness e reinicie a
  pulseira. Reset de fábrica é último recurso.
- Este repositório não contém arquivos oficiais da Xiaomi, nem código ou
  material extraído de aplicativos de terceiros: só código e arte
  próprios, constantes de formato observadas e documentação do que foi
  descoberto. Xiaomi, Mi Fitness e Smart Band são marcas de seus donos;
  este projeto não é afiliado a eles.

## Créditos

**Everson Kuster e Muse** — ideia, testes no aparelho real e direção
do projeto: Everson Kuster. Descoberta do formato, geradores e
aplicativo desenvolvidos em parceria com a Muse.
