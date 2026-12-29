package pe.vozlocal.mobile

import android.Manifest
import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.view.Gravity
import android.view.View
import android.widget.*
import java.io.File
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val bg = Color.rgb(237,243,241)
    private val ink = Color.rgb(16,46,57)
    private val muted = Color.rgb(80,103,110)
    private val teal = Color.rgb(22,125,117)
    private val white = Color.WHITE
    private val worker = Executors.newSingleThreadExecutor()
    private lateinit var engines: LocalEngines
    private lateinit var main: LinearLayout
    private lateinit var modeButtons: List<Button>
    private lateinit var status: TextView
    private lateinit var progress: ProgressBar
    private lateinit var editor: EditText
    private var page = 0
    private var busy = false
    @Volatile private var recording = false
    private var recordActive = false
    private var recorded: FloatArray? = null
    private var audioUri: Uri? = null
    private var audioName = "Sin audio seleccionado"
    private var transcript = ""
    private var ttsText = ""
    private var speed = 1f
    private var selectedLanguage = 0
    private var generated: File? = null
    private var player: MediaPlayer? = null
    private var pendingExportText = ""
    private var pendingExportFile: File? = null
    private var destroyed = false
    private val languages = arrayOf("Español","English","Português")
    private val languageCodes = arrayOf("es","en","pt")
    companion object {
        private const val AUDIO_PICK = 11
        private const val SAVE_TEXT = 12
        private const val SAVE_WAV = 13
        private const val RECORD_PERMISSION = 14
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        engines = LocalEngines(applicationContext)
        window.statusBarColor = ink
        window.navigationBarColor = ink
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(bg) }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20),dp(16),dp(20),dp(14))
            setBackgroundColor(ink)
        }
        val titleRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        titleRow.addView(text("VozLocal",28,white,true), LinearLayout.LayoutParams(0,-2,1f))
        titleRow.addView(text("● SIN CONEXIÓN",12,Color.rgb(165,242,217),true))
        header.addView(titleRow)
        header.addView(text("Voz y transcripción en tu dispositivo",14,Color.rgb(198,217,224)))
        root.addView(header)
        val nav = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(dp(16),dp(12),dp(16),dp(4)) }
        modeButtons = listOf(button("Audio a texto",false){changePage(0)},button("Texto a audio",false){changePage(1)})
        modeButtons.forEachIndexed { i, b -> nav.addView(b,LinearLayout.LayoutParams(0,dp(46),1f).apply {if(i==1) marginStart=dp(8)}) }
        root.addView(nav)
        val scroll = ScrollView(this).apply { isFillViewport = true }
        main = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16),dp(10),dp(16),dp(18)) }
        scroll.addView(main,FrameLayout.LayoutParams(-1,-2))
        root.addView(scroll, LinearLayout.LayoutParams(-1,0,1f))
        val bottom = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16),dp(8),dp(16),dp(12)); setBackgroundColor(ink) }
        progress = ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true; indeterminateTintList = ColorStateList.valueOf(Color.rgb(165,242,217)); visibility = View.GONE
        }
        status = text("Listo · Modelos incluidos en el APK.",13,white)
        bottom.addView(progress, LinearLayout.LayoutParams(-1,dp(5)))
        bottom.addView(status)
        root.addView(bottom); setContentView(root); buildPage()
    }
    private fun dp(n:Int) = (n*resources.displayMetrics.density+.5f).toInt()
    private fun text(s:String,size:Int,color:Int,bold:Boolean=false) = TextView(this).apply {
        this.text=s; textSize=size.toFloat(); setTextColor(color)
        if(bold) setTypeface(null,Typeface.BOLD)
    }
    private fun shape(fill:Int,radius:Int=14,border:Int?=null) = GradientDrawable().apply {
        setColor(fill); cornerRadius=dp(radius).toFloat(); if(border!=null) setStroke(dp(1),border)
    }
    private fun button(label:String,primary:Boolean=true,click:()->Unit) = Button(this).apply {
        text=label; textSize=14f; isAllCaps=false
        setTextColor(if(primary)white else ink)
        background=shape(if(primary)teal else white,12,if(primary)null else Color.rgb(195,211,209))
        setPadding(dp(12),dp(8),dp(12),dp(8)); minimumHeight=dp(46); minHeight=dp(46)
        setOnClickListener { click() }
    }
    private fun LinearLayout.addSpace(n:Int=10) { addView(View(this@MainActivity),LinearLayout.LayoutParams(-1,dp(n))) }
    private fun section(title:String,sub:String?=null): LinearLayout {
        val panel=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; background=shape(white,18); setPadding(dp(16),dp(14),dp(16),dp(16)) }
        panel.addView(text(title,18,ink,true))
        if(sub!=null){panel.addSpace(4);panel.addView(text(sub,13,muted))}
        panel.addSpace(12);main.addView(panel,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(12)})
        return panel
    }
    private fun row(panel:LinearLayout,vararg buttons:Button){
        val r=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL}
        buttons.forEachIndexed{i,b->r.addView(b,LinearLayout.LayoutParams(0,-2,1f).apply{if(i>0)marginStart=dp(8)})}
        panel.addView(r)
    }
    private fun addEditor(panel:LinearLayout,initial:String,hintText:String){
        editor=EditText(this).apply {
            setText(initial);hint=hintText;textSize=16f;setTextColor(ink);setHintTextColor(muted)
            background=shape(bg,12,Color.rgb(211,224,221));setPadding(dp(12),dp(10),dp(12),dp(10))
            gravity=Gravity.TOP or Gravity.START
            inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE or android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            minLines=5;maxLines=9;isEnabled=!busy && !recordActive
        }
        panel.addView(editor,LinearLayout.LayoutParams(-1,-2))
    }
    private fun rememberEditor(){if(::editor.isInitialized){if(page==0)transcript=editor.text.toString() else ttsText=editor.text.toString()}}
    private fun changePage(next:Int){
        if(busy||recordActive||page==next)return
        rememberEditor();stopPlayback();page=next;buildPage()
    }
    private fun buildPage(){
        main.removeAllViews()
        modeButtons.forEachIndexed{i,b->
            b.background=shape(if(i==page)teal else white,12,if(i==page)null else Color.rgb(195,211,209))
            b.setTextColor(if(i==page)white else ink);b.isEnabled=!busy&&!recordActive
        }
        if(page==0){
            val source=section("Selecciona el audio","Micrófono o archivo local · máximo 3 minutos.")
            source.addView(text(audioName,15,ink,true));source.addSpace(10)
            val pick=button("Abrir audio",false){chooseAudio()}.apply{isEnabled=!busy&&!recordActive}
            val rec=button(if(recordActive)"Detener grabación" else "Grabar",!recordActive){
                if(recordActive)recording=false else requestRecording()
            }.apply{isEnabled=!busy}
            row(source,pick,rec);source.addSpace(12);source.addView(text("Idioma",13,muted,true))
            val spinner=Spinner(this).apply{
                adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,languages)
                setSelection(selectedLanguage);isEnabled=!busy&&!recordActive
                onItemSelectedListener=object:AdapterView.OnItemSelectedListener{
                    override fun onItemSelected(p:AdapterView<*>?,v:View?,position:Int,id:Long){selectedLanguage=position}
                    override fun onNothingSelected(parent:AdapterView<*>?){}
                }
            }
            source.addView(spinner,LinearLayout.LayoutParams(-1,dp(44)));source.addSpace(6)
            source.addView(button("Transcribir audio"){transcribe()}.apply{isEnabled=!busy&&!recordActive&&(recorded!=null||audioUri!=null)})
            val result=section("Transcripción","Edita el texto antes de exportar.")
            addEditor(result,transcript,"El texto aparecerá aquí…");result.addSpace(10)
            row(result,button("Copiar",false){copy(editor.text.toString())}.apply{isEnabled=!busy&&!recordActive},
                button("Guardar TXT",false){exportText()}.apply{isEnabled=!busy&&!recordActive})
            result.addSpace(8)
            result.addView(button("Enviar a texto a audio",false){rememberEditor();ttsText=transcript;changePage(1)}.apply{isEnabled=!busy&&!recordActive})
        }else{
            val input=section("Escribe el texto","Voz en español latino incluida. Máximo 2.000 caracteres.")
            addEditor(input,ttsText,"Escribe o pega una frase…");input.addSpace(12)
            val speedLabel=text("Velocidad · ${"%.2f".format(Locale.US,speed)}×",14,ink,true)
            input.addView(speedLabel)
            input.addView(SeekBar(this).apply{
                max=15;progress=((speed-.5f)*10).toInt();isEnabled=!busy
                setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                    override fun onProgressChanged(s:SeekBar?,p:Int,user:Boolean){speed=.5f+p/10f;speedLabel.text="Velocidad · ${"%.2f".format(Locale.US,speed)}×"}
                    override fun onStartTrackingTouch(s:SeekBar?){}
                    override fun onStopTrackingTouch(s:SeekBar?){}
                })
            })
            input.addSpace(8);input.addView(button("Generar voz local"){synthesize()}.apply{isEnabled=!busy})
            val out=section("Audio generado",if(generated?.isFile==true)"WAV listo para reproducir o guardar." else "Genera la voz para activar estas opciones.")
            row(out,button("Reproducir",false){play()}.apply{isEnabled=!busy&&generated?.isFile==true},
                button("Detener",false){stopPlayback()}.apply{isEnabled=!busy&&generated?.isFile==true})
            out.addSpace(10);out.addView(button("Guardar WAV"){exportWav()}.apply{isEnabled=!busy&&generated?.isFile==true})
        }
    }
    private fun showStatus(s:String){if(!destroyed)status.text=s}
    private fun ui(block:()->Unit)=runOnUiThread{if(!destroyed)block()}
    private fun busyTask(label:String,task:()->Unit){
        if(busy||recordActive)return
        rememberEditor();stopPlayback();busy=true;progress.visibility=View.VISIBLE;showStatus(label);buildPage()
        worker.execute{
            try{task()}catch(e:Exception){ui{showStatus("Error: ${e.message?:e.javaClass.simpleName}")}}
            catch(e:LinkageError){ui{showStatus("Motor no compatible: ${e.message}")}}
            finally{ui{busy=false;progress.visibility=View.GONE;buildPage()}}
        }
    }
    private fun chooseAudio(){
        if(busy||recordActive)return
        rememberEditor()
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply{type="audio/*";addCategory(Intent.CATEGORY_OPENABLE)},AUDIO_PICK)
    }
    override fun onActivityResult(request:Int,result:Int,data:Intent?){
        super.onActivityResult(request,result,data)
        val uri=data?.data?:return
        if(result!=RESULT_OK)return
        when(request){
            AUDIO_PICK->{
                audioUri=uri;recorded=null
                audioName=runCatching{contentResolver.query(uri,arrayOf(OpenableColumns.DISPLAY_NAME),null,null,null)?.use{if(it.moveToFirst())it.getString(0)else null}}.getOrNull()?:"Archivo de audio"
                rememberEditor();buildPage();showStatus("Audio seleccionado. Pulsa Transcribir audio.")
            }
            SAVE_TEXT->{val value=pendingExportText;busyTask("Guardando texto…"){
                contentResolver.openOutputStream(uri,"w")?.bufferedWriter(Charsets.UTF_8)?.use{it.write(value)}?:error("No se pudo abrir el destino.")
                ui{showStatus("Archivo TXT guardado.")}
            }}
            SAVE_WAV->{val file=pendingExportFile?:return;busyTask("Guardando audio…"){
                contentResolver.openOutputStream(uri,"w")?.use{out->file.inputStream().use{it.copyTo(out)}}?:error("No se pudo abrir el destino.")
                ui{showStatus("Archivo WAV guardado.")}
            }}
        }
    }
    private fun requestRecording(){
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),RECORD_PERMISSION)
        else startRecording()
    }
    override fun onRequestPermissionsResult(requestCode:Int,permissions:Array<out String>,results:IntArray){
        super.onRequestPermissionsResult(requestCode,permissions,results)
        if(requestCode==RECORD_PERMISSION){if(results.firstOrNull()==PackageManager.PERMISSION_GRANTED)startRecording()
        else showStatus("Permiso de micrófono denegado. Puedes abrir un archivo.")}
    }
    @android.annotation.SuppressLint("MissingPermission")
    private fun startRecording(){
        if(busy||recordActive)return
        rememberEditor();stopPlayback();recordActive=true;recording=true;showStatus("Grabando…");buildPage()
        worker.execute{
            var recorder:AudioRecord?=null
            try{
                val rate=AudioMath.RATE
                val bufferSize=AudioRecord.getMinBufferSize(rate,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)
                require(bufferSize>0){"El micrófono no admite este formato."}
                val device=AudioRecord(MediaRecorder.AudioSource.MIC,rate,AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,maxOf(bufferSize*2,rate)).also{recorder=it}
                check(device.state==AudioRecord.STATE_INITIALIZED){"No se pudo iniciar el micrófono."}
                device.startRecording()
                val collector=FloatCollector(rate*AudioMath.MAX_SECONDS);val buffer=ShortArray(1600);var last=-1
                while(recording&&collector.size<rate*AudioMath.MAX_SECONDS){
                    val len=device.read(buffer,0,minOf(buffer.size,rate*AudioMath.MAX_SECONDS-collector.size))
                    check(len>=0){"La grabación se interrumpió."}
                    for(i in 0 until len)collector.add(buffer[i]/32768f)
                    val elapsed=collector.size/rate
                    if(elapsed!=last){last=elapsed;ui{showStatus("Grabando · ${elapsed/60}:${"%02d".format(elapsed%60)}")}}
                }
                val samples=collector.array();require(samples.size>=rate/4){"La grabación es demasiado corta."}
                ui{recorded=samples;audioUri=null;audioName="Grabación · ${samples.size/rate} s";showStatus("Grabación lista para transcribir.")}
            }catch(e:Exception){ui{showStatus("Error de grabación: ${e.message}")}}
            finally{recording=false;runCatching{recorder?.stop()};runCatching{recorder?.release()};ui{recordActive=false;buildPage()}}
        }
    }
    private fun transcribe(){
        val uri=audioUri;val mic=recorded;val language=languageCodes[selectedLanguage]
        busyTask("Preparando transcripción…"){
            val samples=mic?:AudioInput.decode(applicationContext,uri?:error("Elige un archivo.")){s->ui{showStatus(s)}}
            val result=engines.transcribe(samples,language){s->ui{showStatus(s)}}
            ui{transcript=result;showStatus(if(result.isBlank())"No se detectó voz clara." else "Transcripción terminada.")}
        }
    }
    private fun synthesize(){
        val value=editor.text.toString().trim()
        if(value.isBlank()||value.length>2000){showStatus("Escribe entre 1 y 2.000 caracteres.");return}
        val chosenSpeed=speed
        busyTask("Preparando voz…"){
            val file=File(cacheDir,"voz-${System.currentTimeMillis()}.wav")
            try{engines.synthesize(value,chosenSpeed,file){s->ui{showStatus(s)}}
                ui{generated?.delete();generated=file;showStatus("Audio generado correctamente.")}
            }catch(e:Throwable){file.delete();throw e}
        }
    }
    private fun play(){
        val file=generated?:return
        stopPlayback()
        try{
            val local=MediaPlayer();player=local
            local.setDataSource(file.absolutePath)
            local.setOnCompletionListener{stopPlayback();showStatus("Reproducción finalizada.")}
            local.setOnErrorListener{_,_,_->stopPlayback();showStatus("No se pudo reproducir el WAV.");true}
            local.prepare();local.start();showStatus("Reproduciendo voz…")
        }catch(e:Exception){stopPlayback();showStatus("No se pudo reproducir: ${e.message}")}
    }
    private fun stopPlayback(){player?.let{runCatching{it.release()}};player=null}
    private fun copy(value:String){
        if(value.isBlank()){showStatus("No hay texto para copiar.");return}
        (getSystemService(CLIPBOARD_SERVICE)as ClipboardManager).setPrimaryClip(ClipData.newPlainText("VozLocal",value));showStatus("Texto copiado.")
    }
    private fun exportText(){
        val value=editor.text.toString()
        if(value.isBlank()){showStatus("No hay texto para guardar.");return}
        pendingExportText=value
        startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{
            type="text/plain";addCategory(Intent.CATEGORY_OPENABLE);putExtra(Intent.EXTRA_TITLE,"transcripcion.txt")},SAVE_TEXT)
    }
    private fun exportWav(){
        pendingExportFile=generated?:return
        startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{
            type="audio/wav";addCategory(Intent.CATEGORY_OPENABLE);putExtra(Intent.EXTRA_TITLE,"vozlocal.wav")},SAVE_WAV)
    }
    override fun onStop(){super.onStop();recording=false;stopPlayback()}
    override fun onDestroy(){destroyed=true;recording=false;stopPlayback();worker.shutdown();super.onDestroy()}
}
