package com.kustergames.bandface

import java.io.ByteArrayOutputStream

/** Protobuf mínimo (wire format) — só o necessário para o protocolo Xiaomi. */
object Proto {
    fun varint(v: Long): ByteArray {
        val out = ByteArrayOutputStream()
        var x = v
        while (true) {
            val b = (x and 0x7F).toInt()
            x = x ushr 7
            if (x == 0L) { out.write(b); break } else out.write(b or 0x80)
        }
        return out.toByteArray()
    }
    fun tag(field: Int, wire: Int) = varint(((field shl 3) or wire).toLong())
    fun uint(field: Int, v: Long) = tag(field, 0) + varint(v)
    /** sint32/sint64 do protobuf: codificação zigzag antes do varint. */
    fun sint(field: Int, v: Long): ByteArray {
        val zigzag = (v shl 1) xor (v shr 63)
        return tag(field, 0) + varint(zigzag)
    }
    fun bytes(field: Int, b: ByteArray) = tag(field, 2) + varint(b.size.toLong()) + b
    fun string(field: Int, s: String) = bytes(field, s.toByteArray(Charsets.UTF_8))
    fun float(field: Int, f: Float): ByteArray {
        val bits = java.lang.Float.floatToIntBits(f)
        return tag(field, 5) + byteArrayOf(bits.toByte(), (bits shr 8).toByte(), (bits shr 16).toByte(), (bits shr 24).toByte())
    }
    fun msg(field: Int, inner: ByteArray) = bytes(field, inner)

    class Field(val num: Int, val wire: Int, val varintVal: Long, val bytesVal: ByteArray?)

    fun parse(data: ByteArray): List<Field> {
        val out = ArrayList<Field>()
        var i = 0
        fun readVarint(): Long {
            var result = 0L; var shift = 0
            while (i < data.size) {
                val b = data[i++].toInt() and 0xFF
                result = result or ((b and 0x7F).toLong() shl shift)
                if (b and 0x80 == 0) break
                shift += 7
            }
            return result
        }
        while (i < data.size) {
            val t = readVarint()
            val num = (t ushr 3).toInt(); val wire = (t and 7).toInt()
            when (wire) {
                0 -> out.add(Field(num, wire, readVarint(), null))
                2 -> {
                    val len = readVarint().toInt()
                    val end = minOf(i + len, data.size)
                    out.add(Field(num, wire, 0, data.copyOfRange(i, end)))
                    i = end
                }
                5 -> { i = minOf(i + 4, data.size); out.add(Field(num, wire, 0, null)) }
                1 -> { i = minOf(i + 8, data.size); out.add(Field(num, wire, 0, null)) }
                else -> return out
            }
        }
        return out
    }
    fun List<Field>.uint(num: Int): Long? = firstOrNull { it.num == num && it.wire == 0 }?.varintVal
    fun List<Field>.bytes(num: Int): ByteArray? = firstOrNull { it.num == num && it.wire == 2 }?.bytesVal
    fun List<Field>.sub(num: Int): List<Field>? = bytes(num)?.let { parse(it) }
}
