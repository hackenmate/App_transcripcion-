# VozLocal Android 0.1 (APK de prueba)
Versión nativa Kotlin independiente de Windows. Procesamiento CPU en el dispositivo con Sherpa ONNX 1.12.21, Whisper tiny multilingüe int8 y Piper es_MX-ald-medium. No declara permiso INTERNET. Los modelos se descargan durante la compilación y forman parte del APK; en el primer uso se extraen a una carpeta privada.

## Probar en un teléfono
- Android 8.0 (API 26) o posterior, CPU ARM64; también x86_64 para emulador.
- Recomendamos 4 GB de RAM o más y al menos 800 MB de espacio libre. El tamaño del APK es considerable debido a los modelos.
- Desde GitHub Actions, abre la ejecución de **Compilar VozLocal Android** en la rama android-mvp y descarga el artefacto **VozLocal-Android-prueba** al completarse.
- Extrae el ZIP y copia el APK al teléfono. Android puede pedir autorizar la instalación desde la aplicación que abre ese archivo. No desactives Play Protect; instala únicamente el APK de este repositorio que hayas verificado.
- Abre VozLocal, activa el modo avión para la prueba, genera voz, guarda el WAV, vuelve a Audio a texto y transcribe el mismo archivo. Otorga permiso de micrófono si deseas grabar.
- APK de desarrollo firmado con una clave de depuración; no es una publicación en Play Store.

## Límites de esta primera versión
- Transcripción en español, inglés o portugués; generación en español latino.
- Hasta 3 minutos por archivo/grabación. Se procesan bloques de 24 segundos.
- Texto a audio: máximo 2.000 caracteres; WAV y velocidad de 0,5–2×.
- Formatos de entrada según decodificadores Android (WAV PCM, MP3, M4A/AAC habituales).
- No hay historial persistente ni subtítulos SRT todavía. La sesión y los resultados no exportados pueden perderse al cerrar la app. La precisión del modelo tiny es limitada, especialmente con voces superpuestas/ruido.
- El teléfono debe soportar la arquitectura incluida. Los tiempos dependen del procesador.

## Reproducir la compilación
JDK 17, Gradle 8.7, Android SDK 34 y herramientas de compilación 34.0.0. Desde esta carpeta:
```sh
bash scripts/prepare_models.sh
gradle :app:testDebugUnitTest :app:assembleDebug
```
APK: app/build/outputs/apk/debug/app-debug.apk. En un emulador o dispositivo conectado: gradle :app:connectedDebugAndroidTest.
Los modelos, la biblioteca AAR y APK no se guardan en Git, se preparan con el script.

## Terceros
Sherpa ONNX (https://github.com/k2-fsa/sherpa-onnx), ONNX Runtime, Whisper (https://github.com/openai/whisper) y voz Piper Ald mexicano (https://huggingface.co/rhasspy/piper-voices/tree/main/es/es_MX/ald/medium), datos eSpeak NG (https://github.com/espeak-ng/espeak-ng). Consulta los avisos y la licencia del modelo incluido; el directorio de voz incorpora su MODEL_CARD. Esta compilación es para prueba técnica; revisar obligaciones de distribución/licencias antes de publicarla comercialmente.
