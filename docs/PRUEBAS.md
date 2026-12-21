# Verificación de VozLocal 1.0

## Entorno utilizado
Linux x86-64, CPython 3.12, PySide6 6.8.3, Faster-Whisper 1.2.1, Piper 1.9.2, PyAV 15.1.0. Los modelos se descargaron explícitamente y después se probaron con HF_HUB_OFFLINE=1 y las variables HTTP_PROXY, HTTPS_PROXY y ALL_PROXY apuntando a un puerto local no disponible.

## Resultados
- 15 pruebas unitarias y de interfaz: correctas.
- Resolución de dependencias Windows x64 / CPython 3.11: completada en modo de comprobación (pip dry-run con wheels Windows).
- Integración real en terminal: Piper sintetizó «Hola, esta es una prueba del programa de voz local.» a WAV; Faster-Whisper obtuvo «Hola, esta es una prueba del programa de voz local.»
- Integración real de interfaz Qt: se generó un WAV de aproximadamente 3.5 segundos, se cargó como entrada y se obtuvo «Ahora esta es una prueba del programa de voz local.» La primera palabra difirió de la original; demuestra una limitación natural de la transcripción. Se incluyen las capturas y el WAV de esa segunda prueba.
- Se detectó que PyAV 19 eliminó un parámetro que Faster-Whisper 1.2.1 utiliza. Se fijó av==15.1.0 y se repitieron exitosamente las pruebas.

## Pendiente en Windows físico
Ejecutar instalar.bat, iniciar.bat y probar.bat; probar el micrófono y el altavoz; compilar y ejecutar el EXE con compilar.bat; opcionalmente validar el instalador Inno Setup. El entorno Linux utilizado no cuenta con un micrófono y altavoz Windows ni permite ejecutar un EXE Windows. Las pruebas no certifican todos los formatos de audio, idiomas ni equipos.
