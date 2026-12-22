package com.kustergames.bandface

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.ColorStateList
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.text.InputType
import android.text.TextUtils
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.security.KeyStore
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.zip.ZipInputStream
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Kuster Band Face v0.28 — tela única limpa (prévia aprovada
 * preview-interface-limpa.png): só watch faces. Sem abas de
 * Saúde/Clima/WhatsApp/Mais; temperatura e saúde ficam no Mi Fitness.
 * Mantém: procurar/conectar, chave salva cifrada, grade de faces,
 * enviar, importar .bin e diagnóstico mínimo (rodapé expansível).
 */
class MainActivity : Activity() {
    private val card = Color.parseColor("#101A2E")
    private val cardStroke = Color.parseColor("#1E2E4A")
    private val accent = Color.parseColor("#38BDF8")
    private val cyan = Color.parseColor("#22D3EE")
    private val accent2 = Color.parseColor("#FACC15")
    private val green = Color.parseColor("#34D399")
    private val textMain = Color.parseColor("#F1F5F9")
    private val textDim = Color.parseColor("#94A3B8")

    private lateinit var statusView: TextView
    private lateinit var statusDot: View
    private lateinit var deviceView: TextView
    private lateinit var keyInput: EditText
    private lateinit var footerView: TextView
    private lateinit var detailsPanel: LinearLayout
    private lateinit var progress: ProgressBar
    private lateinit var progressLabel: TextView
    private lateinit var logView: TextView
    private lateinit var logScroll: ScrollView

    private val main = Handler(Looper.getMainLooper())
    private val logLines = StringBuilder()
    private var selectedDevice: BluetoothDevice? = null
    private var scanning = false
    private var hasSavedKey = false
    private var selectedFaceName = "Kuster Tudo"
    private var selectedFaceBytes: ByteArray? = null
    private var selectedFaceId = BandClient.FACE_ID_ORIGINAL
    private var selectedFaceAsset: String? = "face-kuster-tudo-v.bin"

    /** Uma face da grade: arquivo .bin + miniatura PNG, ambos em assets. */
    private data class FaceOption(
        val displayName: String,
        val fullName: String,
        val asset: String,
        val thumb: String,
        val faceId: String
    )

    private data class FaceCell(
        val option: FaceOption,
        val inner: LinearLayout,
        val badge: TextView
    )

    private val faceCells = mutableListOf<FaceCell>()

    // Grade v0.28: 12 faces em 4 colunas — as 8 atuais + 4 novas
    // (Aurora/Magma/Floresta/Sakura). Assets novos esperados em
    // app/src/main/assets (gerados à parte, ainda pendentes):
    //   face-kuster-aurora-v.bin   + thumb-aurora.png
    //   face-kuster-magma-v.bin    + thumb-magma.png
    //   face-kuster-floresta-v.bin + thumb-floresta.png
    //   face-kuster-sakura-v.bin   + thumb-sakura.png
    // Sem o asset, a célula mostra placeholder e o envio avisa que o
    // arquivo não está no app (nada quebra na compilação).
    private val faceOptions = listOf(
        FaceOption("Tudo", "Kuster Tudo",
            "face-kuster-tudo-v.bin", "thumb-tudo.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Minimal", "Kuster Minimal Calorias",
            "face-kuster-minimal-estresse-v.bin", "thumb-minimal-estresse.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Vibrante", "Kuster Vibrante Calorias",
            "face-kuster-vibrante-spo2-v.bin", "thumb-vibrante-spo2.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Elegante", "Kuster Elegante Calorias",
            "face-kuster-elegante-calorias-v.bin", "thumb-elegante-calorias.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Esportiva Seg.", "Kuster Esportiva Segundos",
            "face-kuster-esportiva-segundos-v.bin", "thumb-esportiva-segundos.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Azul escuro", "Kuster Azul Escuro Segundos",
            "face-kuster-azul-escuro-estresse-v.bin", "thumb-azul-escuro-estresse.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Black total", "Kuster Black Total Calorias",
            "face-kuster-black-total-calorias-v.bin", "thumb-black-total-calorias.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Esportiva", "Kuster Esportiva",
            "face-kuster-esportiva-2-v.bin", "thumb-esportiva-2.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Aurora", "Kuster Aurora",
            "face-kuster-aurora-v.bin", "thumb-aurora.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Magma", "Kuster Magma",
            "face-kuster-magma-v.bin", "thumb-magma.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Floresta", "Kuster Floresta",
            "face-kuster-floresta-v.bin", "thumb-floresta.png", BandClient.FACE_ID_ORIGINAL),
        FaceOption("Sakura", "Kuster Sakura",
            "face-kuster-sakura-v.bin", "thumb-sakura.png", BandClient.FACE_ID_ORIGINAL)
    )

