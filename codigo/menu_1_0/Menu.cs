using System;
using System.IO;
using System.Text;
using System.Reflection;
using System.Linq;
using System.Text.Json;
using System.Collections.Generic;
using System.Diagnostics;
using BepInEx;
using BepInEx.Unity.IL2CPP;
using UnityEngine;
using UnityEngine.UIElements;

namespace WorldwideDynamicPotentialMenu {
    [BepInPlugin("worldwide.dynamicpotential.menu", "Worldwide Dynamic Potential Menu (candidate, read-only)", "1.0.0")]
    public sealed class Plugin : BasePlugin {
        public override void Load() {
            Menu.Folder=Path.Combine(Paths.PluginPath,"FM27WDPMenu");
            Directory.CreateDirectory(Menu.Folder);
            AddComponent<Menu>();
            DynamicPotentialDiagnostic.Probe.Folder=Menu.Folder;
            AddComponent<DynamicPotentialDiagnostic.Probe>();
            Log.LogInfo("WDP menu preview; game writes disabled.");
        }
    }
    public sealed class Menu : MonoBehaviour {
        public Menu(IntPtr ptr):base(ptr){}
        internal static string Folder="";
        private const BindingFlags Flags=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static|BindingFlags.Instance;
        private DateTime next=DateTime.MinValue,nextStart=DateTime.MinValue;
        private static (ulong loads,ulong obj,ulong begin,ulong end)? current;
        private static string nonce="";
        private VisualElement? owner,panel;
        private Button? launcher;
        private readonly List<Button> tabs=new List<Button>();
        private int section=0;
        private static readonly string[] Sections={"Inicio","Temporada","Historial","Ajustes","Diagnóstico"};
        private Label? status,details;
        private Button? toggle;
        private bool expanded=false;
        private string lastError="";
        private Process? worker;
        private bool identityMetadataDone=false;
        private static string P(string name)=>Path.Combine(Folder,name);
        private static long Now()=>DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        private void Publish(string name,object value){var path=P(name);File.WriteAllText(path+".tmp",JsonSerializer.Serialize(value));File.Move(path+".tmp",path,true);}
        private void LogError(Exception e){string msg=e.GetBaseException().Message;if(msg==lastError)return;lastError=msg;try{File.AppendAllText(P("menu_error.log"),DateTime.UtcNow.ToString("O")+" "+msg+Environment.NewLine);}catch{}}
        private void Session(){
            var before=SaveTrace.Cursor();
            try{var s=ReadSession();if(current==null||current.Value!=s){current=s;nonce=Guid.NewGuid().ToString("N");}}
            catch(Exception e){current=null;nonce="";try{File.Delete(P("menu_sesion.json"));}catch{}LogError(e);return;}
            // A sharing collision publishing the heartbeat is not a native session change.
            var after=SaveTrace.Cursor();
            // Publish a cursor only if no diagnostic event occurred during the session read.
            // This relates two observations, not the native identity of a saved game.
            object? observer_cursor=before.HasValue&&after.HasValue&&before.Value==after.Value?new {run=after.Value.run,seq=after.Value.seq}:null;
            try{Publish("menu_sesion.json",new {schema=1,pid=Environment.ProcessId,nonce,loads=current!.Value.loads,utc=Now(),observer_cursor});}
            catch(Exception e){LogError(e);}
        }
        // Candidate API metadata ONLY. No native getter, method invocation, field
        // value, patch, or game save/load operation. This cannot identify a career.
        private void CaptureIdentityMetadata(){
            if(identityMetadataDone||current==null)return;
            var assemblies=AppDomain.CurrentDomain.GetAssemblies().Where(a=>{
                var n=a.GetName().Name??"";
                return n.StartsWith("FM.",StringComparison.Ordinal)||n.StartsWith("SI.",StringComparison.Ordinal);
            }).OrderBy(a=>a.GetName().Name).ToArray();
            if(!assemblies.Any(a=>a.GetName().Name=="FM.UI"))return;
            identityMetadataDone=true;
            try{
                var matches=new List<Type>();var errors=new List<string>();
                foreach(var a in assemblies){
                    Type[] types;
                    try{types=a.GetTypes();}
                    catch(ReflectionTypeLoadException e){types=e.Types.OfType<Type>().ToArray();errors.Add((a.GetName().Name??"")+": partial metadata");}
                    catch(Exception){errors.Add((a.GetName().Name??"")+": metadata unavailable");continue;}
                    matches.AddRange(types.Where(t=>Has(t.Name,"SaveGame","GameSave","SaveLoad","LoadSave","LoadGame","GameLoad","SaveFile","GameFile","AutoSave","CareerSession","CareerManager","GameSession")));
                }
                const int maxTypes=150,maxMembers=100;
                var entries=new List<object>();
                foreach(var t in matches.OrderBy(x=>x.FullName).Take(maxTypes)){
                    try{
                        var members=t.GetMembers(Flags|BindingFlags.DeclaredOnly).Where(m=>
                            (m is PropertyInfo||m is MethodInfo||m is FieldInfo||m is EventInfo)&&!m.Name.StartsWith("Native",StringComparison.Ordinal)).OrderBy(m=>m.Name).ToArray();
                        var items=members.Take(maxMembers).Select(m=>{var sig=Clean(m.ToString());return new {kind=m.MemberType.ToString(),name=m.Name,signature=sig.Substring(0,Math.Min(sig.Length,600))};}).ToArray();
                        entries.Add(new {assembly=t.Assembly.GetName().Name,type=t.FullName,member_count=members.Length,truncated=members.Length>maxMembers,members=items});
                    }catch(Exception){errors.Add((t.FullName??t.Name)+": member metadata unavailable");}
                }
                Publish("wdp_identidad_api.json",new {schema=1,status="API_METADATA_ONLY",pid=Environment.ProcessId,utc=Now(),loads=current.Value.loads,
                    assemblies=assemblies.Select(a=>new {name=a.GetName().Name,version=a.GetName().Version?.ToString()}).ToArray(),
                    candidates_found=matches.Count,truncated=matches.Count>maxTypes,candidates=entries,errors,
                    native_save_identity_verified=false,native_lineage_verified=false,write_authorized=false,game_writes=0});
            }catch(Exception e){LogError(e);}
        }
        private void StartWorker(){
            if(current==null||DateTime.UtcNow<nextStart)return;
            if(worker!=null&&!worker.HasExited)return;
            nextStart=DateTime.UtcNow.AddSeconds(30);
            if(!File.Exists(P("menu_config.json")))return;
            using var doc=JsonDocument.Parse(File.ReadAllText(P("menu_config.json")));var c=doc.RootElement;
            string python=c.GetProperty("python").GetString()??"",saves=c.GetProperty("saves").GetString()??"",probe=c.GetProperty("probe").GetString()??"";
            string payload=P("wdp1_candidate");
            string bridge=Path.Combine(payload,"menu","menu_bridge.py"),engine=Path.Combine(payload,"engine");
            if(!File.Exists(python)||!File.Exists(probe)||!Directory.Exists(saves)||!File.Exists(bridge)||!Directory.Exists(engine)||!File.Exists(P("carreras.sqlite3")))throw new IOException("Configuracion local incompleta");
            var psi=new ProcessStartInfo(python){UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Folder};
            foreach(var arg in new[]{bridge,"--folder",Folder,"--db",P("carreras.sqlite3"),"--saves",saves,"--probe",probe,"--pid",Environment.ProcessId.ToString(),"--engine",engine})psi.ArgumentList.Add(arg);
            worker=Process.Start(psi);
        }
        private static JsonElement? Envelope(){
            try{
                using var f=new FileStream(P("menu_estado.json"),FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete);
                using var doc=JsonDocument.Parse(f);return doc.RootElement.Clone();
            }catch(IOException){return null;}catch(JsonException){return null;}catch(UnauthorizedAccessException){return null;}
        }
        private static string StatusOf(JsonElement? e){
            return e.HasValue && e.Value.ValueKind==JsonValueKind.Object && e.Value.TryGetProperty("status",out var v)&&v.ValueKind==JsonValueKind.String?v.GetString()??"":"WAITING_SESSION";
        }
        private static bool ValidView(JsonElement s,long ttl){
            try{
                if(current==null||StatusOf(s)!="KNOWN_STATE_READ_ONLY")return false;
                if(s.GetProperty("schema").GetInt32()!=1||s.GetProperty("pid").GetInt32()!=Environment.ProcessId||s.GetProperty("nonce").GetString()!=nonce||s.GetProperty("loads").GetUInt64()!=current.Value.loads)return false;
                foreach(var k in new[]{"write_authorized","ui_authorized","native_save_identity_verified","season_closure_verified"})if(s.GetProperty(k).ValueKind!=JsonValueKind.False)return false;
                long age=Now()-s.GetProperty("observed_utc").GetInt64();return age>=0&&age<=ttl;
            }catch{return false;}
        }
        private static JsonElement? State(){
            var s=Envelope();return s.HasValue&&ValidView(s.Value,180)?s:null;
        }
        private static JsonElement? DisplayState(JsonElement? envelope){
            if(!envelope.HasValue)return null;
            var e=envelope.Value;string code=StatusOf(e);
            if(code=="KNOWN_STATE_READ_ONLY")return ValidView(e,600)?e:null;
            if(code!="CHECKING"&&code!="WAITING_SESSION"&&code!="WAITING_OR_READ_FAILED")return null;
            return e.TryGetProperty("last_read_only",out var previous)&&ValidView(previous,600)?previous:(JsonElement?)null;
        }
        private static string Diagnostic(string code){
            switch(code){
                case "CHECKING":return "Revalidando sesión y guardados";
                case "WAITING_SESSION":return "Esperando señal de sesión";
                case "WAITING_OR_READ_FAILED":return "Lectura temporalmente fallida";
                case "UNRESOLVED_FILES":return "Hay guardados sin resolver";
                case "AMBIGUOUS_SAVED_POPULATION":return "Varios guardados coincidentes";
                case "UNREGISTERED_POPULATION_CANDIDATE":return "Guardado no registrado";
                case "NO_SAVED_POPULATION_MATCH":return "No coincide ningún guardado";
                case "KNOWN_STATE_READ_ONLY":return "Datos pendientes de renovar";
                case "STOPPED":return "Lector detenido";
                default:return code;
            }
        }
        internal static JsonElement? HistoryState(){
            try{if(current==null || current.Value!=ReadSession())return null;return State();}catch{return null;}
        }
        private void Change(){
            try{Session();var state=State();if(state==null)return;var s=state.Value;
                Publish("menu_preferencia.json",new {schema=1,pid=Environment.ProcessId,nonce,loads=current!.Value.loads,utc=Now(),generation=s.GetProperty("generation").GetString(),career=s.GetProperty("career").GetString(),checkpoint=s.GetProperty("checkpoint").GetString(),enabled=!s.GetProperty("local_enabled").GetBoolean()});
                if(toggle!=null)toggle.SetEnabled(false);
            }catch(Exception e){LogError(e);}
        }
        // Only our own elements are styled; no native menu or skin is changed.
        private static StyleColor Ink(float r,float g,float b,float a=1f)=>new StyleColor(new Color(r,g,b,a));
        private static void Round(VisualElement e,float r){e.style.borderTopLeftRadius=r;e.style.borderTopRightRadius=r;e.style.borderBottomLeftRadius=r;e.style.borderBottomRightRadius=r;}
        private static void Paint(Button b,bool selected){
            b.style.backgroundColor=selected?Ink(.13f,.34f,.31f):Ink(.13f,.19f,.27f);
            b.style.color=selected?Ink(.73f,1f,.88f):Ink(.90f,.93f,.97f);
            b.style.borderTopWidth=0;b.style.borderRightWidth=0;b.style.borderBottomWidth=0;b.style.borderLeftWidth=0;
            Round(b,5);b.style.marginTop=2;b.style.marginBottom=2;b.style.marginLeft=2;b.style.marginRight=2;
            b.style.paddingLeft=5;b.style.paddingRight=5;b.style.paddingTop=3;b.style.paddingBottom=3;b.style.fontSize=12;
        }
        private static Button MakeButton(string text,Action action){var b=new Button((Il2CppSystem.Action)action);b.text=text;Paint(b,false);return b;}
        private static Label MakeLabel(string text,float size){var l=new Label();l.text=text;l.style.color=Ink(.90f,.93f,.97f);l.style.fontSize=size;l.style.whiteSpace=WhiteSpace.Normal;l.style.marginTop=3;l.style.marginBottom=3;return l;}
        private void Place(){
            if(owner==null||panel==null||launcher==null)return;
            float h=owner.layout.height;if(!float.IsFinite(h)||h<400)return;
            // Reserve room below the launcher for the longest section. Keep off the top toolbar.
            float y=Math.Max(8f,Math.Min(h*.42f,h-320f));
            launcher.style.top=y;panel.style.top=y;
        }
        private void Attach(){
            var roots=CollectRoots(new StringBuilder());var root=roots.Where(r=>float.IsFinite(r.layout.width)&&r.layout.width>=700&&float.IsFinite(r.layout.height)&&r.layout.height>=400).OrderByDescending(r=>r.layout.width*r.layout.height).FirstOrDefault();
            if(root==null)return;
            if(owner!=null&&owner.Pointer==root.Pointer&&panel!=null&&panel.parent!=null&&launcher!=null&&launcher.parent!=null){Place();return;}
            if(panel!=null&&panel.parent!=null)panel.RemoveFromHierarchy();
            if(launcher!=null&&launcher.parent!=null)launcher.RemoveFromHierarchy();
            owner=root;expanded=false;section=0;tabs.Clear();
            // Two independent elements. When closed the panel is display:none; no full-screen overlay.
            panel=new VisualElement();panel.name="wdp-panel-0933";panel.style.position=Position.Absolute;panel.style.left=48;panel.style.width=284;
            panel.style.backgroundColor=Ink(.07f,.11f,.17f,.99f);Round(panel,9);
            panel.style.paddingLeft=10;panel.style.paddingRight=10;panel.style.paddingTop=8;panel.style.paddingBottom=8;
            panel.style.display=DisplayStyle.None;
            var heading=MakeLabel("WDP  ·  POTENCIAL DINÁMICO",15);heading.style.color=Ink(.60f,.91f,.80f);panel.Add(heading);
            status=MakeLabel("",12);panel.Add(status);
            for(int start=0;start<Sections.Length;start+=3){
                var nav=new VisualElement();nav.style.flexDirection=FlexDirection.Row;
                for(int i=start;i<Math.Min(start+3,Sections.Length);i++){
                    int selected=i;var item=MakeButton(Sections[i],()=>{section=selected;Refresh();});item.style.flexGrow=1;item.style.height=27;tabs.Add(item);nav.Add(item);
                }
                panel.Add(nav);
            }
            details=MakeLabel("",13);details.style.marginTop=7;panel.Add(details);
            toggle=MakeButton("Cambiar preferencia",Change);toggle.style.height=30;panel.Add(toggle);
            panel.Add(MakeLabel("1.0 candidata  ·  Solo lectura",10));
            launcher=MakeButton("WDP",()=>{expanded=!expanded;if(expanded&&panel!=null)panel.BringToFront();Refresh();});
            launcher.name="wdp-launcher-0933";launcher.style.position=Position.Absolute;launcher.style.left=0;launcher.style.width=44;launcher.style.height=36;
            launcher.style.marginLeft=0;launcher.style.marginRight=0;launcher.style.marginTop=0;launcher.style.marginBottom=0;
            launcher.style.paddingLeft=0;launcher.style.paddingRight=0;launcher.style.fontSize=12;
            Place();root.Add(panel);root.Add(launcher);Refresh();
        }
        private static int CountOrZero(JsonElement e,string key)=>e.TryGetProperty(key,out var v)&&v.TryGetInt32(out int n)?n:0;
        private static string Number(JsonElement e,string key)=>e.GetProperty(key).GetInt32().ToString("N0",System.Globalization.CultureInfo.GetCultureInfo("es-ES"));
        private static string DateLabel(int d)=>$"{d%100:00}/{d/100%100:00}/{d/10000:0000}";
        private static void AppendAnnual(StringBuilder b,JsonElement s){
            if(!s.TryGetProperty("evaluation",out var e)||e.ValueKind!=JsonValueKind.Object||!e.TryGetProperty("annual_schedule",out var a)||a.ValueKind!=JsonValueKind.Object){b.AppendLine("Calendario anual pendiente de lectura");return;}
            if(!a.TryGetProperty("status",out var status)||status.ValueKind!=JsonValueKind.String)return;
            string code=status.GetString()??"";
            if(code=="WAITING_FIRST_ANNUAL_DATE"||code=="DATE_REACHED_READ_ONLY"){
                if(a.TryGetProperty("due_date",out var due)&&due.ValueKind==JsonValueKind.String&&DateTime.TryParseExact(due.GetString(),"yyyy-MM-dd",System.Globalization.CultureInfo.InvariantCulture,System.Globalization.DateTimeStyles.None,out var date))
                    b.AppendLine((code=="WAITING_FIRST_ANNUAL_DATE"?"Primera evaluación: ":"Ciclo pendiente: ")+date.ToString("dd/MM/yyyy"));
            }else if(code=="BLOCKED_DATE_POLICY")b.AppendLine("Calendario anual bloqueado");
        }
        private void Refresh(){
            if(panel==null||launcher==null||status==null||details==null||toggle==null)return;
            panel.style.display=expanded?DisplayStyle.Flex:DisplayStyle.None;Paint(launcher,expanded);
            // Paint resets margins, keep the dock flush with the edge.
            launcher.style.marginLeft=0;launcher.style.marginRight=0;launcher.style.marginTop=0;launcher.style.marginBottom=0;
            launcher.style.paddingLeft=0;launcher.style.paddingRight=0;
            if(!expanded)return;
            for(int i=0;i<tabs.Count;i++)Paint(tabs[i],i==section);
            var envelope=Envelope();string code=StatusOf(envelope);
            var fresh=envelope.HasValue&&ValidView(envelope.Value,180);
            var state=DisplayState(envelope);toggle.style.display=section==3?DisplayStyle.Flex:DisplayStyle.None;toggle.SetEnabled(fresh);
            if(state==null){status.text="Partida sin confirmar · solo lectura";details.text=Diagnostic(code)+".\nIdentidad nativa sin verificar.\nEscrituras bloqueadas.";toggle.text="Preferencia no disponible";return;}
            var s=state.Value;bool enabled=s.GetProperty("local_enabled").GetBoolean();status.text=s.GetProperty("label").GetString()+"\n"+(fresh?"Solo lectura · ":"Últimos datos · ")+DateLabel(s.GetProperty("date").GetInt32());
            var b=new StringBuilder();
            switch(section){
                case 0:
                    b.AppendLine("Jugadores activos: "+Number(s,"count"));b.AppendLine("Historial: "+Number(s,"history_count")+" evaluaciones");b.AppendLine("Preferencia local: "+(enabled?"activada":"desactivada"));b.AppendLine("Sin cambios automáticos en FM");AppendAnnual(b,s);break;
                case 1:
                    b.AppendLine("Evaluación anual · solo lectura");AppendAnnual(b,s);bool any=false;
                    foreach(var preview in s.GetProperty("preview").EnumerateArray().Take(3)){any=true;b.AppendLine(preview.GetProperty("season").GetString()+" · propuesta sin aplicar");}
                    if(!any)b.AppendLine("Ninguna propuesta registrada");
                    if(s.TryGetProperty("evaluation",out var evaluation)){
                        string es=evaluation.GetProperty("status").GetString();
                        if(es=="PREVIEW_CREATED"||es=="PREVIEW_CACHED"){
                            b.AppendLine("Previa automática: "+Number(evaluation,"evaluated")+" evaluados");
                            var pa=evaluation.GetProperty("metrics").GetProperty("delta_pa").GetProperty("distribution");
                            b.AppendLine("PA  +"+Number(pa,"up")+" / −"+Number(pa,"down"));
                            if(evaluation.TryGetProperty("annual_counts",out var annual)){
                                b.AppendLine("Calendario contrastado: "+(CountOrZero(annual,"NEW_PREVIEW_RESERVATION")+CountOrZero(annual,"SAME_PREVIEW")));
                                b.AppendLine("Pendientes calendario: "+CountOrZero(annual,"WAITING_CALENDAR"));
                            }
                            if(evaluation.TryGetProperty("scope_coverage",out var scope)&&scope.ValueKind==JsonValueKind.Object){
                                b.AppendLine("Divisiones con datos: "+Number(scope,"available")+" / "+Number(scope,"selected"));
                                if(scope.GetProperty("status").GetString()=="SCOPE_PARTIAL_OR_UNAVAILABLE")b.AppendLine("Alcance parcial; datos pendientes");
                            }
                            b.AppendLine("Sin aplicar cambios");
                        }else if(es=="DISABLED")b.AppendLine("Evaluación desactivada");
                        else if(es=="ALREADY_APPLIED_HISTORY")b.AppendLine("Temporada ya registrada");
                        else if(es=="WAITING_FIRST_ANNUAL_DATE")b.AppendLine("Aún no corresponde evaluar");
                        else if(es=="WAITING_REGISTERED_BASELINE")b.AppendLine("Falta guardado anual de referencia");
                        else if(es=="WAITING_MANUAL_SCOPE")b.AppendLine("Falta confirmar divisiones masculinas");
                        else if(es=="BLOCKED_DATE_POLICY")b.AppendLine("Calendario no válido; evaluación bloqueada");
                        else if(es=="BLOCKED_EXISTING_UNRESOLVED_TRANSACTION")b.AppendLine("Ensayo anterior pendiente de resolver");
                        else if(es=="BLOCKED_CYCLE_ALREADY_VERIFIED")b.AppendLine("Ciclo ya verificado en copia de prueba");
                        else if(es=="BLOCKED_RESULT_NOT_IN_LINEAGE")b.AppendLine("Rama sin resultado de ensayo verificado");
                        else if(es=="BLOCKED_COPY_LINK_REQUIRED")b.AppendLine("Falta vincular la copia verificada a la carrera");
                        else if(es=="BLOCKED_COPY_LEDGER_ERROR")b.AppendLine("Registro de copias no verificable");
                        else b.AppendLine("Previa pendiente de datos vinculados");
                    }
                    if(s.TryGetProperty("evaluation",out var evNative)&&evNative.TryGetProperty("native_preflight",out var nat)&&nat.TryGetProperty("status",out var natStatus)){
                        if(natStatus.GetString()=="ANNUAL_LIVE_PREFLIGHT_MATCH")b.AppendLine("Preflight nativo correcto: "+Number(nat,"targets")+" objetivos PA");
                        else if(natStatus.GetString()=="WAITING_NATIVE_READONLY_PACKAGE")b.AppendLine("Preflight nativo pendiente de instalación");
                        else b.AppendLine("Preflight nativo bloqueado");
                    }
                    b.Append("PA sin aplicar · no se modifica CA");break;
                case 2:
                    bool history=false;
                    foreach(var season in s.GetProperty("seasons").EnumerateArray().Take(2)){
                        history=true;b.AppendLine(season.GetProperty("season").GetString()+" · "+Number(season,"evaluated")+" evaluados");
                        b.AppendLine("CA  +"+Number(season,"ca_up")+" / −"+Number(season,"ca_down")+" / ="+Number(season,"ca_same"));
                        b.AppendLine("PA  +"+Number(season,"pa_up")+" / −"+Number(season,"pa_down")+" / ="+Number(season,"pa_same"));
                    }
                    if(!history)b.Append("Sin evaluaciones aplicadas");break;
                case 3:
                    b.AppendLine("Preferencia de esta carrera: "+(enabled?"activada":"desactivada"));b.Append("Solo cambia el registro local. No habilita escrituras en FM.");break;
                default:
                    b.AppendLine("Estado conocido contrastado");b.AppendLine("Candidata anual supervisada");b.AppendLine("Identidad nativa sin confirmar");b.AppendLine("Previa de solo lectura; escrituras bloqueadas");b.Append(s.TryGetProperty("history_visible",out var visible)?"Historial visual: "+visible.GetInt32().ToString("N0")+" registros":"Historial visual pendiente");break;
            }
            if(!fresh){long age=Now()-s.GetProperty("observed_utc").GetInt64();b.Insert(0,Diagnostic(code)+" · "+age+" s\nDatos anteriores, no confirmados ahora.\n");}
            details.text=b.ToString().TrimEnd();toggle.text=!fresh?"Preferencia en espera":enabled?"Desactivar preferencia":"Activar preferencia";
        }
        public void Update(){if(DateTime.UtcNow<next)return;next=DateTime.UtcNow.AddSeconds(3);try{SaveTrace.TryInstall(Folder);Session();StartWorker();CaptureIdentityMetadata();Attach();Refresh();}catch(Exception e){LogError(e);if(toggle!=null)toggle.SetEnabled(false);}}
        public void OnDestroy(){try{File.Delete(P("menu_sesion.json"));if(worker!=null&&!worker.HasExited)worker.Kill(true);}catch{}}
        private static List<VisualElement> CollectRoots(StringBuilder sb)
        {
                var roots = new List<VisualElement>();
                try {
                    foreach (var doc in Resources.FindObjectsOfTypeAll<UIDocument>())
                        if (doc != null && doc.rootVisualElement != null)
                            roots.Add(doc.rootVisualElement);
                    sb.AppendLine("UIDOCUMENT ROOTS " + roots.Count);
                } catch (Exception ex) { sb.AppendLine("UIDOCUMENT ERROR " + ex); }
                // Try the runtime panel registry as well: some FM panels have no UIDocument.
                try {
                    var asm = typeof(VisualElement).Assembly;
                    foreach (var t in Types(asm).Where(t => Has(t.Name, "UIElementsRuntimeUtility")))
                    {
                        var m = t.GetMethods(Flags).FirstOrDefault(m => m.IsStatic &&
                            m.Name == "GetSortedPlayerPanels" && m.GetParameters().Length == 0);
                        if (m == null) continue;
                        var list = m.Invoke(null, null);
                        if (list == null) continue;
                        var count = Convert.ToInt32(Get(list, "Count") ?? 0);
                        sb.AppendLine("RUNTIME PANELS " + count);
                        var item = list.GetType().GetProperty("Item", Flags);
                        if (item == null) continue;
                        for (int i = 0; i < Math.Min(count, 100); i++) {
                            var panel = item.GetValue(list, new object[] { i });
                            if (panel != null && Get(panel, "visualTree") is VisualElement root)
                                roots.Add(root);
                        }
                    }
                } catch (Exception ex) { sb.AppendLine("PANEL ERROR " + ex); }
            return roots;
        }

