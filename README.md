# VozLocal 1.0 — Windows

**Aplicación de escritorio de audio a texto y texto a audio.** Una vez instalados los modelos y dependencias, funciona localmente sin conexión a Internet, cuentas ni APIs de pago.

## Instalación desde el código fuente (Windows 10/11, x64)

1. Descomprime toda la carpeta `VozLocal` en una ruta donde tengas permisos de escritura. Evita ejecutar dentro del ZIP.
2. Instala **Python 3.11 x64** desde https://www.python.org/downloads/windows/. Conserva el lanzador `py` durante la instalación.
3. Con Internet, ejecuta `instalar.bat`. Se crea un entorno virtual aislado, se instalan bibliotecas y se descargan el modelo Whisper base y la voz latina de México.
4. Al terminar, ejecuta `iniciar.bat`. Puedes desconectar Internet.
5. Si no abre, ejecuta `iniciar_diagnostico.bat` para ver el error.

El ZIP de código fuente **no contiene** Python, el ejecutable compilado ni los modelos neuronales. La primera preparación descarga dependencias y modelos. Reserva aproximadamente 3–5 GB de disco libre para instalar, más espacio para la compilación y archivos de audio. Los tamaños son estimados. Para modelos pequeños recomendamos al menos 8 GB de RAM y CPU moderna x64 con AVX2; la velocidad depende del procesador, duración y modelo. No requiere GPU para la configuración CPU. No se ha verificado en Windows ARM ni sistemas de 32 bits.

## Cómo usarla

Las capturas de la interfaz están en la carpeta `docs/`.

### Audio a texto
- Selecciona un archivo de audio/video o arrastra el archivo a la zona de entrada.
- También puedes grabar un WAV con el micrófono y detener la grabación.
- Elige idioma y modelo. Español está seleccionado por defecto; también existe detección automática.
- Presiona **Transcribir audio**. Corrige el resultado en el editor.
- Copia el texto, guárdalo como TXT UTF-8 o exporta los segmentos originales como subtítulos SRT.
- Si modificaste el texto, SRT conserva las marcas y textos originales; la aplicación avisa antes de exportar.
- Puedes enviar el texto a la pantalla de síntesis de voz.

### Texto a audio
- Escribe, pega o abre un TXT.
- Selecciona una voz y ajusta la velocidad (0.5–2×).
- Pulsa **Generar audio** para obtener un WAV PCM.
- Reproduce, pausa, busca una posición o guarda el WAV donde quieras.
- Los audios se generan en la voz seleccionada; la síntesis no traduce el texto. Utiliza una voz del idioma adecuado.

### Modelos adicionales
Ejecuta `instalar_modelos.bat` con Internet. Menú con base, small, tiny y tres voces.
También puedes hacerlo manualmente:
```bat
.venv\Scripts\python.exe descargar_modelos.py --whisper small --voices es_ES-davefx-medium
```
Después pulsa **Actualizar estado** en Configuración. El modelo de Whisper `tiny` suele ser más rápido, `base` equilibrado, `small` suele ser más preciso y más lento. La precisión y la naturalidad dependen de los modelos y del idioma.

### Historial y privacidad
La app guarda los trabajos localmente (SQLite) y los WAV generados en `%LOCALAPPDATA%\VozLocal`. Puedes desactivar los nuevos registros en Configuración y eliminar los existentes desde Historial. Las grabaciones de micrófono se guardan temporalmente; no se conservan en el historial como WAV de entrada. Una terminación forzada puede dejar temporales. No hay cifrado de la base de datos ni analítica integrada en esta app. Los archivos exportados son independientes.

## Preparar una instalación sin Internet en otro PC

En un equipo Windows x64 conectado, ejecuta `preparar_offline.bat` para descargar las ruedas de Python en `wheelhouse/` y los modelos recomendados en `models/`. Después copia el proyecto con ambas carpetas a un USB, **sin copiar .venv**. En el otro equipo Windows x64 con Python 3.11 instalado, ejecuta `instalar_sin_internet.bat` y después `iniciar.bat`. Si no tiene Python, guarda también el instalador oficial de Python 3.11 x64 en el USB desde un equipo conectado. Este método no descarga paquetes durante la instalación offline; el equipo de preparación debe ser compatible con el de destino. También puedes usar la carpeta portable generada al compilar.

