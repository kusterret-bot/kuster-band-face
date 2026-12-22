package com.kustergames.bandface

import java.nio.ByteBuffer
import java.nio.ByteOrder
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/** Criptografia do handshake Xiaomi (referência: Gadgetbridge, XiaomiAuthService). */
object Crypto {
    fun hmacSha256(key: ByteArray, input: ByteArray): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key, "HmacSHA256"))
        return mac.doFinal(input)
    }

    /** HKDF-like de 64 bytes usado para derivar chaves/nonces da sessão. */
    fun authStep3(secretKey: ByteArray, phoneNonce: ByteArray, watchNonce: ByteArray): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(phoneNonce + watchNonce, "HmacSHA256"))
        val hmacKey = mac.doFinal(secretKey)
        mac.init(SecretKeySpec(hmacKey, "HmacSHA256"))
        val info = "miwear-auth".toByteArray(Charsets.UTF_8)
        val out = ByteArray(64)
        var tmp = ByteArray(0)
        var b = 1
        var i = 0
        while (i < out.size) {
            mac.update(tmp); mac.update(info); mac.update(b.toByte())
            tmp = mac.doFinal()
            val n = minOf(tmp.size, out.size - i)
            System.arraycopy(tmp, 0, out, i, n)
            i += n; b++
        }
        return out
    }

    private fun aesBlock(key: ByteArray, block: ByteArray): ByteArray {
        val c = Cipher.getInstance("AES/ECB/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"))
        return c.doFinal(block)
    }

    /**
     * AES-CCM com MAC de 4 bytes e nonce de 12 bytes (L=3), sem AAD.
     * Implementado sobre AES/ECB para não depender do provider CCM do Android.
     * encrypt: retorna ciphertext+MAC(4). decrypt: recebe ciphertext+MAC(4).
     */
    fun ccmEncrypt(key: ByteArray, nonce12: ByteArray, plain: ByteArray): ByteArray {
        val mac = ccmMac(key, nonce12, plain)
        val cipher = ccmCtr(key, nonce12, plain)
        val s0 = aesBlock(key, ctrBlock(nonce12, 0))
        val out = ByteArray(cipher.size + 4)
        System.arraycopy(cipher, 0, out, 0, cipher.size)
        for (i in 0 until 4) out[cipher.size + i] = (mac[i].toInt() xor s0[i].toInt()).toByte()
        return out
    }

    fun ccmDecrypt(key: ByteArray, nonce12: ByteArray, data: ByteArray, checkMac: Boolean): ByteArray {
        require(data.size >= 4) { "payload curto" }
        val cipher = data.copyOfRange(0, data.size - 4)
        val plain = ccmCtr(key, nonce12, cipher)
        if (checkMac) {
            val mac = ccmMac(key, nonce12, plain)
            val s0 = aesBlock(key, ctrBlock(nonce12, 0))
            for (i in 0 until 4) {
                val expected = (mac[i].toInt() xor s0[i].toInt()).toByte()
                require(expected == data[data.size - 4 + i]) { "MAC CCM não confere" }
            }
        }
        return plain
    }

    private fun ctrBlock(nonce12: ByteArray, counter: Int): ByteArray {
        // flags: L-1 = 2 (L=3 bytes de comprimento)
        val block = ByteArray(16)
        block[0] = 2
        System.arraycopy(nonce12, 0, block, 1, 12)
        block[13] = (counter shr 16).toByte()
        block[14] = (counter shr 8).toByte()
        block[15] = counter.toByte()
        return block
    }

    private fun ccmCtr(key: ByteArray, nonce12: ByteArray, data: ByteArray): ByteArray {
        val out = ByteArray(data.size)
        var counter = 1
        var i = 0
        while (i < data.size) {
            val ks = aesBlock(key, ctrBlock(nonce12, counter++))
            val n = minOf(16, data.size - i)
            for (j in 0 until n) out[i + j] = (data[i + j].toInt() xor ks[j].toInt()).toByte()
            i += n
        }
        return out
    }

    private fun ccmMac(key: ByteArray, nonce12: ByteArray, plain: ByteArray): ByteArray {
        // B0: flags = ((macLen-2)/2 << 3) | (L-1) = (1<<3)|2 = 0x0A, sem AAD
        val b0 = ByteArray(16)
        b0[0] = 0x0A
        System.arraycopy(nonce12, 0, b0, 1, 12)
        b0[13] = (plain.size shr 16).toByte()
        b0[14] = (plain.size shr 8).toByte()
        b0[15] = plain.size.toByte()
        var x = aesBlock(key, b0)
        var i = 0
        while (i < plain.size) {
            val block = ByteArray(16)
            val n = minOf(16, plain.size - i)
            System.arraycopy(plain, i, block, 0, n)
            for (j in 0 until 16) block[j] = (block[j].toInt() xor x[j].toInt()).toByte()
            x = aesBlock(key, block)
            i += n
        }
        return x
    }

    /** Nonce de pacote: nonceBase(4) + 0 (u32 LE) + índice (u32 LE). */
    fun packetNonce(base4: ByteArray, index: Int): ByteArray =
        ByteBuffer.allocate(12).order(ByteOrder.LITTLE_ENDIAN).put(base4).putInt(0).putInt(index).array()
}