    private val client: BandClient by lazy {
        BandClient(this,
            log = { msg -> appendLog(msg) },
            onState = { msg -> main.post { statusView.text = msg; updateStatusDot(client.authenticated) } },
            onProgress = { pct -> main.post {
                progress.progress = pct
                progressLabel.text = "Enviando a face para a pulseira… $pct%"
            } }
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
        loadSavedKey()
        refreshFooter()
        client.onAuthenticated = {
            main.post {
                updateStatusDot(true)
                statusView.text = "Conectada e autenticada"
                statusView.setTextColor(green)
            }
        }
        selectFace(faceOptions.first(), announce = false)
        appendLog("Kuster Band Face v0.28 — tela única limpa, só watch faces (12 na grade). Saúde, clima e WhatsApp removidos: temperatura e saúde pelo Mi Fitness.")
        appendLog("Face embutida carregada: ${selectedFaceBytes?.size} bytes.")
        ensurePermissions()
    }

    // ---------- UI (tela única, conforme a prévia aprovada) ----------
    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density).toInt().coerceAtLeast(1)

    private fun rounded(
        color: Int,
        radius: Float = dp(20).toFloat(),
        strokeColor: Int = cardStroke,
        strokeWidth: Int = dp(1)
    ): GradientDrawable =
        GradientDrawable().apply {
            setColor(color); cornerRadius = radius
            setStroke(strokeWidth, strokeColor)
        }

    private fun label(text: String, size: Float = 15f, color: Int = textMain, bold: Boolean = false): TextView =
        TextView(this).apply {
            this.text = text; textSize = size; setTextColor(color)
            if (bold) setTypeface(typeface, Typeface.BOLD)
        }

    private fun actionButton(text: String, primary: Boolean = false, onClick: () -> Unit): Button =
        Button(this).apply {
            this.text = text; textSize = 15f; isAllCaps = false
            if (primary) setTypeface(typeface, Typeface.BOLD)
            setTextColor(if (primary) Color.parseColor("#082F49") else textMain)
            background = rounded(
                if (primary) accent else Color.parseColor("#16233C"),
                dp(14).toFloat(),
                if (primary) accent else cardStroke
            )
            minHeight = dp(48)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            setOnClickListener { onClick() }
        }

    private fun updateStatusDot(authenticated: Boolean) {
        if (!::statusDot.isInitialized) return
        statusDot.background = GradientDrawable().apply {
            shape = GradientDrawable.OVAL
            setColor(if (authenticated) green else textDim)
        }
        if (::statusView.isInitialized && authenticated) statusView.setTextColor(green)
        else if (::statusView.isInitialized) statusView.setTextColor(textMain)
    }

    private fun thumbView(option: FaceOption): ImageView =
        ImageView(this).apply {
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = option.fullName
            background = rounded(Color.BLACK, dp(12).toFloat(), cardStroke)
            setPadding(dp(3), dp(3), dp(3), dp(3))
            layoutParams = LinearLayout.LayoutParams(-1, dp(108))
            try {
                assets.open(option.thumb).use { input ->
                    val bitmap = BitmapFactory.decodeStream(input)
                    if (bitmap != null) setImageBitmap(bitmap)
                    else appendLog("Miniatura inválida: ${option.thumb}")
                }
            } catch (e: Exception) {
                // Asset novo ainda pendente: placeholder preto, sem quebrar.
                appendLog("Miniatura ainda não está no app: ${option.thumb}")
            }
        }

    private fun refreshFaceGrid() {
        for (cell in faceCells) {
            val selected = cell.option.asset == selectedFaceAsset
            cell.inner.background = rounded(
                if (selected) Color.parseColor("#12304D") else card,
                dp(16).toFloat(),
                if (selected) cyan else cardStroke,
                if (selected) dp(2) else dp(1)
            )
            cell.badge.visibility = if (selected) View.VISIBLE else View.GONE
        }
    }

    private fun clearGridSelection() {
        selectedFaceAsset = null
        refreshFaceGrid()
    }

