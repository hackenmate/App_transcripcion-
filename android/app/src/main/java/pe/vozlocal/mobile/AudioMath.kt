package pe.vozlocal.mobile

import kotlin.math.sqrt

object AudioMath {
    const val RATE = 16000
    const val MAX_SECONDS = 180
    fun resample(input: FloatArray, from: Int, to: Int = RATE): FloatArray {
        require(from > 0 && to > 0)
        if (from == to || input.isEmpty()) return input
        val count = ((input.size.toLong() * to) / from).toInt()
        return FloatArray(count) { i ->
            val pos = i.toDouble() * from / to
            val left = pos.toInt().coerceAtMost(input.lastIndex)
            val next = (left + 1).coerceAtMost(input.lastIndex)
            val ratio = (pos - left).toFloat()
            input[left] * (1 - ratio) + input[next] * ratio
        }
    }
    fun rms(samples: FloatArray): Float {
        if (samples.isEmpty()) return 0f
        var sum = 0.0
        for (s in samples) sum += s.toDouble() * s
        return sqrt(sum / samples.size).toFloat()
    }
    fun ranges(sampleCount: Int, sampleRate: Int = RATE): List<IntRange> {
        require(sampleCount >= 0 && sampleRate > 0)
        val block = sampleRate * 24
        return (0 until sampleCount step block).map { it until minOf(sampleCount, it + block) }
    }
}

class FloatCollector(private val max: Int) {
    private var data = FloatArray(minOf(16000, max))
    var size = 0
        private set
    fun add(v: Float) {
        check(size < max) { "La duración supera el límite de 3 minutos." }
        if (size == data.size) data = data.copyOf(minOf(max, data.size * 2))
        data[size++] = if (v.isFinite()) v.coerceIn(-1f, 1f) else 0f
    }
    fun array() = data.copyOf(size)
}

/** Sample-by-sample linear interpolation; stores only 16-kHz mono output. */
class StreamingResampler(private val from: Int, private val to: Int = AudioMath.RATE, maxSeconds: Int = AudioMath.MAX_SECONDS) {
    private val out = FloatCollector(to * maxSeconds + 1)
    private var inputIndex = 0L
    private var nextOut = 0L
    private var prev = 0f
    fun add(current: Float) {
        if (inputIndex == 0L) { out.add(current); nextOut++; prev = current; inputIndex++; return }
        while (nextOut * from <= inputIndex * to) {
            val pos = nextOut.toDouble() * from / to
            val fraction = (pos - (inputIndex - 1)).toFloat().coerceIn(0f, 1f)
            out.add(prev * (1 - fraction) + current * fraction)
            nextOut++
        }
        prev = current; inputIndex++
    }
    fun array(): FloatArray = out.array()
}
