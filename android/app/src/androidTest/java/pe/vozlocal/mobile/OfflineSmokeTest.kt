package pe.vozlocal.mobile
import android.net.Uri
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
@RunWith(AndroidJUnit4::class)
class OfflineSmokeTest {
    @Test fun synthesizeAndTranscribeLocally() {
        val context=InstrumentationRegistry.getInstrumentation().targetContext
        val engine=LocalEngines(context)
        val wav=File(context.cacheDir,"smoke.wav")
        try {
            engine.synthesize("Hola, esta es una prueba de voz local.",1f,wav){}
            assertTrue(wav.length()>44)
            val audio=AudioInput.decode(context,Uri.fromFile(wav)){}
            assertTrue(audio.isNotEmpty())
            val result=engine.transcribe(audio,"es"){}
            assertTrue("Transcripción vacía: $result",result.isNotBlank())
            assertTrue("No se reconoce la frase: $result",result.lowercase().contains("prueba")||result.lowercase().contains("hola")||result.lowercase().contains("voz"))
        } finally {wav.delete()}
    }
}