        private static Type[] Types(Assembly a)
        {
            try { return a.GetTypes(); }
            catch (ReflectionTypeLoadException e) { return e.Types.OfType<Type>().ToArray(); }
            catch { return Array.Empty<Type>(); }
        }

        private static bool Has(string? value, params string[] terms) =>
            value != null && terms.Any(t => value.IndexOf(t, StringComparison.OrdinalIgnoreCase) >= 0);
        private static object? Get(object o, string prop) =>
            o.GetType().GetProperty(prop, Flags)?.GetValue(o);

        private static string Clean(string? value) =>
            (value ?? "").Replace("\r", " ").Replace("\n", " ").Replace("\t", " ");

        private const ulong ImageSize=0x1849A000;
        [System.Runtime.InteropServices.DllImport("kernel32.dll",CharSet=System.Runtime.InteropServices.CharSet.Unicode)]
        private static extern IntPtr GetModuleHandle(string name);
        [System.Runtime.InteropServices.DllImport("kernel32.dll")]
        private static extern IntPtr GetCurrentProcess();
        [System.Runtime.InteropServices.DllImport("kernel32.dll",SetLastError=true)]
        private static extern bool ReadProcessMemory(IntPtr process,IntPtr address,[System.Runtime.InteropServices.Out] byte[] buffer,UIntPtr size,out UIntPtr read);
        private static byte[] ReadBytes(ulong addr,int length) {
            if(addr<0x10000 || addr>0x00007FFFFFFFFFFFUL-(ulong)length)throw new IOException("invalid pointer");
            var bytes=new byte[length];
            if(!ReadProcessMemory(GetCurrentProcess(),new IntPtr((long)addr),bytes,new UIntPtr((uint)length),out var n)||n.ToUInt64()!=(ulong)length)throw new IOException("native read unavailable");
            return bytes;
        }
        private static ulong U64(ulong addr)=>BitConverter.ToUInt64(ReadBytes(addr,8),0);
        private static uint U32(ulong addr)=>BitConverter.ToUInt32(ReadBytes(addr,4),0);
        private static bool InModule(ulong b,ulong p,ulong n)=>p>=b && n<=ImageSize && p-b<=ImageSize-n;
        private static (ulong loads,ulong obj,ulong begin,ulong end) ReadSession() {
            ulong b=(ulong)GetModuleHandle("game_plugin.dll").ToInt64();
            if(b==0 || U32(b)%65536!=0x5a4d)throw new IOException("module unavailable");
            uint pe=U32(b+0x3c);
            if(pe>0x10000 || U32(b+pe)!=0x4550 || U32(b+pe+8)!=0x6AFF57A2 || U32(b+pe+0x50)!=ImageSize)throw new IOException("different native build");
            ulong obj=U64(b+0x587C470), vt=U64(obj);
            if(!InModule(b,vt-8,16))throw new IOException("game object vtable");
            ulong loc=U64(vt-8);
            if(!InModule(b,loc,24)||U32(loc)!=1||U32(loc+4)!=0||U32(loc+20)!=loc-b)throw new IOException("game object locator");
            ulong desc=b+U32(loc+12)+16;
            if(!InModule(b,desc,32))throw new IOException("game object descriptor");
            string cls=Encoding.ASCII.GetString(ReadBytes(desc,32)).Split('\0')[0];
            if(cls!=".?AVGAME_UI@game_plugin@@" && cls!=".?AUGAME_UI@game_plugin@@")throw new IOException("unexpected game object class");
            ulong loads=U64(obj+0x100),begin=U64(b+0x587B8B8),end=U64(b+0x587B8C0);
            if(loads==0||begin<0x10000||end<=begin||(end-begin)%8!=0||(end-begin)/8>2000000)throw new IOException("no valid loaded player array");
            if(U64(b+0x587C470)!=obj||U64(obj+0x100)!=loads||U64(b+0x587B8B8)!=begin||U64(b+0x587B8C0)!=end)throw new IOException("session changed during read");
            return (loads,obj,begin,end);
        }

    }
}
