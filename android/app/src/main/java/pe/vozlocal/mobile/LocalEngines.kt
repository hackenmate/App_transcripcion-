package pe.vozlocal.mobile

import android.content.Context
import com.k2fsa.sherpa.onnx.*
import java.io.File

class LocalEngines(private val context: Context) {
    private val modelDir = File(context.filesDir, "models-v1")
    private fun ready(dir: File): Boolean =
        listOf("whisper/tiny-encoder.int8.onnx", "whisper/tiny-decoder.int8.onnx",
            "whisper/tiny-tokens.txt", "tts/es_MX-ald-medium.onnx", "tts/tokens.txt",
            "tts/espeak-ng-data/phontab").all { File(dir, it).let { f -> f.isFile && f.length() > 0 } }
    private fun copyAsset(path: String, dest: File) {
        val children = context.assets.list(path) ?: emptyArray()
        if (children.isNotEmpty()) {
            check(dest.exists() || dest.mkdirs()) { "No se pudo crear la carpeta de modelos." }
            children.forEach { name -> copyAsset("$path/$name", File(dest, name)) }
        } else {
            dest.parentFile?.mkdirs()
            context.assets.open(path).use { src -> dest.outputStream().use { out -> src.copyTo(out) } }
        }
    }
    private fun models(status: (String) -> Unit): File {
        if (ready(modelDir)) return modelDir
        status("Preparando modelos locales por primera vez…")
        val tmp = File(context.filesDir, "models-v1.tmp")
        tmp.deleteRecursively()
        try {
            copyAsset("models", tmp)
            check(ready(tmp)) { "La instalación no contiene todos los modelos." }
            modelDir.deleteRecursively()
            check(tmp.renameTo(modelDir)) { "No se pudo guardar el modelo. Comprueba el espacio libre." }
        } finally { tmp.deleteRecursively() }
        return modelDir
    }
    fun transcribe(samples: FloatArray, language: String, status: (String) -> Unit): String {
        require(samples.isNotEmpty()) { "No hay audio para transcribir." }
        require(samples.size <= AudioMath.RATE * AudioMath.MAX_SECONDS) { "El límite de audio es 3 minutos." }
        val ranges = AudioMath.ranges(samples.size)
        val dir = File(models(status), "whisper")
        status("Cargando Whisper tiny local…")
        val recognizer = OfflineRecognizer(config = OfflineRecognizerConfig(
            featConfig = FeatureConfig(sampleRate = AudioMath.RATE, featureDim = 80),
            modelConfig = OfflineModelConfig(
                whisper = OfflineWhisperModelConfig(
                    encoder = File(dir, "tiny-encoder.int8.onnx").absolutePath,
                    decoder = File(dir, "tiny-decoder.int8.onnx").absolutePath,
                    language = language, task = "transcribe"),
                tokens = File(dir, "tiny-tokens.txt").absolutePath,
                modelType = "whisper", numThreads = minOf(4, Runtime.getRuntime().availableProcessors()),
                provider = "cpu", debug = false)))
        try {
            val segments = mutableListOf<String>()
            for ((index, range) in ranges.withIndex()) {
                status("Transcribiendo fragmento ${index + 1} de ${ranges.size}…")
                val chunk = samples.copyOfRange(range.first, range.last + 1)
                if (AudioMath.rms(chunk) < 0.003f) continue
                val stream = recognizer.createStream()
                try {
                    stream.acceptWaveform(chunk, sampleRate = AudioMath.RATE)
                    recognizer.decode(stream)
                    val text = recognizer.getResult(stream).text.trim()
                    if (text.isNotBlank()) segments.add(text)
                } finally { stream.release() }
            }
            return segments.joinToString(" ")
        } finally { recognizer.release() }
    }
    fun synthesize(text: String, speed: Float, output: File, status: (String) -> Unit) {
        require(text.isNotBlank() && text.length <= 2000) { "Escribe entre 1 y 2.000 caracteres." }
        val dir = File(models(status), "tts")
        status("Cargando voz local en español…")
        val tts = OfflineTts(config = OfflineTtsConfig(
            model = OfflineTtsModelConfig(vits = OfflineTtsVitsModelConfig(
                model = File(dir, "es_MX-ald-medium.onnx").absolutePath,
                tokens = File(dir, "tokens.txt").absolutePath,
                dataDir = File(dir, "espeak-ng-data").absolutePath),
                numThreads = minOf(4, Runtime.getRuntime().availableProcessors()),
                provider = "cpu", debug = false), maxNumSentences = 1))
        try {
            status("Generando voz sin Internet…")
            val audio = tts.generate(text = text, sid = 0, speed = speed)
            check(audio.samples.isNotEmpty() && audio.save(output.absolutePath)) { "No se pudo crear el WAV." }
        } finally { tts.release() }
    }
}