    private fun selectFace(option: FaceOption, announce: Boolean = true) {
        selectedFaceBytes = readAsset(option.asset)
        selectedFaceName = option.fullName
        selectedFaceId = option.faceId
        selectedFaceAsset = option.asset
        refreshFaceGrid()
        if (announce) {
            appendLog("Face selecionada: ${option.fullName} (${selectedFaceBytes?.size} bytes, ID ${option.faceId}).")
            progressLabel.text = if (selectedFaceBytes == null)
                "O arquivo ${option.asset} ainda não está no app. Escolha outra face."
            else
                "${option.fullName} selecionada. Antes de enviar: ative outra face e remova a atual da pulseira, senão não há upload."
        }
    }

    private fun refreshFooter() {
        if (!::footerView.isInitialized) return
        footerView.text = if (hasSavedKey)
            "Chave salva neste celular  ·  Diagnóstico  ▾"
        else
            "Chave: toque para importar  ·  Diagnóstico  ▾"
    }

    private fun buildUi() {
        val scroll = ScrollView(this).apply {
            isFillViewport = true
            background = GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(
                    Color.parseColor("#0A1830"),
                    Color.parseColor("#060B16"),
                    Color.parseColor("#04070E")
                )
            )
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(28), dp(20), dp(24))
        }
        scroll.addView(root)
        setContentView(scroll)

        fun row(parent: LinearLayout, topMarginDp: Int = 0, vararg views: View) {
            val r = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = topMarginDp }
            }
            views.forEachIndexed { index, v ->
                v.layoutParams = LinearLayout.LayoutParams(0, -2, 1f).apply {
                    if (index < views.lastIndex) marginEnd = dp(10)
                }
                r.addView(v)
            }
            parent.addView(r)
        }

        // ----- Cabeçalho: KUSTER GAMES + Band Face + selo K -----
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(20) }
        }
        val headerTexts = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = LinearLayout.LayoutParams(0, -2, 1f)
        }
        headerTexts.addView(label("KUSTER GAMES", 13f, accent2, bold = true).apply { letterSpacing = 0.3f })
        headerTexts.addView(label("Band Face", 38f, textMain, bold = true))
        headerTexts.addView(label("Só watch faces. Simples e direto.", 15f, textDim).apply {
            setPadding(0, dp(4), 0, 0)
        })
        header.addView(headerTexts)
        val selo = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            background = rounded(Color.parseColor("#0B1424"), dp(16).toFloat(), accent2, dp(2))
            layoutParams = LinearLayout.LayoutParams(dp(64), dp(64)).apply { marginStart = dp(12) }
            contentDescription = "Kuster Games"
        }
        selo.addView(label("K", 30f, accent2, bold = true).apply {
            gravity = Gravity.CENTER
            includeFontPadding = false
        })
        header.addView(selo)
        root.addView(header)

        // ----- Cartão de status + conectar -----
        val statusCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = rounded(card)
            setPadding(dp(18), dp(16), dp(18), dp(16))
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(18) }
        }
        statusCard.addView(label("Smart Band 8 Active", 19f, textMain, bold = true))
        val statusRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(6), 0, 0)
        }
        statusDot = View(this).apply {
            layoutParams = LinearLayout.LayoutParams(dp(11), dp(11)).apply { marginEnd = dp(8) }
        }
        statusRow.addView(statusDot)
        statusView = label("Não conectada. Procure a pulseira para começar.", 15f, textMain)
        statusRow.addView(statusView)
        statusCard.addView(statusRow)
        deviceView = label("Nenhuma pulseira selecionada.", 13f, textDim).apply {
            setPadding(0, dp(6), 0, 0)
        }
        statusCard.addView(deviceView)
        row(statusCard, dp(14),
            actionButton("Procurar pulseira") { startScan() },
            actionButton("Conectar e autenticar", primary = true) { connect() }
        )
        statusCard.addView(actionButton("Desconectar") {
            client.disconnect(); updateStatusDot(false)
        }.apply {
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) }
        })
        statusCard.addView(label("Dica: feche o Mi Fitness ou tire a permissão “Dispositivos próximos” dele durante o envio, para não brigar pela conexão.", 13f, textDim).apply {
            setPadding(0, dp(12), 0, 0)
        })
        root.addView(statusCard)
        updateStatusDot(false)

        // ----- Grade de faces: 4 colunas, 12 faces -----
        faceCells.clear()
        for (chunk in faceOptions.chunked(4)) {
            val gridRow = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) }
            }
            chunk.forEachIndexed { index, option ->
                val inner = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    gravity = Gravity.CENTER_HORIZONTAL
                    setPadding(dp(6), dp(8), dp(6), dp(8))
                    layoutParams = FrameLayout.LayoutParams(-1, -1)
                }
                inner.addView(thumbView(option))
                inner.addView(label(option.displayName, 12f, textMain, bold = true).apply {
                    gravity = Gravity.CENTER
                    maxLines = 2
                    ellipsize = TextUtils.TruncateAt.END
                    setPadding(0, dp(7), 0, 0)
                })
                val badge = label("✓", 13f, Color.parseColor("#06283D"), bold = true).apply {
                    gravity = Gravity.CENTER
                    includeFontPadding = false
                    background = GradientDrawable().apply {
                        shape = GradientDrawable.OVAL
                        setColor(cyan)
                    }
                    layoutParams = FrameLayout.LayoutParams(dp(24), dp(24)).apply {
                        gravity = Gravity.TOP or Gravity.END
                        topMargin = dp(4); marginEnd = dp(4)
                    }
                    visibility = View.GONE
                }
                val cell = FrameLayout(this).apply {
                    isClickable = true
                    isFocusable = true
                    contentDescription = option.fullName
                    layoutParams = LinearLayout.LayoutParams(0, -2, 1f).apply {
                        if (index < chunk.lastIndex) marginEnd = dp(8)
                    }
                    addView(inner)
                    addView(badge)
                    setOnClickListener { selectFace(option) }
                }
                faceCells.add(FaceCell(option, inner, badge))
                gridRow.addView(cell)
            }
            // Linha incompleta (não deve acontecer com 12): espaçadores.
            repeat(4 - chunk.size) {
                gridRow.addView(View(this).apply {
                    layoutParams = LinearLayout.LayoutParams(0, -2, 1f)
                })
            }
            root.addView(gridRow)
        }
        refreshFaceGrid()

        // ----- Enviar + progresso + importar .bin -----
        root.addView(Button(this).apply {
            text = "Enviar para a pulseira"
            textSize = 18f
            isAllCaps = false
            setTypeface(typeface, Typeface.BOLD)
            setTextColor(Color.WHITE)
            background = rounded(Color.parseColor("#0EA5E9"), dp(18).toFloat(), Color.parseColor("#0EA5E9"), 0)
            layoutParams = LinearLayout.LayoutParams(-1, dp(60)).apply { topMargin = dp(8) }
            setOnClickListener { sendFace() }
        })
        progress = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100; progress = 0
            progressTintList = ColorStateList.valueOf(accent)
            progressBackgroundTintList = ColorStateList.valueOf(cardStroke)
            layoutParams = LinearLayout.LayoutParams(-1, dp(10)).apply { topMargin = dp(14) }
        }
        root.addView(progress)
        progressLabel = label("Pronto para enviar.", 13f, textDim).apply {
            setPadding(0, dp(8), 0, 0)
        }
        root.addView(progressLabel)
        root.addView(actionButton("Importar arquivo .bin") { pickFile() }.apply {
            textSize = 16f
            layoutParams = LinearLayout.LayoutParams(-1, dp(56)).apply {
                topMargin = dp(14); bottomMargin = dp(18)
            }
        })

        // ----- Rodapé: chave + diagnóstico (expansível) -----
        footerView = label("", 14f, textDim).apply {
            isClickable = true
            isFocusable = true
            setPadding(0, dp(6), 0, dp(6))
            setOnClickListener {
                detailsPanel.visibility =
                    if (detailsPanel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
            }
        }
        root.addView(footerView)
        root.addView(label("Temperatura e saúde: pelo Mi Fitness", 14f, textDim).apply {
            setPadding(0, dp(4), 0, dp(8))
        })

        detailsPanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            background = rounded(card)
            setPadding(dp(16), dp(14), dp(16), dp(14))
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) }
        }
        detailsPanel.addView(label("Chave de autenticação", 16f, textMain, bold = true).apply {
            setPadding(0, 0, 0, dp(10))
        })
        keyInput = EditText(this).apply {
            hint = "Cole a chave (32 caracteres hexadecimais)"
            setHintTextColor(textDim); setTextColor(textMain); textSize = 15f
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            background = rounded(Color.parseColor("#0B1424"), dp(14).toFloat())
            setPadding(dp(14), dp(12), dp(14), dp(12))
        }
        detailsPanel.addView(keyInput)
        detailsPanel.addView(label("Jeito fácil: importe o zip de logs do Notify/Mi Fitness; o app acha a chave sozinho, sem ela aparecer na tela. A chave fica só neste celular, guardada cifrada. Nunca envie a chave nem o zip para ninguém.", 13f, textDim).apply {
            setPadding(0, dp(12), 0, dp(14))
        })
        detailsPanel.addView(actionButton("Importar chave do zip/log", primary = true) { pickKeyFile() }.apply {
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) }
        })
        row(detailsPanel, 0,
            actionButton("Salvar chave") { saveKey() },
            actionButton("Conectar e autenticar", primary = true) { connect() }
        )
        detailsPanel.addView(label("Diagnóstico (sem a chave)", 16f, textMain, bold = true).apply {
            setPadding(0, dp(18), 0, dp(10))
        })
        logView = label("", 12f, textDim).apply { typeface = Typeface.MONOSPACE }
        logScroll = ScrollView(this).apply {
            layoutParams = LinearLayout.LayoutParams(-1, dp(200))
            addView(logView)
        }
        detailsPanel.addView(logScroll)
        row(detailsPanel, dp(12),
            actionButton("Copiar diagnóstico") { copyLog() },
            actionButton("Compartilhar") { shareLog() }
        )
        root.addView(detailsPanel)

        root.addView(label("Kuster Games · feito para a sua 8 Active", 12f, textDim).apply {
            gravity = Gravity.CENTER; setPadding(0, dp(16), 0, dp(8))
        })
        refreshFooter()
    }

    private fun readAsset(name: String): ByteArray? = try {
        assets.open(name).readBytes()
    } catch (e: Exception) {
        appendLog("Asset ainda não está no app: $name"); null
    }

    // ---------- Log / diagnóstico mínimo ----------
    private fun appendLog(msg: String) {
        val time = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())
        main.post {
            logLines.append("[$time] ").append(msg).append('\n')
            if (logLines.length > 30000) logLines.delete(0, logLines.length - 30000)
            if (::logView.isInitialized) {
                logView.text = logLines.toString()
                logScroll.post { logScroll.fullScroll(View.FOCUS_DOWN) }
            }
        }
    }

    private fun diagnosticText(): String =
        "Kuster Band Face v0.28 — diagnóstico\nAparelho: ${Build.MANUFACTURER} ${Build.MODEL} (Android ${Build.VERSION.RELEASE})\n" +
            "Status: ${statusView.text}\nFace: $selectedFaceName (${selectedFaceBytes?.size} bytes)\n---\n" + logLines.toString()

    private fun copyLog() {
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("diagnóstico", diagnosticText()))
        Toast.makeText(this, "Diagnóstico copiado (sem a chave).", Toast.LENGTH_SHORT).show()
    }

    private fun shareLog() {
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_SUBJECT, "Diagnóstico Kuster Band Face")
            putExtra(Intent.EXTRA_TEXT, diagnosticText())
        }
        startActivity(Intent.createChooser(intent, "Compartilhar diagnóstico"))
    }

    // ---------- Permissões / Bluetooth (só BLE) ----------
    private fun neededPermissions(): Array<String> =
        if (Build.VERSION.SDK_INT >= 31)
            arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        else emptyArray() // sem permissão de localização no app limpo

    private fun ensurePermissions(): Boolean {
        val missing = neededPermissions().filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isNotEmpty()) {
            requestPermissions(missing.toTypedArray(), 1)
            appendLog("Pedindo permissão de Bluetooth…")
            return false
        }
        return true
    }

    private fun adapter(): BluetoothAdapter? =
        (getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter

    @SuppressLint("MissingPermission")
    private fun startScan() {
        if (!ensurePermissions()) return
        val ad = adapter()
        if (ad == null || !ad.isEnabled) {
            statusView.text = "Bluetooth desligado. Ligue o Bluetooth e tente de novo."
            return
        }
        if (scanning) return
        scanning = true
        statusView.text = "Procurando a Smart Band 8 Active…"
        appendLog("Escaneando Bluetooth LE (20s)…")
        val scanner = ad.bluetoothLeScanner
        val callback = object : ScanCallback() {
            override fun onScanResult(callbackType: Int, result: ScanResult) {
                val name = result.device.name ?: result.scanRecord?.deviceName ?: ""
                val hasService = result.scanRecord?.serviceUuids?.any { it.uuid == BandClient.SERVICE } == true
                if (name.contains("Band 8 Active", ignoreCase = true) || hasService) {
                    selectedDevice = result.device
                    deviceView.text = "Encontrada: ${name.ifEmpty { "Xiaomi Band" }} (${result.device.address.take(8)}…)"
                    statusView.text = "Pulseira encontrada ✓ Agora conecte e autentique."
                    appendLog("Pulseira encontrada: nome='$name' serviçoXiaomi=$hasService rssi=${result.rssi}")
                    try { scanner.stopScan(this) } catch (_: Exception) {}
                    scanning = false
                }
            }
            override fun onScanFailed(errorCode: Int) {
                scanning = false
                appendLog("Scan falhou: código $errorCode")
                statusView.text = "Não consegui escanear (código $errorCode). Verifique as permissões."
            }
        }
        scanner.startScan(callback)
        main.postDelayed({
            if (scanning) {
                try { scanner.stopScan(callback) } catch (_: Exception) {}
                scanning = false
                if (selectedDevice == null) {
                    statusView.text = "Não achei a pulseira. Aproxime ela, acorde a tela dela e tente de novo."
                    appendLog("Scan terminou sem encontrar a 8 Active.")
                }
            }
        }, 20000)
    }

    private fun connect() {
        if (!ensurePermissions()) return
        val device = selectedDevice
        if (device == null) {
            statusView.text = "Primeiro toque em “Procurar pulseira”."
            return
        }
        val key = keyInput.text.toString().trim()
        val cleanKey = key.replace(" ", "").replace(":", "").removePrefix("0x").removePrefix("0X")
        if (cleanKey.length != 32 || !cleanKey.all { it in '0'..'9' || it in 'a'..'f' || it in 'A'..'F' }) {
            statusView.text = "Chave inválida ou faltando: toque em “Chave · Diagnóstico” no rodapé para importar/salvar."
            detailsPanel.visibility = View.VISIBLE
            appendLog("Chave recusada por formato: ${cleanKey.length} caracteres após limpeza (esperado: 32 hexadecimais).")
            return
        }
        saveKey(silent = true)
        try {
            client.connect(device, key)
        } catch (e: Exception) {
            statusView.text = e.message ?: "Erro ao conectar."
            appendLog("Erro ao conectar: ${e.message}")
        }
    }

    private fun sendFace() {
        val bytes = selectedFaceBytes
        if (bytes == null) {
            progressLabel.text = "Essa face ainda não está no app (arquivo pendente). Escolha outra ou importe um .bin."
            return
        }
        if (!client.authenticated) {
            statusView.text = "Conecte e autentique antes de enviar."
            progressLabel.text = "Conecte e autentique antes de enviar."
            Toast.makeText(this, "Conecte e autentique primeiro.", Toast.LENGTH_LONG).show()
            return
        }
        appendLog("Usuário pediu envio da face '$selectedFaceName'.")
        client.installWatchface(selectedFaceId, bytes)
    }

    // ---------- Importar .bin ----------
    private fun pickFile() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
        }
        startActivityForResult(intent, 2)
    }

    @Deprecated("startActivityForResult")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 3 && resultCode == RESULT_OK) {
            val uri: Uri = data?.data ?: return
            importKeyFrom(uri)
            return
        }
        if (requestCode == 2 && resultCode == RESULT_OK) {
            val uri: Uri = data?.data ?: return
            try {
                val bytes = contentResolver.openInputStream(uri)?.readBytes()
                if (bytes == null || bytes.isEmpty()) throw IllegalStateException("arquivo vazio")
                selectedFaceBytes = bytes
                selectedFaceName = "Arquivo escolhido"
                clearGridSelection()
                appendLog("Arquivo escolhido: ${bytes.size} bytes. ID mantido: $selectedFaceId")
                progressLabel.text = "Arquivo carregado (${bytes.size} bytes). Pronto para enviar."
            } catch (e: Exception) {
                appendLog("Erro lendo arquivo: ${e.message}")
                progressLabel.text = "Não consegui ler esse arquivo."
            }
        }
    }

    // ---------- Importar chave do zip/log (local, sem exibir) ----------
    private fun pickKeyFile() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            putExtra(Intent.EXTRA_MIME_TYPES, arrayOf(
                "application/zip", "application/x-zip-compressed",
                "text/plain", "application/octet-stream"
            ))
        }
        try {
            startActivityForResult(intent, 3)
        } catch (e: Exception) {
            statusView.text = "Não consegui abrir o seletor de arquivos."
            appendLog("Erro abrindo seletor de arquivos: ${e.javaClass.simpleName}")
        }
    }

    private fun displayName(uri: Uri): String {
        try {
            contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) return c.getString(0) ?: ""
            }
        } catch (_: Exception) {}
        return uri.lastPathSegment ?: ""
    }

    private fun readLimited(input: InputStream, limit: Int): ByteArray {
        val out = ByteArrayOutputStream()
        val buf = ByteArray(8192)
        var total = 0
        while (total < limit) {
            val n = input.read(buf, 0, minOf(buf.size, limit - total))
            if (n <= 0) break
            out.write(buf, 0, n); total += n
        }
        return out.toByteArray()
    }

    private fun decodeText(bytes: ByteArray): String = when {
        bytes.size >= 2 && bytes[0] == 0xFF.toByte() && bytes[1] == 0xFE.toByte() ->
            String(bytes, Charsets.UTF_16LE)
        bytes.size >= 2 && bytes[0] == 0xFE.toByte() && bytes[1] == 0xFF.toByte() ->
            String(bytes, Charsets.UTF_16BE)
        else -> String(bytes, Charsets.UTF_8)
    }

    private fun entryScore(name: String): Int {
        val n = name.lowercase()
        val binaryExt = listOf(".png", ".jpg", ".jpeg", ".gif", ".webp", ".bin", ".db",
            ".sqlite", ".so", ".dex", ".apk", ".zip", ".gz", ".mp3", ".mp4", ".wav", ".ttf", ".otf")
        if (binaryExt.any { n.endsWith(it) }) return -1
        var score = 0
        if (n.contains("device")) score += 50
        if (n.endsWith(".log")) score += 40
        if (n.endsWith(".txt")) score += 30
        if (n.contains("log")) score += 20
        if (n.endsWith(".json") || n.endsWith(".xml")) score += 10
        return score
    }

    private fun scanForKey(uri: Uri): KeyImport.Result {
        val perEntryLimit = 10 * 1024 * 1024
        val totalLimit = 40 * 1024 * 1024

        val head = contentResolver.openInputStream(uri)?.use { readLimited(it, 4) }
            ?: throw IllegalStateException("não consegui abrir o arquivo")
        val isZip = head.size >= 4 && head[0] == 'P'.code.toByte() && head[1] == 'K'.code.toByte()

        if (!isZip) {
            val bytes = contentResolver.openInputStream(uri)?.use { readLimited(it, perEntryLimit) }
                ?: throw IllegalStateException("não consegui abrir o arquivo")
            if (bytes.isEmpty()) throw IllegalStateException("arquivo vazio")
            return KeyImport.extract(decodeText(bytes))
        }

        val names = mutableListOf<String>()
        contentResolver.openInputStream(uri)?.use { raw ->
            ZipInputStream(raw).use { zip ->
                var entry = zip.nextEntry
                while (entry != null && names.size < 2000) {
                    if (!entry.isDirectory) names.add(entry.name)
                    entry = zip.nextEntry
                }
            }
        } ?: throw IllegalStateException("não consegui abrir o arquivo")
        if (names.isEmpty()) throw IllegalStateException("zip vazio ou corrompido")

        val wanted = names.filter { entryScore(it) >= 0 }
            .sortedByDescending { entryScore(it) }
            .take(200)
            .toSet()

        val texts = mutableListOf<String>()
        var total = 0
        contentResolver.openInputStream(uri)?.use { raw ->
            ZipInputStream(raw).use { zip ->
                var entry = zip.nextEntry
                while (entry != null && total < totalLimit) {
                    if (!entry.isDirectory && entry.name in wanted) {
                        val bytes = readLimited(zip, minOf(perEntryLimit, totalLimit - total))
                        total += bytes.size
                        if (bytes.isNotEmpty()) texts.add(decodeText(bytes))
                    }
                    entry = zip.nextEntry
                }
            }
        }
        appendLog("Zip lido localmente: ${names.size} arquivo(s), ${texts.size} de texto/log examinado(s).")
        return KeyImport.extract(texts)
    }

    private fun importKeyFrom(uri: Uri) {
        val name = displayName(uri)
        statusView.text = "Lendo o arquivo e procurando a chave…"
        appendLog("Importando chave do arquivo escolhido${if (name.isNotEmpty()) " ($name)" else ""}…")
        Thread {
            try {
                val result = scanForKey(uri)
                main.post { handleKeyCandidates(result) }
            } catch (e: SecurityException) {
                main.post {
                    statusView.text = "Sem permissão para ler esse arquivo. Escolha o zip de novo pelo botão importar."
                    appendLog("Importação sem permissão de leitura.")
                }
            } catch (e: Exception) {
                main.post {
                    statusView.text = "Não consegui ler esse arquivo (pode estar corrompido). Tente o zip de logs original ou cole a chave manualmente."
                    appendLog("Erro importando chave: ${e.javaClass.simpleName}: ${e.message}")
                }
            }
        }.start()
    }

    private fun handleKeyCandidates(result: KeyImport.Result) {
        val candidates = result.candidates
        when {
            candidates.isEmpty() -> {
                statusView.text = "Não achei a chave nesse arquivo. Escolha o zip de logs original do Notify/Mi Fitness, ou cole a chave manualmente."
                appendLog("Nenhuma chave encontrada no arquivo importado.")
            }
            candidates.size == 1 -> applyImportedKey(candidates[0])
            else -> {
                val shown = candidates.take(20)
                appendLog("Várias chaves possíveis no arquivo (${candidates.size}); pedindo escolha mascarada.")
                AlertDialog.Builder(this)
                    .setTitle("Qual é a chave da pulseira? Toque numa opção (só os últimos 4 caracteres aparecem)")
                    .setItems(shown.mapIndexed { i, k -> "Opção ${i + 1} — ${KeyImport.masked(k)}" }.toTypedArray()) { _, which ->
                        applyImportedKey(shown[which])
                    }
                    .setNegativeButton("Cancelar") { _, _ ->
                        statusView.text = "Importação cancelada. Nenhuma chave foi alterada."
                    }
                    .show()
            }
        }
    }

    private fun applyImportedKey(key: String) {
        keyInput.setText(key.lowercase())
        saveKey(silent = true)
        statusView.text = "Chave importada do arquivo ✓ Agora procure a pulseira e toque em “Conectar e autenticar”."
        appendLog("Chave importada do arquivo ✓ (guardada cifrada, sem aparecer na tela nem no log).")
    }

    // ---------- Chave cifrada (AndroidKeyStore) ----------
    private fun keystoreKey(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getEntry("kuster_band_key", null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        gen.init(
            KeyGenParameterSpec.Builder("kuster_band_key", KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .build()
        )
        return gen.generateKey()
    }

    private fun saveKey(silent: Boolean = false) {
        val key = keyInput.text.toString().trim()
        if (key.isEmpty()) { if (!silent) statusView.text = "Digite a chave antes de salvar."; return }
        try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, keystoreKey())
            val iv = cipher.iv
            val enc = cipher.doFinal(key.toByteArray(Charsets.UTF_8))
            getSharedPreferences("kuster", Context.MODE_PRIVATE).edit()
                .putString("key_iv", Base64.encodeToString(iv, Base64.NO_WRAP))
                .putString("key_enc", Base64.encodeToString(enc, Base64.NO_WRAP))
                .apply()
            hasSavedKey = true
            refreshFooter()
            appendLog("Chave salva cifrada neste aparelho.")
            if (!silent) statusView.text = "Chave salva (cifrada, só neste celular) ✓"
        } catch (e: Exception) {
            appendLog("Erro salvando chave: ${e.message}")
            if (!silent) statusView.text = "Não consegui salvar a chave."
        }
    }

    private fun loadSavedKey() {
        try {
            val prefs = getSharedPreferences("kuster", Context.MODE_PRIVATE)
            val iv = prefs.getString("key_iv", null) ?: return
            val enc = prefs.getString("key_enc", null) ?: return
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.DECRYPT_MODE, keystoreKey(), GCMParameterSpec(128, Base64.decode(iv, Base64.NO_WRAP)))
            val key = String(cipher.doFinal(Base64.decode(enc, Base64.NO_WRAP)), Charsets.UTF_8)
            keyInput.setText(key)
            hasSavedKey = true
            appendLog("Chave salva carregada (não aparece no log).")
        } catch (e: Exception) {
            appendLog("Chave salva não pôde ser lida; digite de novo.")
        }
    }
}
