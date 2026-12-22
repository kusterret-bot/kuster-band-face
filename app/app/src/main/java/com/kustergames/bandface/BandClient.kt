package com.kustergames.bandface

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothProfile
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.UUID
import java.util.concurrent.ConcurrentLinkedQueue
import java.util.zip.CRC32

/**
 * Cliente BLE para Xiaomi Smart Band 8 Active (protocolo "BLE v1" cifrado).
 * Referência pública: Gadgetbridge (XiaomiBleProtocolV1, XiaomiCharacteristicV1,
 * XiaomiAuthService, XiaomiWatchfaceService, XiaomiDataUploadService).
 * Implementação própria, sem copiar código: mesmos UUIDs, enquadramento e fluxo.
 */
class BandClient(
    private val context: Context,
    private val log: (String) -> Unit,
    private val onState: (String) -> Unit,
    private val onProgress: (Int) -> Unit
) {
    companion object {
        val SERVICE: UUID = UUID.fromString("0000fe95-0000-1000-8000-00805f9b34fb")
        val CHAR_CMD_READ: UUID = UUID.fromString("00000051-0000-1000-8000-00805f9b34fb")
        val CHAR_CMD_WRITE: UUID = UUID.fromString("00000052-0000-1000-8000-00805f9b34fb")
        val CHAR_ACTIVITY: UUID = UUID.fromString("00000053-0000-1000-8000-00805f9b34fb")
        val CHAR_UPLOAD: UUID = UUID.fromString("00000055-0000-1000-8000-00805f9b34fb")
        val CCCD: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
        // v0.7: ID proprio. Ate a v0.6 reutilizavamos o ID da Complex
        // oficial; o upload completava mas a face nao aparecia/ativava
        // (colisao com a face de loja ja instalada, 269210008).
        const val FACE_ID_PADRAO = "00150201130080009901"
        // ID da face oficial "Complex Multifunctional" (teste de diagnóstico v0.8:
        // arquivo original byte a byte, para isolar transporte vs. conteúdo).
        const val FACE_ID_ORIGINAL = "00150201130080000200"
        const val FACE_ID_TETRIS = "00150201130270000200"
    }

    private val main = Handler(Looper.getMainLooper())
    private var gatt: BluetoothGatt? = null
    private var mtu = 247

    // Máquina de estados da conexão (v0.2: timeouts + retries + log de cada etapa).
    // Lição do teste v0.1 no S22: requestMtu() seguido de discoverServices()
    // 300 ms depois fez a descoberta sumir sem callback (operação GATT
    // pendente no stack Samsung). Agora: descobrir primeiro, MTU depois,
    // sempre conferindo o retorno booleano e com timeout/retry por etapa.
    @Volatile private var connected = false
    @Volatile private var servicesDiscovered = false
    @Volatile private var mtuStepDone = false
    private var discoveryAttempts = 0
    private var connectTimeout: Runnable? = null
    private var discoveryTimeout: Runnable? = null
    private var mtuTimeout: Runnable? = null
    private var notifyTimeout: Runnable? = null
    private var handshakeTimeout: Runnable? = null
    private var pendingNotify: List<BluetoothGattCharacteristic> = emptyList()
    private var pendingNotifyIdx = 0
    private var notifyDone: (() -> Unit)? = null

    private fun schedule(slot: (Runnable?) -> Unit, delayMs: Long, action: () -> Unit): Runnable {
        val r = Runnable { action() }
        slot(r)
        main.postDelayed(r, delayMs)
        return r
    }
    private fun cancel(r: Runnable?) { r?.let { main.removeCallbacks(it) } }
    private fun cancelConnectionTimers() {
        cancel(connectTimeout); cancel(discoveryTimeout); cancel(mtuTimeout)
        cancel(notifyTimeout); cancel(handshakeTimeout)
    }

    // Sessão cifrada
    @Volatile var authenticated = false; private set
    private var secretKey = ByteArray(16)
    private var phoneNonce = ByteArray(16)
    private var encryptionKey = ByteArray(16)
    private var decryptionKey = ByteArray(16)
    private var encryptionNonce = ByteArray(4)
    private var decryptionNonce = ByteArray(4)

    // Upload pendente
    private var pendingFaceId: String? = null
    private var pendingFaceBytes: ByteArray? = null
    private var uploadChunkSize = 2048
    // Resultado da instalação (v0.9): a verdade é a lista pós-upload, não o
    // código do 4/5 — no teste v0.8 o original instalou/ativou COM código 3.
    // Só avaliar a lista que chegar DEPOIS do 4/5 (a lista agendada a +4s do
    // fim do upload pode vir antes de a pulseira terminar de gravar).
    private var awaitingListAfterResult = false
    private var lastInstallResultCode: Long? = null

    // v0.28 limpa: só watch faces. Saúde/clima/WhatsApp removidos
    // (ficam no Mi Fitness); comandos desses tipos só são registrados.
    var onAuthenticated: (() -> Unit)? = null

    private val cmdReadCh = Channel("cmdRead", incrementNonce = true, isRx = true)
    private val cmdWriteCh = Channel("cmdWrite", incrementNonce = true, isRx = false)
    private val uploadCh = Channel("upload", incrementNonce = false, isRx = false)
    private val channels = listOf(cmdReadCh, cmdWriteCh, uploadCh)

    // Fila serial de escritas GATT (v0.3: retry real + token anti-timeout-velho).
    // Lição do teste v0.2: escrita recusada localmente era DESCARTADA (o item
    // já tinha saído da fila) e o timeout de segurança de uma escrita podia
    // liberar a fila no meio da escrita seguinte.
    private data class GattWrite(val ch: BluetoothGattCharacteristic, val value: ByteArray, var attempts: Int = 0)
    private val writeQueue = java.util.ArrayDeque<GattWrite>()
    @Volatile private var writeInFlight = false
    @Volatile private var writeToken = 0

    @SuppressLint("MissingPermission")
    fun connect(device: BluetoothDevice, authKeyHex: String) {
        val clean = authKeyHex.trim().removePrefix("0x").removePrefix("0X").replace(" ", "").replace(":", "")
        val hexOk = clean.all { it in '0'..'9' || it in 'a'..'f' || it in 'A'..'F' }
        // Diagnóstico seguro: só formato/comprimento, nunca o conteúdo da chave.
        log("Chave carregada: ${clean.length} caracteres após limpeza, hexadecimal válido=$hexOk (esperado: 32 caracteres = 16 bytes).")
        require(clean.length == 32 && hexOk) {
            "Formato de chave inválido: precisa ter 32 caracteres hexadecimais (16 bytes). Confira se copiou a chave inteira."
        }
        secretKey = ByteArray(16) { clean.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
        authenticated = false
        connected = false
        servicesDiscovered = false
        mtuStepDone = false
        discoveryAttempts = 0
        mtu = 247
        cancelConnectionTimers()
        channels.forEach { it.reset() }
        synchronized(writeQueue) { writeQueue.clear() }; writeInFlight = false; writeToken++
        try { gatt?.disconnect() } catch (_: Exception) {}
        try { gatt?.close() } catch (_: Exception) {}
        onState("Conectando em ${device.name ?: "pulseira"}…")
        log("Conectando (endereço omitido do log por privacidade: ${device.address.take(8)}…) bondState=${device.bondState} (10=sem pareamento, 12=pareado)")
        // Handler explícito: callbacks GATT na thread principal, sem surpresa de ordem.
        gatt = device.connectGatt(context, false, callback, BluetoothDevice.TRANSPORT_LE, BluetoothDevice.PHY_LE_1M_MASK, main)
        schedule({ connectTimeout = it }, 20000) {
            if (!connected) {
                log("TIMEOUT: conexão não completou em 20s.")
                onState("Não conectou em 20s. Pulseira perto? Feche o Mi Fitness e tente de novo.")
                disconnect()
            }
        }
    }

    @SuppressLint("MissingPermission")
    fun disconnect() {
        log("Desconectando.")
        cancelConnectionTimers()
        connected = false
        servicesDiscovered = false
        try { gatt?.disconnect() } catch (_: Exception) {}
        try { gatt?.close() } catch (_: Exception) {}
        gatt = null
        authenticated = false
        onState("Desconectado.")
    }

    val isConnected: Boolean get() = gatt != null

    // ---------- GATT ----------
    private val callback = object : BluetoothGattCallback() {
        @SuppressLint("MissingPermission")
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            log("Estado da conexão: status=$status novoEstado=$newState (2=conectado, 0=desconectado)")
            if (newState == BluetoothProfile.STATE_CONNECTED) {
                connected = true
                cancel(connectTimeout)
                onState("Conectado. Descobrindo serviços…")
                // v0.2: NÃO pedir MTU antes da descoberta (foi o que travou a
                // v0.1 no S22). Pequena espera p/ o stack assentar e descobre.
                main.postDelayed({ attemptDiscoverServices(g) }, 600)
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                val wasConnected = connected
                connected = false
                servicesDiscovered = false
                        authenticated = false
                cancelConnectionTimers()
                log("Desconectado (status=$status${if (status == 133) " = erro genérico GATT, comum com outro app segurando a conexão" else ""}).")
                onState(if (wasConnected) "Desconectado da pulseira." else "Não conseguiu conectar (status=$status). Feche o Mi Fitness e tente de novo.")
                try { g.close() } catch (_: Exception) {}
                if (gatt === g) gatt = null
            }
        }

        override fun onMtuChanged(g: BluetoothGatt, newMtu: Int, status: Int) {
            if (status == BluetoothGatt.GATT_SUCCESS && newMtu >= 23) mtu = newMtu
            log("MTU=$newMtu (status=$status) — payload útil por escrita: ${maxOf(20, mtu - 3)} bytes")
            proceedAfterMtu(g)
        }

        @SuppressLint("MissingPermission")
        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            cancel(discoveryTimeout)
            log("onServicesDiscovered: status=$status")
            if (status != BluetoothGatt.GATT_SUCCESS) {
                log("Descoberta falhou (status=$status). Tentando de novo…")
                main.postDelayed({ attemptDiscoverServices(g) }, 800)
                return
            }
            servicesDiscovered = true
            // Diagnóstico completo: todos os serviços e características.
            for (s in g.services) {
                val chars = s.characteristics.joinToString(", ") {
                    "${it.uuid.toString().substring(4, 8)}(props=0x${it.properties.toString(16)})"
                }
                log("  serviço ${s.uuid} → [$chars]")
            }
            val svc = g.getService(SERVICE)
            if (svc == null) {
                onState("Serviço Xiaomi (fe95) não encontrado. É a 8 Active mesmo? Veja o diagnóstico.")
                log("ERRO: serviço fe95 ausente na lista acima.")
                return
            }
            cmdReadCh.attach(svc.getCharacteristic(CHAR_CMD_READ))
            cmdWriteCh.attach(svc.getCharacteristic(CHAR_CMD_WRITE))
            uploadCh.attach(svc.getCharacteristic(CHAR_UPLOAD))
            log("Características Xiaomi: leitura(0051)=${cmdReadCh.charac != null} escrita(0052)=${cmdWriteCh.charac != null} upload(0055)=${uploadCh.charac != null}")
            // v0.3: propriedades reais decodificadas (conclusivo p/ write type).
            for ((nome, c) in listOf("0051" to cmdReadCh.charac, "0052" to cmdWriteCh.charac,
                    "0053" to svc.getCharacteristic(CHAR_ACTIVITY), "0055" to uploadCh.charac)) {
                if (c != null) log("  char $nome props=0x${c.properties.toString(16)} [${describeProps(c.properties)}] writeTypePadrao=${c.writeType} (1=sem resposta, 2=com resposta) tipoEscolhido=${chooseWriteType(c)}")
            }
            if (cmdReadCh.charac == null || cmdWriteCh.charac == null || uploadCh.charac == null) {
                onState("Características Xiaomi incompletas. Veja o diagnóstico.")
                return
            }
            // Só agora o MTU; se o callback não vier em 2,5s, segue com o atual.
            onState("Serviços encontrados. Ajustando MTU…")
            val requested = try { g.requestMtu(512) } catch (e: Exception) { log("requestMtu lançou ${e.message}"); false }
            log("requestMtu(512) aceito localmente: $requested")
            if (!requested) {
                proceedAfterMtu(g)
            } else {
                schedule({ mtuTimeout = it }, 2500) {
                    log("MTU: callback não veio em 2,5s; seguindo com MTU=$mtu.")
                    proceedAfterMtu(g)
                }
            }
        }

        override fun onDescriptorWrite(g: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) {
            log("Descritor CCCD de ${descriptor.characteristic.uuid.toString().substring(4, 8)}: status=$status")
            cancel(notifyTimeout)
            enableNextNotification(g)
        }

        override fun onCharacteristicWrite(g: BluetoothGatt, ch: BluetoothGattCharacteristic, status: Int) {
            writeInFlight = false
            if (status != BluetoothGatt.GATT_SUCCESS)
                log("Escrita GATT falhou: status=$status${if (status == 3) " (WRITE_NOT_PERMITTED: write type não aceito pela característica)" else ""} char=${ch.uuid.toString().substring(4, 8)} props=0x${ch.properties.toString(16)} [${describeProps(ch.properties)}]")
            pumpWriteQueue()
        }

        override fun onCharacteristicChanged(g: BluetoothGatt, ch: BluetoothGattCharacteristic, value: ByteArray) {
            routeNotification(ch.uuid, value)
        }

        @Deprecated("API antiga")
        override fun onCharacteristicChanged(g: BluetoothGatt, ch: BluetoothGattCharacteristic) {
            @Suppress("DEPRECATION") val v = ch.value ?: return
            routeNotification(ch.uuid, v)
        }
    }

    @SuppressLint("MissingPermission")
    private fun attemptDiscoverServices(g: BluetoothGatt) {
        if (!connected || servicesDiscovered) return
        discoveryAttempts++
        val started = try { g.discoverServices() } catch (e: Exception) {
            log("discoverServices lançou ${e.message}"); false
        }
        log("discoverServices() tentativa $discoveryAttempts/3 aceita localmente: $started")
        cancel(discoveryTimeout)
        schedule({ discoveryTimeout = it }, 6000) {
            if (!servicesDiscovered && connected) {
                if (discoveryAttempts < 3) {
                    log("TIMEOUT: descoberta sem callback em 6s. Repetindo…")
                    attemptDiscoverServices(g)
                } else {
                    log("TIMEOUT: descoberta falhou 3 vezes.")
                    onState("A pulseira conectou mas não respondeu à descoberta de serviços. Feche o Mi Fitness/Notify, desligue e ligue o Bluetooth e tente de novo.")
                }
            }
        }
    }

    private fun proceedAfterMtu(g: BluetoothGatt) {
        if (mtuStepDone || !connected) return
        mtuStepDone = true
        cancel(mtuTimeout)
        val svc = g.getService(SERVICE) ?: return
        val activity = svc.getCharacteristic(CHAR_ACTIVITY)
        // Ordem do Gadgetbridge p/ BLE v1: escrita, leitura, atividade, upload.
        pendingNotify = listOfNotNull(cmdWriteCh.charac, cmdReadCh.charac, activity, uploadCh.charac)
        pendingNotifyIdx = 0
        notifyDone = {
            log("Notificações ativadas. Iniciando autenticação…")
            onState("Autenticando com a pulseira…")
            startHandshake()
        }
        onState("Ativando notificações…")
        enableNextNotification(g)
    }

    @SuppressLint("MissingPermission")
    private fun enableNextNotification(g: BluetoothGatt) {
        if (!connected) return
        if (pendingNotifyIdx >= pendingNotify.size) {
            val done = notifyDone; notifyDone = null
            done?.invoke()
            return
        }
        val ch = pendingNotify[pendingNotifyIdx++]
        val short = ch.uuid.toString().substring(4, 8)
        val local = g.setCharacteristicNotification(ch, true)
        val desc = ch.getDescriptor(CCCD)
        if (desc == null) {
            log("Sem descritor CCCD em $short (local=$local); seguindo.")
            enableNextNotification(g)
            return
        }
        val started = if (Build.VERSION.SDK_INT >= 33) {
            g.writeDescriptor(desc, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) == 0
        } else {
            @Suppress("DEPRECATION") desc.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            @Suppress("DEPRECATION") g.writeDescriptor(desc)
        }
        log("Ativando notificação $short (local=$local, escrita aceita=$started)…")
        if (!started) {
            main.postDelayed({ enableNextNotification(g) }, 300)
            return
        }
        // Avança pelo onDescriptorWrite; timeout só como rede de segurança.
        cancel(notifyTimeout)
        schedule({ notifyTimeout = it }, 3000) {
            log("TIMEOUT: descritor de $short sem callback em 3s; seguindo.")
            enableNextNotification(g)
        }
    }

    private fun routeNotification(uuid: UUID, value: ByteArray) {
        when (uuid) {
            CHAR_CMD_READ -> cmdReadCh.onNotification(value)
            CHAR_CMD_WRITE -> cmdWriteCh.onNotification(value)
            CHAR_UPLOAD -> uploadCh.onNotification(value)
            CHAR_ACTIVITY -> log("Notificação de atividade (${value.size} bytes) ignorada.")
            else -> log("Notificação inesperada ${uuid.toString().substring(4, 8)} (${value.size} bytes).")
        }
    }

    private fun describeProps(props: Int): String {
        val names = mutableListOf<String>()
        if (props and BluetoothGattCharacteristic.PROPERTY_READ != 0) names.add("read")
        if (props and BluetoothGattCharacteristic.PROPERTY_WRITE != 0) names.add("write")
        if (props and BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE != 0) names.add("writeNoResponse")
        if (props and BluetoothGattCharacteristic.PROPERTY_NOTIFY != 0) names.add("notify")
        if (props and BluetoothGattCharacteristic.PROPERTY_INDICATE != 0) names.add("indicate")
        return if (names.isEmpty()) "nenhuma" else names.joinToString(",")
    }

    // v0.3: o Gadgetbridge escreve com characteristic.getWriteType() (o padrão
    // que o Android deriva das propriedades). Forçar WRITE_TYPE_DEFAULT numa
    // característica só-writeNoResponse gera GATT_WRITE_NOT_PERMITTED (status=3),
    // que foi exatamente o erro do teste v0.2 na 0052. Regra: se a
    // característica oferece writeNoResponse, usa sem resposta (é também o
    // padrão do Android quando ambas existem; onCharacteristicWrite ainda é
    // chamado, então a fila serial continua funcionando).
    private fun chooseWriteType(ch: BluetoothGattCharacteristic): Int =
        if (ch.properties and BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE != 0)
            BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        else
            BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT

    @SuppressLint("MissingPermission")
    private fun enqueueGattWrite(ch: BluetoothGattCharacteristic, value: ByteArray) {
        synchronized(writeQueue) { writeQueue.addLast(GattWrite(ch, value)) }
        pumpWriteQueue()
    }

    @SuppressLint("MissingPermission")
    private fun pumpWriteQueue() {
        if (writeInFlight) return
        val next = synchronized(writeQueue) { writeQueue.pollFirst() } ?: return
        val g = gatt ?: run { log("Escrita descartada: sem GATT."); return }
        if (next.value.size > maxOf(20, mtu - 3)) {
            log("ERRO: escrita de ${next.value.size} bytes maior que o payload útil ${maxOf(20, mtu - 3)} (MTU=$mtu) em ${next.ch.uuid.toString().substring(4, 8)} — enquadramento falhou, descartando.")
            main.postDelayed({ pumpWriteQueue() }, 50)
            return
        }
        writeInFlight = true
        val token = ++writeToken
        val writeType = chooseWriteType(next.ch)
        val result = try {
            if (Build.VERSION.SDK_INT >= 33) {
                g.writeCharacteristic(next.ch, next.value, writeType)
            } else {
                @Suppress("DEPRECATION") next.ch.value = next.value
                @Suppress("DEPRECATION") next.ch.writeType = writeType
                @Suppress("DEPRECATION") if (g.writeCharacteristic(next.ch)) 0 else -1
            }
        } catch (e: Exception) { log("writeCharacteristic lançou ${e.message}"); -2 }
        if (result != 0) {
            // Recusa local (ex.: stack ocupado com outra operação): reenfileira
            // na frente e tenta de novo — NÃO descarta (bug da v0.2).
            writeInFlight = false
            next.attempts++
            log("writeCharacteristic recusado localmente: codigo=$result char=${next.ch.uuid.toString().substring(4, 8)} bytes=${next.value.size} writeType=$writeType tentativa=${next.attempts}")
            if (next.attempts < 30) {
                synchronized(writeQueue) { writeQueue.addFirst(next) }
                main.postDelayed({ pumpWriteQueue() }, 200)
            } else {
                log("ERRO: escrita abandonada após 30 recusas locais.")
                onState("A escrita Bluetooth foi recusada repetidamente. Feche o Mi Fitness/Notify e tente de novo.")
            }
            return
        }
        // Segurança: se o callback DESTA escrita não vier, libera a fila.
        main.postDelayed({
            if (writeInFlight && writeToken == token) {
                log("TIMEOUT: onCharacteristicWrite não veio em 3s; liberando a fila.")
                writeInFlight = false; pumpWriteQueue()
            }
        }, 3000)
    }

    // ---------- Canal (enquadramento Xiaomi v1) ----------
    inner class Channel(val name: String, val incrementNonce: Boolean, val isRx: Boolean) {
        var charac: BluetoothGattCharacteristic? = null
        private var encryptedIndex = 1
        private var numChunks = 0
        private val received = HashMap<Int, ByteArray>()
        private var timeoutRunnable: Runnable? = null

        private val queue = ConcurrentLinkedQueue<Payload>()
        private var current: Payload? = null
        private var currentBytesToSend: ByteArray? = null
        private var waitingAck = false
        private var sendingChunked = false

        fun attach(c: BluetoothGattCharacteristic?) { charac = c }
        fun reset() {
            encryptedIndex = 1; numChunks = 0; received.clear(); queue.clear()
            current = null; currentBytesToSend = null; waitingAck = false; sendingChunked = false
        }

        fun write(label: String, bytes: ByteArray, onAck: ((Boolean) -> Unit)? = null) {
            queue.add(Payload(label, bytes, onAck))
            sendNext()
        }

        private fun maxWrite() = maxOf(20, mtu - 3)

        private fun sendNext() {
            if (waitingAck || sendingChunked) return
            val p = queue.poll() ?: return
            current = p
            val encrypt = authenticated
            var data = p.bytes
            if (encrypt) {
                val idx = if (incrementNonce) encryptedIndex else 0
                data = Crypto.ccmEncrypt(encryptionKey, Crypto.packetNonce(encryptionNonce, idx), data)
                if (incrementNonce) {
                    // prefixo com o índice usado no nonce (só no modo chunked; no single vai no cabeçalho)
                    currentBytesToSend = ByteBuffer.allocate(2 + data.size).order(ByteOrder.LITTLE_ENDIAN)
                        .putShort(encryptedIndex.toShort()).put(data).array()
                    encryptedIndex++
                } else {
                    currentBytesToSend = data
                }
            } else {
                currentBytesToSend = data
            }
            val toSend = currentBytesToSend!!
            val chunked = toSend.size + 4 > maxWrite()
            if (chunked) {
                sendingChunked = true
                val nChunks = Math.ceil(toSend.size / (maxWrite() - 2).toDouble()).toInt()
                log("[$name] enviando '${p.label}' em $nChunks pedaços (${toSend.size} bytes${if (encrypt) ", cifrado" else ""})")
                val buf = ByteBuffer.allocate(6).order(ByteOrder.LITTLE_ENDIAN)
                buf.putShort(0); buf.put(0); buf.put(if (encrypt) 1 else 0); buf.putShort(nChunks.toShort())
                rawWrite(buf.array())
            } else {
                // Single: [0][2][cifrado?1:2][índice u16 se cifrado][dados sem prefixo]
                val singleData = if (encrypt && incrementNonce) toSend.copyOfRange(2, toSend.size) else toSend
                val buf = ByteBuffer.allocate((if (encrypt) 6 else 4) + singleData.size).order(ByteOrder.LITTLE_ENDIAN)
                buf.putShort(0); buf.put(2); buf.put(if (encrypt) 1 else 2)
                if (encrypt) buf.putShort(if (incrementNonce) (encryptedIndex - 1).toShort() else 0)
                buf.put(singleData)
                waitingAck = true
                log("[$name] enviando '${p.label}' (${p.bytes.size} bytes${if (encrypt) ", cifrado" else ""})")
                rawWrite(buf.array())
            }
        }

        private fun rawWrite(value: ByteArray) {
            val ch = charac ?: run { log("[$name] característica ausente, escrita descartada."); return }
            enqueueGattWrite(ch, value)
        }

        private fun sendChunks() {
            val toSend = currentBytesToSend ?: return
            val partSize = maxWrite() - 2
            var i = 0
            while (i * partSize < toSend.size) {
                val start = i * partSize
                val end = minOf((i + 1) * partSize, toSend.size)
                val chunk = ByteArray(2 + end - start)
                chunk[0] = ((i + 1) and 0xFF).toByte()
                chunk[1] = (((i + 1) shr 8) and 0xFF).toByte()
                System.arraycopy(toSend, start, chunk, 2, end - start)
                rawWrite(chunk)
                i++
            }
        }

        fun onNotification(value: ByteArray) {
            if (value.size < 2) return
            val buf = ByteBuffer.wrap(value).order(ByteOrder.LITTLE_ENDIAN)
            val chunkId = buf.short.toInt() and 0xFFFF
            if (chunkId != 0) {
                // Pedaço de mensagem recebida
                if (chunkId > numChunks) { log("[$name] pedaço $chunkId fora do esperado ($numChunks), ignorado."); return }
                val bytes = ByteArray(buf.remaining()); buf.get(bytes)
                received[chunkId] = bytes
                scheduleMissingTimeout()
                if (received.size == numChunks) {
                    cancelMissingTimeout()
                    rawWrite(byteArrayOf(0, 0, 1, 0)) // chunk end ack
                    val payload = ByteArrayOutputStreamCompat().apply {
                        for (i in 1..numChunks) write(received[i] ?: ByteArray(0))
                    }.toByteArray()
                    numChunks = 0; received.clear()
                    deliver(payload)
                }
                return
            }
            if (value.size < 4) return
            val type = buf.get().toInt()
            when (type) {
                0 -> { // início de mensagem em pedaços
                    val enc = buf.get().toInt()
                    numChunks = buf.short.toInt() and 0xFFFF
                    received.clear()
                    log("[$name] recebendo mensagem em $numChunks pedaços (cifrado=$enc)")
                    rawWrite(byteArrayOf(0, 0, 1, 1)) // chunk start ack
                    scheduleMissingTimeout()
                }
                1 -> { // ack de chunked
                    val subtype = buf.get().toInt()
                    val rest = ByteArray(buf.remaining()); if (buf.hasRemaining()) buf.get(rest)
                    when (subtype) {
                        1 -> { log("[$name] pulseira pronta para os pedaços."); sendChunks() }
                        0 -> {
                            log("[$name] envio confirmado pela pulseira.")
                            val cb = current?.onAck
                            current = null; currentBytesToSend = null; sendingChunked = false
                            cb?.invoke(true)
                            sendNext()
                        }
                        2 -> {
                            log("[$name] pulseira recusou o envio (NACK).")
                            val cb = current?.onAck
                            current = null; currentBytesToSend = null; sendingChunked = false
                            cb?.invoke(false)
                            sendNext()
                        }
                        5 -> {
                            val missing = ArrayList<Int>()
                            var i = 0
                            while (i + 1 < rest.size) { missing.add((rest[i].toInt() and 0xFF) or ((rest[i + 1].toInt() and 0xFF) shl 8)); i += 2 }
                            log("[$name] pulseira pediu reenvio dos pedaços: $missing")
                            val toSend = currentBytesToSend
                            if (toSend != null) {
                                val partSize = maxWrite() - 2
                                for (idx in missing) {
                                    val start = (idx - 1) * partSize
                                    if (start >= toSend.size) continue
                                    val end = minOf(idx * partSize, toSend.size)
                                    val chunk = ByteArray(2 + end - start)
                                    chunk[0] = (idx and 0xFF).toByte(); chunk[1] = ((idx shr 8) and 0xFF).toByte()
                                    System.arraycopy(toSend, start, chunk, 2, end - start)
                                    rawWrite(chunk)
                                }
                            }
                        }
                        else -> log("[$name] ack desconhecido subtype=$subtype")
                    }
                }
                2 -> { // comando único
                    rawWrite(byteArrayOf(0, 0, 3, 0)) // ack
                    val enc = buf.get().toInt()
                    val rest = ByteArray(buf.remaining()); buf.get(rest)
                    if (enc == 1) {
                        // Gadgetbridge: após [0][2][1] vem ciphertext+MAC direto, SEM
                        // prefixo de índice; decifra o payload inteiro com contador 0.
                        // (v0.3 cortava 2 bytes e corrompia tudo: MAC nunca conferia.)
                        deliverEncrypted(rest)
                    } else {
                        deliver(rest)
                    }
                }
                3 -> { // ack de comando único
                    val result = buf.get().toInt()
                    val cb = current?.onAck
                    if (result == 0) log("[$name] comando confirmado.") else log("[$name] comando recusado (result=$result).")
                    current = null; currentBytesToSend = null; waitingAck = false
                    cb?.invoke(result == 0)
                    sendNext()
                }
                else -> log("[$name] tipo de pacote desconhecido: $type")
            }
        }

        /**
         * Decifra resposta da pulseira. Formato (Gadgetbridge XiaomiAuthService.decrypt):
         * payload inteiro = ciphertext + MAC(4) no fim, nonce = decryptionNonce(4) +
         * 0 (u32 LE) + contador 0 (u32 LE) — o contador NÃO incrementa no sentido
         * pulseira→celular e não há prefixo de índice. Fallbacks só para diagnóstico,
         * aceitos apenas com MAC conferindo ou protobuf plausível (tipo/subtipo).
         */
        private fun deliverEncrypted(cipher: ByteArray) {
            log("[$name] decifrando resposta: ${cipher.size} bytes (ciphertext+MAC4), contador=0")
            if (tryDecrypt(cipher, 0, checkMac = true, label = "inteiro/contador0")) return
            log("[$name] MAC não conferiu no formato padrão; tentando fallbacks…")
            if (cipher.size > 2) {
                val idx = (cipher[0].toInt() and 0xFF) or ((cipher[1].toInt() and 0xFF) shl 8)
                if (tryDecrypt(cipher.copyOfRange(2, cipher.size), idx, checkMac = true, label = "prefixo-indice=$idx")) return
                if (tryDecrypt(cipher.copyOfRange(2, cipher.size), 0, checkMac = true, label = "sem-prefixo/contador0")) return
            }
            if (tryDecrypt(cipher, 0, checkMac = false, label = "inteiro/sem-MAC")) return
            log("[$name] decifração falhou de vez (${cipher.size} bytes).")
            onState("Recebi resposta da pulseira, mas não consegui decifrar. Copie o diagnóstico e envie.")
        }

        private fun tryDecrypt(cipher: ByteArray, counter: Int, checkMac: Boolean, label: String): Boolean {
            return try {
                val plain = Crypto.ccmDecrypt(decryptionKey, Crypto.packetNonce(decryptionNonce, counter), cipher, checkMac)
                val fields = Proto.parse(plain)
                val type = fields.uint(1)?.toInt()
                val subtype = fields.uint(2)?.toInt()
                if (type == null || subtype == null || type !in 1..64) {
                    log("[$name] tentativa $label: plaintext implausível (tipo=$type subtipo=$subtype, ${plain.size} bytes)")
                    false
                } else {
                    log("[$name] decifrado via $label: ${plain.size} bytes, MAC ${if (checkMac) "ok" else "não conferido"}")
                    handleCommand(plain)
                    true
                }
            } catch (e: Exception) {
                log("[$name] tentativa $label falhou: ${e.message}")
                false
            }
        }

        private fun deliver(payload: ByteArray) {
            if (isRx) {
                if (authenticated) {
                    // Mensagem em pedaços: payload reconstruído inteiro, mesmo formato
                    // do comando único (ciphertext+MAC, contador 0).
                    deliverEncrypted(payload)
                } else {
                    handleCommand(payload)
                }
            } else {
                log("[$name] payload inesperado de ${payload.size} bytes.")
            }
        }

        private fun scheduleMissingTimeout() {
            cancelMissingTimeout()
            val r = Runnable {
                if (numChunks > 0 && received.size < numChunks) {
                    val missing = (1..numChunks).filter { !received.containsKey(it) }
                    log("[$name] faltam pedaços $missing, pedindo reenvio.")
                    val bb = ByteBuffer.allocate(4 + missing.size * 2).order(ByteOrder.LITTLE_ENDIAN)
                    bb.putShort(0); bb.put(1); bb.put(5)
                    missing.forEach { bb.putShort(it.toShort()) }
                    rawWrite(bb.array())
                }
            }
            timeoutRunnable = r
            main.postDelayed(r, 5000)
        }
        private fun cancelMissingTimeout() {
            timeoutRunnable?.let { main.removeCallbacks(it) }
            timeoutRunnable = null
        }
    }

    private class ByteArrayOutputStreamCompat : java.io.ByteArrayOutputStream()

    // ---------- Protocolo (protobuf) ----------
    private fun command(type: Int, subtype: Int, fieldNum: Int, inner: ByteArray): ByteArray =
        Proto.uint(1, type.toLong()) + Proto.uint(2, subtype.toLong()) + Proto.msg(fieldNum, inner)

    private fun startHandshake() {
        SecureRandom().nextBytes(phoneNonce)
        // Command{type=1, subtype=26, auth=Account{appVerify=Auth.AppVerify{nonce}}}
        val appVerify = Proto.bytes(1, phoneNonce)
        val account = Proto.msg(30, appVerify)
        cmdWriteCh.write("auth passo 1 (nonce)", command(1, 26, 3, account))
        cancel(handshakeTimeout)
        schedule({ handshakeTimeout = it }, 15000) {
            if (!authenticated) {
                log("TIMEOUT: autenticação não concluiu em 15s.")
                onState("Autenticação travou. Confira a chave, feche o Mi Fitness/Notify e tente conectar de novo.")
            }
        }
    }

    /** Dump seguro de campos protobuf p/ diagnóstico: números e tamanhos;
     *  bytes só como texto se forem ASCII imprimível curto (ids/nomes). */
    private fun dumpFields(fields: List<Proto.Field>, depth: Int = 0): String =
        fields.joinToString(", ") { f ->
            when {
                f.wire == 0 -> "#${f.num}=${f.varintVal}"
                f.bytesVal != null -> {
                    val b = f.bytesVal
                    val text = if (b.isNotEmpty() && b.size <= 64 && b.all { it in 32..126 })
                        " \"${String(b, Charsets.UTF_8)}\"" else ""
                    val nested = if (depth < 3 && b.isNotEmpty()) {
                        val sub = Proto.parse(b)
                        if (sub.isNotEmpty() && sub.all { it.num in 1..200 }) " {${dumpFields(sub, depth + 1)}}" else ""
                    } else ""
                    "#${f.num}=[${b.size}B]$text$nested"
                }
                else -> "#${f.num}(wire${f.wire})"
            }
        }

    private fun handleCommand(payload: ByteArray) {
        val fields = Proto.parse(payload)
        val type = fields.uint(1)?.toInt() ?: -1
        val subtype = fields.uint(2)?.toInt() ?: -1
        log("Comando recebido: tipo=$type subtipo=$subtype (${payload.size} bytes)")
        when {
            type == 1 && subtype == 26 -> handleWatchNonce(fields)
            type == 1 && subtype == 27 -> {
                authenticated = true
                cancel(handshakeTimeout)
                channels.forEach { it.reset() }
                log("Autenticado! Comunicação cifrada ativa.")
                onState("Autenticado ✓ Pronto para enviar a watch face.")
                requestWatchfaceList()
                onAuthenticated?.invoke()
            }
            type == 4 && subtype == 0 -> {
                val list = fields.sub(6)?.let { Proto.parse(it.bytes(1) ?: ByteArray(0)) }
                log("Lista de faces recebida (${payload.size} bytes).")
                // Detalhe simples: ids encontrados
                val watchface = fields.sub(6)
                val entries = watchface?.filter { it.num == 1 && it.bytesVal != null } ?: emptyList()
                // watchfaceList é campo 1 de Watchface; dentro, repeated WatchfaceInfo campo 1
                val infos = entries.flatMap { Proto.parse(it.bytesVal!!).filter { f -> f.num == 1 && f.bytesVal != null } }
                val listed = infos.map { info ->
                    val f = Proto.parse(info.bytesVal!!)
                    Triple(
                        f.bytes(1)?.toString(Charsets.UTF_8),
                        f.bytes(2)?.toString(Charsets.UTF_8),
                        f.uint(3)
                    )
                }
                listed.forEach { (id, name, active) ->
                    log("  face: id=$id nome=$name ativa=$active")
                }
                if (infos.isEmpty()) log("  (nenhuma face listada / formato não reconhecido)")
                // Veredito da instalação (v0.9): lista pós-4/5 é a verdade.
                if (awaitingListAfterResult) {
                    awaitingListAfterResult = false
                    val wanted = pendingFaceId
                    val found = listed.firstOrNull { it.first == wanted }
                    when {
                        found != null && found.third == 1L -> {
                            log("Resultado: face $wanted PRESENTE e ATIVA na lista ✓ (código 4/5 foi $lastInstallResultCode)")
                            onState("Face instalada e ativa ✓ Confira a tela da pulseira.")
                        }
                        found != null -> {
                            log("Resultado: face $wanted presente na lista, mas ativa=${found.third} (código 4/5 foi $lastInstallResultCode)")
                            onState("Face instalada, mas não ativa. Selecione ela na pulseira ou envie de novo.")
                        }
                        else -> {
                            log("Resultado: face $wanted NÃO aparece na lista (código 4/5 foi $lastInstallResultCode)")
                            onState("A face não entrou na lista da pulseira. Veja o diagnóstico.")
                        }
                    }
                }
            }
            type == 4 && subtype == 4 -> {
                // Watchface.installStatus = campo 5 (proto2 optional). Status 0
                // ("não instalada, pode enviar") pode vir OMITIDO na resposta —
                // é o que aconteceu no teste v0.5: resposta de 37 bytes com o
                // eco do installStart e sem o campo 5. O Gadgetbridge lê o
                // padrão 0 quando o campo falta e segue para o upload; nós
                // tratávamos null como recusa. Ausência do campo = 0.
                val watchface = fields.sub(6)
                log("Resposta 4/4 campos: ${dumpFields(fields)}")
                val statusField = watchface?.uint(5)?.toInt()
                val status = statusField ?: 0
                log("Resposta de instalação: status=$status${if (statusField == null) " (campo 5 ausente = 0)" else ""} (0=pronto para enviar, 2=já instalada)")
                when (status) {
                    0 -> startDataUpload()
                    2 -> {
                        // Sem upload: para variante de teste com o mesmo ID de
                        // uma face já instalada, o teste é inconclusivo.
                        log("status=2: já instalada, NENHUM upload foi feito. Se for variante de teste com o mesmo ID, remova a face da pulseira (ativando outra antes) e envie de novo para o teste valer.")
                        onState("Essa face já consta instalada (sem upload). Tentando ativar… Se for teste com o mesmo ID, remova ela da pulseira e tente de novo.")
                        pendingFaceId?.let { setWatchface(it) }
                    }
                    else -> onState("Pulseira recusou o início da instalação (status=$status). Veja o diagnóstico.")
                }
            }
            type == 4 && subtype == 1 -> {
                // ack: campo 4 de Watchface (Gadgetbridge so loga). No teste
                // v0.6 veio ack=0 apos o ativar e ack=1 depois (provavel
                // notificacao de troca feita na pulseira). Dump p/ concluir.
                val ack = fields.sub(6)?.uint(4)
                log("Resposta de ativação da face: ack=$ack campos: ${dumpFields(fields)}")
                // ack=0 aqui NÃO garante instalação: no teste v0.7 veio ack=0
                // e mesmo assim a face não entrou (o resultado real veio no
                // 4/5, ~3s depois, com código 3). Aguardar a confirmação.
                if (ack == 0L) onState("Ativação pedida. Aguardando confirmação da pulseira…")
            }
            type == 4 && subtype == 5 -> {
                // Subtipo 5 nao existe no Gadgetbridge (0 lista, 1 set,
                // 2 delete, 4 install). Estrutura vista nos testes:
                // Watchface.campo7 = { #1 = ID longo da face, #2 = codigo }.
                // CORRECAO v0.9: no teste v0.8 o arquivo ORIGINAL instalou e
                // ativou COM codigo=3 (lista pos-upload: Complex ativa=1).
                // Logo codigo 3 NAO e recusa simples — pode ser
                // "instalado/atualizado" ou outro estado. Nao anunciar
                // recusa: a verdade e a lista pos-upload (avaliada no
                // handler 4/0 quando awaitingListAfterResult).
                val result = fields.sub(6)?.sub(7)
                val resultId = result?.bytes(1)?.toString(Charsets.UTF_8)
                val code = result?.uint(2)
                lastInstallResultCode = code
                awaitingListAfterResult = true
                log("Notificação 4/5 (resultado da instalação): id=$resultId código=$code campos: ${dumpFields(fields)}")
                log("Código 4/5 sozinho não decide (original instalou com código 3 no v0.8); conferindo a lista de faces…")
                onState("Pulseira respondeu (código $code). Conferindo a lista de faces…")
                main.postDelayed({ requestWatchfaceList() }, 1000)
            }
            type == 22 && subtype == 0 -> {
                val ack = fields.sub(24)?.sub(2)
                val errno = ack?.uint(2)?.toInt() ?: -1
                val resume = ack?.uint(4)?.toInt() ?: 0
                uploadChunkSize = ack?.uint(5)?.toInt() ?: 2048
                log("Upload autorizado: errno=$errno resume=$resume chunkSize=$uploadChunkSize")
                if (errno == 0) doUpload(resume) else onState("Upload recusado (errno=$errno). Veja o diagnóstico.")
            }
            type == 8 || type == 10 || type == 18 -> {
                // Saúde/clima/música: fora do app limpo (Mi Fitness).
                // Só registro mínimo, sem despejar conteúdo.
                log("Comando fora do escopo (tipo=$type subtipo=$subtype) ignorado.")
            }
            type == 2 -> {
                // System: só log seguro (status/bateria/info). Nenhum
                // comando de tela/levantar pulso é enviado (sem campo
                // confirmado); se a pulseira mandar algo, fica registrado.
                log("System (tipo 2): subtipo=$subtype campos=${fields.map { it.num }} status=${fields.uint(100)}.")
            }
            type == 7 -> {
                // Notificação/canned: NUNCA despejar campos (pode conter texto).
                // Só subtipo + números de campo, para mapear 9/12/13/14 no teste.
                log("Notificação (tipo 7): subtipo=$subtype campos=${fields.map { it.num }} (conteúdo omitido por privacidade).")
            }
            else -> log("Comando não tratado: tipo=$type subtipo=$subtype")
        }
    }

    private fun handleWatchNonce(fields: List<Proto.Field>) {
        val deviceVerify = fields.sub(3)?.sub(31)
        val watchNonce = deviceVerify?.bytes(1)
        val watchHmac = deviceVerify?.bytes(2)
        if (watchNonce == null || watchHmac == null) {
            log("ERRO: resposta de nonce sem campos esperados.")
            onState("Autenticação falhou: resposta inesperada da pulseira.")
            return
        }
        log("Resposta da pulseira: nonce=${watchNonce.size} bytes, hmac=${watchHmac.size} bytes (esperado: 16 e 32).")
        val derived = Crypto.authStep3(secretKey, phoneNonce, watchNonce)
        decryptionKey = derived.copyOfRange(0, 16)
        encryptionKey = derived.copyOfRange(16, 32)
        decryptionNonce = derived.copyOfRange(32, 36)
        encryptionNonce = derived.copyOfRange(36, 40)
        val confirmation = Crypto.hmacSha256(decryptionKey, watchNonce + phoneNonce)
        if (!confirmation.contentEquals(watchHmac)) {
            log("ERRO: HMAC da pulseira não confere — o formato da chave está ok (32 hex), mas o conteúdo não é a chave desta pulseira. Tente importar a chave do zip/log em vez de colar manualmente.")
            onState("A chave tem o formato certo, mas não é a desta pulseira. Use “Importar chave do zip/log” e tente de novo.")
            return
        }
        log("Nonce da pulseira confirmado. Enviando confirmação…")
        val companion = Proto.uint(1, 0) +
            Proto.float(2, Build.VERSION.SDK_INT.toFloat()) +
            Proto.string(3, Build.MODEL ?: "Android") +
            Proto.uint(4, 224) +
            Proto.string(5, "PT")
        val encryptedDeviceInfo = Crypto.ccmEncrypt(encryptionKey, Crypto.packetNonce(encryptionNonce, 0), companion)
        val encryptedNonces = Crypto.hmacSha256(encryptionKey, phoneNonce + watchNonce)
        val appConfirm = Proto.bytes(1, encryptedNonces) + Proto.bytes(2, encryptedDeviceInfo)
        val account = Proto.msg(32, appConfirm)
        cmdWriteCh.write("auth passo 2 (confirmação)", command(1, 27, 3, account))
    }

    fun requestWatchfaceList() {
        if (!authenticated) { log("Lista de faces: ainda não autenticado."); return }
        cmdWriteCh.write("listar faces", Proto.uint(1, 4) + Proto.uint(2, 0))
    }

    fun setWatchface(id: String) {
        val watchface = Proto.string(2, id)
        cmdWriteCh.write("ativar face", command(4, 1, 6, watchface))
    }

    fun installWatchface(id: String, bytes: ByteArray) {
        if (!authenticated) { onState("Conecte e autentique antes de enviar."); return }
        pendingFaceId = id
        pendingFaceBytes = bytes
        awaitingListAfterResult = false
        lastInstallResultCode = null
        val md5 = MessageDigest.getInstance("MD5").digest(bytes).joinToString("") { "%02x".format(it) }
        log("Iniciando instalação: id=$id tamanho=${bytes.size} md5=$md5")
        onState("Pedindo autorização para instalar a face…")
        onProgress(0)
        val start = Proto.string(1, id) + Proto.uint(2, bytes.size.toLong())
        val watchface = Proto.msg(6, start)
        cmdWriteCh.write("install start", command(4, 4, 6, watchface))
    }

    private fun startDataUpload() {
        val bytes = pendingFaceBytes ?: return
        val md5 = MessageDigest.getInstance("MD5").digest(bytes)
        val req = Proto.uint(1, 16) + Proto.bytes(2, md5) + Proto.uint(3, bytes.size.toLong())
        val dataUpload = Proto.msg(1, req)
        onState("Autorizado. Preparando envio dos dados…")
        cmdWriteCh.write("upload request", command(22, 0, 24, dataUpload))
    }

    private fun doUpload(resumePosition: Int) {
        val bytes = pendingFaceBytes ?: return
        val md5 = MessageDigest.getInstance("MD5").digest(bytes)
        // payload = [0][tipo=16][md5 16][tamanho u32 LE][bytes a partir de resume][crc32 u32 LE]
        val body = ByteBuffer.allocate(2 + 16 + 4 + (bytes.size - resumePosition)).order(ByteOrder.LITTLE_ENDIAN)
        body.put(0); body.put(16); body.put(md5); body.putInt(bytes.size)
        body.put(bytes, resumePosition, bytes.size - resumePosition)
        val crc = CRC32(); crc.update(body.array())
        val payload = ByteBuffer.allocate(body.capacity() + 4).order(ByteOrder.LITTLE_ENDIAN)
            .put(body.array()).putInt(crc.value.toInt()).array()

        val partSize = maxOf(64, uploadChunkSize - 4)
        val totalParts = Math.ceil(payload.size / partSize.toDouble()).toInt()
        log("Enviando ${payload.size} bytes em $totalParts partes de até $partSize bytes…")
        onState("Enviando a watch face…")
        var sentParts = 0
        for (i in 0 until totalParts) {
            val start = i * partSize
            val end = minOf((i + 1) * partSize, payload.size)
            val part = ByteBuffer.allocate(4 + end - start).order(ByteOrder.LITTLE_ENDIAN)
            part.putShort(totalParts.toShort()); part.putShort((i + 1).toShort())
            part.put(payload, start, end - start)
            val partNum = i + 1
            uploadCh.write("parte $partNum/$totalParts", part.array()) { ok ->
                if (!ok) {
                    log("Parte $partNum/$totalParts recusada (NACK).")
                    onState("Envio interrompido na parte $partNum de $totalParts. Veja o diagnóstico.")
                    return@write
                }
                sentParts++
                val pct = (100f * sentParts / totalParts).toInt()
                onProgress(pct)
                if (sentParts >= totalParts) {
                    log("Todas as partes enviadas e confirmadas.")
                    onState("Envio concluído ✓ Ativando a face…")
                    // Gadgetbridge: onUploadFinish -> setWatchface(id longo)
                    // -> requestWatchfaceList. Pequena espera p/ a pulseira
                    // terminar de gravar antes de ativar/listar.
                    main.postDelayed({ pendingFaceId?.let { setWatchface(it) } }, 2000)
                    main.postDelayed({ requestWatchfaceList() }, 4000)
                }
            }
        }
    }
}

// Extensões de leitura do Proto (reexportadas para uso local)
private fun List<Proto.Field>.uint(num: Int): Long? = with(Proto) { uint(num) }
private fun List<Proto.Field>.bytes(num: Int): ByteArray? = with(Proto) { bytes(num) }
private fun List<Proto.Field>.sub(num: Int): List<Proto.Field>? = with(Proto) { sub(num) }

private class Payload(val label: String, val bytes: ByteArray, val onAck: ((Boolean) -> Unit)?)
