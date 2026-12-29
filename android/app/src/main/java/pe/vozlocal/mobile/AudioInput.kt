package pe.vozlocal.mobile

import android.content.Context
import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import java.nio.ByteOrder

object AudioInput {
    fun decode(context: Context, uri: Uri, status: (String) -> Unit): FloatArray {
        val extractor = MediaExtractor()
        var codec: MediaCodec? = null
        try {
            extractor.setDataSource(context, uri, null)
            val track = (0 until extractor.trackCount).firstOrNull {
                extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true
            } ?: error("No se encontró una pista de audio.")
            val format = extractor.getTrackFormat(track)
            if (format.containsKey(MediaFormat.KEY_DURATION)) require(format.getLong(MediaFormat.KEY_DURATION) <= AudioMath.MAX_SECONDS * 1_000_000L) { "Máximo 3 minutos por archivo." }
            extractor.selectTrack(track)
            val mime = format.getString(MediaFormat.KEY_MIME) ?: error("Formato desconocido.")
            var sampleRate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE)
            var channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
            require(sampleRate in 8000..96000 && channels in 1..8) { "Formato no compatible." }
            var resampler = StreamingResampler(sampleRate)
            var frames = 0L
            var encoding = if (format.containsKey(MediaFormat.KEY_PCM_ENCODING)) format.getInteger(MediaFormat.KEY_PCM_ENCODING) else AudioFormat.ENCODING_PCM_16BIT
            fun consume(bytes: java.nio.ByteBuffer) {
                bytes.order(ByteOrder.LITTLE_ENDIAN)
                val sampleBytes = when (encoding) {
                    AudioFormat.ENCODING_PCM_16BIT -> 2
                    AudioFormat.ENCODING_PCM_FLOAT -> 4
                    AudioFormat.ENCODING_PCM_8BIT -> 1
                    else -> error("Codificación PCM no compatible.")
                }
                while (bytes.remaining() >= sampleBytes * channels) {
                    var sum = 0f
                    repeat(channels) {
                        sum += when(sampleBytes) { 1 -> ((bytes.get().toInt() and 255)-128)/128f; 2 -> bytes.short / 32768f; else -> bytes.float }
                    }
                    frames++
                    require(frames <= sampleRate.toLong() * AudioMath.MAX_SECONDS) { "Máximo 3 minutos por archivo." }
                    resampler.add(sum / channels)
                }
            }
            status("Leyendo archivo de audio…")
            if (mime == "audio/raw") {
                val buffer = java.nio.ByteBuffer.allocate(256 * 1024)
                while (true) {
                    buffer.clear()
                    val n = extractor.readSampleData(buffer, 0)
                    if (n < 0) break
                    buffer.position(0); buffer.limit(n); consume(buffer); extractor.advance()
                }
            } else {
                val decoder = MediaCodec.createDecoderByType(mime).also { codec = it }
                decoder.configure(format, null, null, 0)
                decoder.start()
                val info = MediaCodec.BufferInfo()
                var inputDone = false; var outputDone = false
                val timeout = System.nanoTime() + 120_000_000_000L
                while (!outputDone) {
                    check(System.nanoTime() < timeout) { "El archivo tardó demasiado en decodificarse." }
                    if (!inputDone) {
                        val i = decoder.dequeueInputBuffer(10000)
                        if (i >= 0) {
                            val buffer = decoder.getInputBuffer(i) ?: error("No se pudo leer el búfer.")
                            buffer.clear()
                            val count = extractor.readSampleData(buffer, 0)
                            if (count < 0) { decoder.queueInputBuffer(i, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); inputDone = true }
                            else { decoder.queueInputBuffer(i, 0, count, extractor.sampleTime, 0); extractor.advance() }
                        }
                    }
                    val o = decoder.dequeueOutputBuffer(info, 10000)
                    if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                        val f = decoder.outputFormat
                        val newRate = f.getInteger(MediaFormat.KEY_SAMPLE_RATE)
                        channels = f.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
                        require(newRate in 8000..96000 && channels in 1..8) { "PCM no compatible." }
                        if (newRate != sampleRate) {
                            check(frames == 0L) { "El archivo cambia de frecuencia." }
                            sampleRate = newRate; resampler = StreamingResampler(sampleRate)
                        }
                        encoding = if (f.containsKey(MediaFormat.KEY_PCM_ENCODING)) f.getInteger(MediaFormat.KEY_PCM_ENCODING) else AudioFormat.ENCODING_PCM_16BIT
                    } else if (o >= 0) {
                        try {
                            val bytes = decoder.getOutputBuffer(o)
                            if (info.size > 0 && bytes != null && (info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                                bytes.position(info.offset); bytes.limit(info.offset + info.size); consume(bytes)
                            }
                            outputDone = (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0
                        } finally { decoder.releaseOutputBuffer(o, false) }
                    }
                }
            }
            return resampler.array().also { require(it.isNotEmpty()) { "No se pudo decodificar audio." } }
        } finally { runCatching { codec?.stop() }; runCatching { codec?.release() }; extractor.release() }
    }
}