## Construir un EXE portable en Windows

Después de instalar el proyecto:

1. Ejecuta `probar.bat` para las pruebas unitarias y prueba de integración real: genera voz local y luego transcribe el WAV mediante Whisper.
2. Ejecuta `compilar.bat`. Instala PyInstaller y crea `dist\VozLocal\VozLocal.exe` con sus dependencias y modelos en la carpeta.
3. Ejecuta el EXE desde esa carpeta y comprueba las dos funciones con Wi-Fi desactivado.
4. Copia **toda** la carpeta `dist\VozLocal` a otro equipo x64 compatible (no solo el EXE). El destinatario no necesita instalar Python ni descargar modelos si la compilación incluye los modelos. Si falta el runtime de Microsoft Visual C++, instálalo desde https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist.
5. Opcional: instala Inno Setup 6 (https://jrsoftware.org/isdl.php) y ejecuta `crear_instalador.bat` para generar `instalador\VozLocal-Setup-x64.exe`.

No se firma digitalmente el EXE; Windows puede mostrar una advertencia de archivo no reconocido. No desactives el antivirus. Revisa y valida el software antes de distribuirlo.

## Compilar con GitHub Actions

El workflow de `.github/workflows/windows.yml` se ejecuta al subir cambios a `main`: instala las dependencias, prueba la inferencia local, compila y prueba el EXE. En GitHub abre Actions y elige **Compilar VozLocal para Windows** para consultar el resultado. Para solicitar un ZIP portable, selecciona **Run workflow** (ejecución manual); el ZIP se adjunta únicamente en esas ejecuciones. Revisa las licencias de terceros antes de distribuir el binario. Requiere acceso a GitHub, cuotas de minutos/almacenamiento y acceso del runner a PyPI y Hugging Face.

## Arquitectura
- Interfaz Qt/PySide6, código Python 3.11.
- Faster-Whisper + CTranslate2, CPU int8, PyAV para descodificar audio; no se requiere instalar FFmpeg como programa independiente.
- Piper 1.9.2 + ONNX Runtime para voz.
- sounddevice/PortAudio para micrófono; Qt Multimedia para reproducción.
- QThread para procesamiento fuera del hilo de interfaz y cancelación cooperativa entre bloques.
- SQLite para historial; exportación TXT/SRT/WAV.
- Modelos disponibles en `models/` junto a la aplicación. `VOZLOCAL_MODELS` permite una ubicación alternativa. `VOZLOCAL_DATA` permite cambiar la ubicación de datos.
- No se realiza descarga automática durante inferencia. Cualquier descarga se hace explícitamente con scripts de instalación.

## Pruebas y diagnóstico

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe main.py --smoke-test
```

Si falta el modelo, la app indica «No instalado» en el selector. Ejecuta el instalador de modelos y pulsa actualizar. Si el micrófono no funciona, verifica permisos (Configuración de Windows > Privacidad y seguridad > Micrófono), dispositivo predeterminado y que no esté ocupado. La cancelación no interrumpe instantáneamente una operación nativa; espera al próximo bloque. Para archivos muy largos deja suficiente espacio y memoria. La transcripción de audio con ruido o lenguaje técnico puede cometer errores.

## Estado de entrega

Se entrega el código fuente, scripts de instalación, compilación, empaquetado y pruebas. Se han probado ambos motores reales en Linux, una integración de interfaz y 15 pruebas unitarias/interfaz. La resolución de las dependencias Windows x64 fue comprobada sin ejecutarlas. Los motores, el micrófono, la reproducción de sonido y el EXE deben validarse en Windows con los modelos instalados. Consulta `docs/PRUEBAS.md` para los resultados y límites. El entorno de creación de este código es Linux: no se ha generado ni ejecutado un EXE de Windows en este entorno. Consulta `TERCEROS.md` antes de distribuir.
