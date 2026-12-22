# Protocolo BLE usado pelo aplicativo

Implementação própria, escrita a partir do comportamento observado no
aparelho real e de referências públicas do protocolo (projeto
Gadgetbridge, leitura de documentação/código como referência de
interoperabilidade; nenhum código copiado).

## Transporte

- Serviço `fe95`; características:
  - `0051` comando-leitura, `0052` comando-escrita,
    `0053` atividade, `0055` upload.
  - Propriedades `writeNoResponse + notify`: a escrita correta é
    `WRITE_TYPE_NO_RESPONSE` (escrita com resposta retorna erro).
- MTU negociado no aparelho de teste: 247 (payload útil de 244 bytes).
- Enquadramento por característica: comando único com ACK; mensagens
  grandes em pedaços numerados com ACK inicial, ACK final e NACK com
  reenvio dos pedaços faltantes.

## Autenticação (protobuf tipo 1)

- Subtipo 26: o celular envia um nonce; a pulseira responde com nonce
  próprio + HMAC.
- Derivação estilo HKDF com info `miwear-auth` gera chaves de
  cifra/decifra e nonces a partir da chave de autenticação do aparelho
  (16 bytes, fornecida pelo próprio usuário dentro do aplicativo e
  guardada cifrada via AndroidKeyStore — nunca sai do celular).
- Subtipo 27: confirmação com HMAC + dados do aparelho cifrados em
  AES-CCM (MAC de 4 bytes). Protobuf wire-format e AES-CCM foram
  escritos do zero neste projeto (`Proto.kt`, `Crypto.kt`).
- Respostas da pulseira: payload inteiro cifrado com contador 0;
  quem incrementa o contador é o sentido celular → pulseira.

## Instalação da face (protobuf tipo 4 + upload tipo 22)

1. Tipo 4 / subtipo 4: ID longo da face + tamanho.
   Status 0 = pronto para enviar; 2 = já instalada
   (campo de status ausente também significa 0).
2. Tipo 22 / subtipo 0: pedido de upload (tipo 16, MD5, tamanho).
   A resposta traz `chunkSize` (4096 no aparelho de teste) e ponto de
   retomada.
3. Partes numeradas na característica de upload:
   `[0][16][MD5][tamanho][bytes][CRC32]`.
4. Tipo 4 / subtipo 1: ativar a face pelo ID longo.
   O ACK confirma só o comando, não a instalação.
5. Tipo 4 / subtipo 0: listar faces — **a lista pós-upload é a verdade**
   sobre instalação/ativação. A notificação tipo 4 / subtipo 5 com
   código 3 chega tanto em sucesso quanto em recusa; sozinha não decide.

Dica prática: antes de enviar uma face com ID já presente, ative outra
face e remova a de mesmo ID — entradas duplicadas confundem a leitura
de status.
