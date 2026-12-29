package pe.vozlocal.mobile
import org.junit.Assert.*
import org.junit.Test
class AudioMathTest {
    @Test fun identityAndEmpty() {
        val a = floatArrayOf(0f, 1f, -1f)
        assertArrayEquals(a, AudioMath.resample(a, 16000), 0f)
        assertEquals(0, AudioMath.resample(floatArrayOf(), 48000).size)
    }
    @Test fun resampling() {
        val a = floatArrayOf(0f, .2f, .4f, .6f, .8f, 1f)
        assertArrayEquals(floatArrayOf(0f,.4f,.8f), AudioMath.resample(a, 32000), .0001f)
        val stream = StreamingResampler(32000); a.forEach { stream.add(it) }
        assertArrayEquals(floatArrayOf(0f,.4f,.8f), stream.array(), .0001f)
    }
    @Test fun rmsAndChunks() {
        assertEquals(0f, AudioMath.rms(FloatArray(100)), .0001f)
        assertEquals(.5f, AudioMath.rms(floatArrayOf(.5f,-.5f)), .0001f)
        val ranges = AudioMath.ranges(400000)
        assertEquals(2, ranges.size); assertEquals(0, ranges.first().first)
        assertEquals(399999, ranges.last().last); assertEquals(400000, ranges.sumOf { it.count() })
        assertTrue(AudioMath.ranges(0).isEmpty())
    }
}
