package com.kustergames.bandface

/**
 * Extração local da chave de autenticação a partir de texto de logs
 * (zip do Notify/Mi Fitness ou arquivo .log/.txt solto).
 *
 * Código puro (sem Android) para poder ser testado na JVM.
 * NUNCA registra a chave em log: quem chama só recebe os candidatos
 * em memória e deve exibi-los sempre mascarados.
 */
object KeyImport {

    data class Result(
        /** Candidatos com rótulo claro (authKey=..., encryptKey: ...), distintos, minúsculas. */
        val labeled: List<String>,
        /** Candidatos genéricos de 32 hex sem rótulo, distintos, minúsculas. */
        val generic: List<String>
    ) {
        /** Candidatos a considerar, na ordem de confiança. */
        val candidates: List<String> get() = if (labeled.isNotEmpty()) labeled else generic
    }

    // Rótulos conhecidos seguidos de separador e 32 hex.
    // Aceita: authKey=..., "authKey":"...", encrypt_key: ..., key = 0x...
    private val labeledRegex = Regex(
        """(?i)(?:auth[_ ]?key|encrypt[_ ]?key|secret[_ ]?key|device[_ ]?key|\bkey\b)\s*["']?\s*[:=]\s*["']?(?:0x)?(?<![0-9a-fA-F])([0-9a-fA-F]{32})(?![0-9a-fA-F])"""
    )

    // Qualquer sequência isolada de exatamente 32 hex (não parte de uma maior).
    private val genericRegex = Regex(
        """(?<![0-9a-fA-F])([0-9a-fA-F]{32})(?![0-9a-fA-F])"""
    )

    /** Descarta zeros, repetições e sequências óbvias (placeholder/exemplo). */
    fun isPlausible(key: String): Boolean {
        val k = key.lowercase()
        if (k.length != 32) return false
        if (k.all { it == k[0] }) return false // 000...0, fff...f etc.
        if (k.toSet().size < 4) return false
        val ascending = "0123456789abcdef0123456789abcdef"
        val descending = "fedcba9876543210fedcba9876543210"
        if (ascending.contains(k) || descending.contains(k)) return false
        if (k == "0123456789abcdef0123456789abcdef") return false
        return true
    }

    /** Procura candidatos em vários textos (ex.: entradas de um zip). */
    fun extract(texts: Iterable<String>): Result {
        val labeled = LinkedHashSet<String>()
        val generic = LinkedHashSet<String>()
        for (text in texts) {
            for (m in labeledRegex.findAll(text)) {
                val k = m.groupValues[1].lowercase()
                if (isPlausible(k)) labeled.add(k)
            }
            for (m in genericRegex.findAll(text)) {
                val k = m.groupValues[1].lowercase()
                if (isPlausible(k)) generic.add(k)
            }
        }
        generic.removeAll(labeled)
        return Result(labeled.toList(), generic.toList())
    }

    fun extract(text: String): Result = extract(listOf(text))

    /** Máscara para exibição: só os últimos 4 caracteres aparecem. */
    fun masked(key: String): String = "•".repeat(28) + key.takeLast(4)
}
