using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using SI.Core;
using SI.Interop;

namespace WorldwideDynamicPotentialMenu {
    // Opt-in diagnostic only. Prefixes never suppress original methods, change arguments,
    // invoke a game operation or authorize a writer. Exact interop binaries required.
    internal static class SaveTrace {
        private const string Owner="worldwide.dynamicpotential.save-observer.1";
        private const BindingFlags Flags=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static;
        private static readonly object Gate=new object();
        private static bool attempted=false,active=false;
        private static long seq=0;
        private static string folder="",run="";
        private static readonly (string file,string hash)[] Pins={
            ("FM.UI.dll","f36d0fc718ed3bbfacb65b567fd6ddeb8b36be9c56f7c12c1d53b5369fb6250b"),
            ("SI.Core.dll","4e65a83278e805d28d44c67ea2f65bcafc6aae0d3dcfb099ca0580f22133211e"),
            ("SI.Interop.dll","5a7aaf90e90c37bd6cb417098b42b131df5c31ffc37ee908711779cb42f644c6"),
            ("SI.Bindable.dll","ed588014aec3c0316697d32d9b5ac1cba33a1aecab83621ae8572eac53c7bb7a"),
            ("SI.Bindable.Reference.Core.dll","6d3326ded810193e60e74b3a01975881cef4e27b8d0eaf4ca1a9288a3c5dd48b"),
            ("FM.GamePlugin.dll","ec17bc1233bbfb326ea58e7e69747d4da9083a8b338a8fb46279c7f654084ffa"),
            ("FM.GameSimulation.dll","7d6763b9f9a0772b245ff4b35ddbec6e94cabd37f8f43b999a92281d0550d3b1"),
        };
        private static string Hash(byte[] b)=>Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
        private static string FileHash(string p){using var s=File.OpenRead(p);using var h=SHA256.Create();return Convert.ToHexString(h.ComputeHash(s)).ToLowerInvariant();}
        private static object? Prop(object? o,string n){return o?.GetType().GetProperty(n,Flags)?.GetValue(o);}
        private static MethodInfo? Method(Type t,string n,int argc)=>t.GetMethods(Flags).FirstOrDefault(m=>m.Name==n&&!m.IsGenericMethod&&m.GetParameters().Length==argc);
        private static object? Zero(object? o,string n)=>o==null?null:Method(o.GetType(),n,0)?.Invoke(o,null);
        private static Type? Find(string n){
            foreach(var a in AppDomain.CurrentDomain.GetAssemblies())try{var t=a.GetType(n,false);if(t!=null)return t;}catch{}
            return null;
        }
        private static void Emit(string kind,object detail){
            // bounded log; no raw game strings, names or paths; no writes to saved games
            try{lock(Gate){if(seq>=512)return;var entry=new {schema=1,run,pid=Environment.ProcessId,seq=++seq,utc=DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(),kind,detail,native_save_identity_verified=false,native_lineage_verified=false,write_authorized=false,game_writes=0};File.AppendAllText(Path.Combine(folder,"wdp_eventos_guardado.jsonl"),JsonSerializer.Serialize(entry)+Environment.NewLine);}}catch{}
        }
        // A cursor is a snapshot of this diagnostic stream, not a game identity.
        internal static (string run,long seq)? Cursor(){
            lock(Gate){return active&&seq>0&&seq<512?(run,seq):null;}
        }
        // A bare extension is not a filename. Only match bare names against
        // a finite opt-in set of local save names; never hash arbitrary text.
        private static readonly HashSet<string> CandidateNames=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private static void PrepareCandidateNames(string root){
            CandidateNames.Clear();
            // Fixed disposable diagnostic names, including the next test copy.
            foreach(var name in new[]{"WDP_MODO_A.fm","WDP_MODO_B.fm","WDP_MODO_C.fm","WDP_DIAG_EVENTOS_A.fm","WDP_DIAG_EVENTOS_A2.fm"})CandidateNames.Add(name);
            try{
                using var doc=JsonDocument.Parse(File.ReadAllText(Path.Combine(root,"menu_config.json")));
                var dir=doc.RootElement.GetProperty("saves").GetString();
                if(String.IsNullOrEmpty(dir)||!Directory.Exists(dir))return;
                // Bound enumeration; no recursion, no reads of saved games here.
                foreach(var path in Directory.EnumerateFiles(dir,"*.fm",SearchOption.TopDirectoryOnly).Take(256)){
                    var name=Path.GetFileName(path);
                    if(!String.IsNullOrEmpty(name)&&name.Length<=255&&name.EndsWith(".fm",StringComparison.OrdinalIgnoreCase)&&name.Length>3)CandidateNames.Add(name);
                }
            }catch{}
        }
        private static object StringEvidence(string? s){
            if(String.IsNullOrWhiteSpace(s)||s.Length>1024||s.IndexOfAny(new[]{'\r','\n','\0'})>=0)return new {kind="string_redacted"};
            if(String.Equals(s,".fm",StringComparison.OrdinalIgnoreCase))return new {kind="fm_extension_only"};
            var name=Path.GetFileName(s.Replace('/','\\'));
            if(String.IsNullOrWhiteSpace(name)||String.Equals(name,".fm",StringComparison.OrdinalIgnoreCase))return new {kind="string_redacted"};
            if(name.EndsWith(".fm",StringComparison.OrdinalIgnoreCase)&&name.Length>3)return new {kind="fm_name_hash",sha256=Hash(Encoding.UTF8.GetBytes(name.ToLowerInvariant()))};
            // A match is a candidate name, not a confirmed path or native ID.
            var candidate=name+".fm";
            if(CandidateNames.Contains(candidate))return new {kind="fm_candidate_name_hash",sha256=Hash(Encoding.UTF8.GetBytes(candidate.ToLowerInvariant()))};
            return new {kind="string_redacted"};
        }
        private static object Typed(object? value){
            if(value==null||value.GetType().FullName!="SI.Core.TypedValue")return new {type="unavailable"};
            string type=Prop(Prop(value,"DataType"),"FullName") as string??"unknown";
            // Only inspect the exact string type already read successfully by History.cs.
            if(type=="System.String")return new {type,evidence=StringEvidence(Zero(value,"AsString") as string)};
            return new {type};
        }
        // A new Save As target does not exist when the observer starts. Observe a
        // hash only for the already validated six-key schema and explicit .fm field.
        // This is a separate, unverified diagnostic kind, NOT a path or native ID.
        private static object? StructuralNameEvidence(string? stem,string? extension){
            if(!String.Equals(extension,".fm",StringComparison.OrdinalIgnoreCase)||String.IsNullOrWhiteSpace(stem)||stem.Length>251||stem!=stem.Trim()||stem.EndsWith(".",StringComparison.Ordinal)||stem.EndsWith(".fm",StringComparison.OrdinalIgnoreCase)||stem.IndexOfAny(Path.GetInvalidFileNameChars())>=0||stem.IndexOfAny(new[]{'/', '\\', ':'})>=0||stem.Any(Char.IsControl))return null;
            return new {kind="fm_structural_name_hash",sha256=Hash(Encoding.UTF8.GetBytes((stem+".fm").ToLowerInvariant()))};
        }
        private static object RecordEvidence(Record? record){
            var fields=new List<object>();
            if(record==null||!(Prop(record,"Count") is int n)||n<0||n>64)return new {status="RECORD_UNAVAILABLE",fields};
            try{
                var en=Zero(record,"GetEnumerator");
                if(en==null)return new {status="ENUMERATOR_UNAVAILABLE",fields};
                var keys=new HashSet<uint>();int stemIndex=-1;string? stem=null,extension=null;bool exact=true;
                for(int i=0;i<n;i++){
                    if(!(Zero(en,"MoveNext") is bool more)||!more)return new {status="EARLY_END",fields};
                    var pair=Prop(en,"Current");var key=Prop(pair,"Key");var value=Prop(pair,"Value");
                    fields.Add(new {key=key is uint u?(uint?)u:null,index=i,value=Typed(value)});
                    if(!(key is uint k)||!keys.Add(k)){exact=false;continue;}
                    if(k==1818715758u||k==1129214285u){
                        if(value==null||value.GetType().FullName!="SI.Core.TypedValue"||(Prop(Prop(value,"DataType"),"FullName") as string)!="System.String"){exact=false;continue;}
                        var text=Zero(value,"AsString") as string;
                        if(k==1818715758u){stem=text;stemIndex=i;}else extension=text;
                    }
                }
                if(exact&&n==6&&stemIndex>=0&&keys.SetEquals(new uint[]{1818715758u,2037395809u,1718052462u,1094201376u,1129214285u,1131498817u})&&stem!=null&&!CandidateNames.Contains(stem+".fm")){
                    var evidence=StructuralNameEvidence(stem,extension);
                    if(evidence!=null)fields[stemIndex]=new {key=1818715758u,index=stemIndex,value=new {type="System.String",evidence}};
                }
                return new {status="RECORD_OBSERVED",count=n,fields};
            }catch(Exception e){return new {status="RECORD_READ_FAILED",error=e.GetBaseException().GetType().Name,fields};}
        }
        private static void LoadRequest(Record __0){if(!active)return;try{Emit("LOAD_REQUEST",RecordEvidence(__0));}catch{}}
        private static void SaveRequest(Record __0){if(!active)return;try{Emit("SAVE_REQUEST",RecordEvidence(__0));}catch{}}
        private static void LoadEvent(EventFromPlugin __0){CaptureEvent(__0,"load_handler");}
        private static void SaveEvent(EventFromPlugin __0){CaptureEvent(__0,"save_handler");}
        private static void CaptureEvent(EventFromPlugin e,string source){
            if(!active)return;
            try{if(!(Prop(e,"ID") is uint id)||!(id==10||id==15))return;
                Emit(id==10?"LOAD_COMPLETED_EVENT":"SAVE_COMPLETED_EVENT",new {source,id,value=Typed(Prop(e,"Value"))});
            }catch(Exception ex){Emit("EVENT_READ_FAILED",new {source,error=ex.GetBaseException().GetType().Name});}
        }
        // Harmony and HarmonyX can expose both the five-argument Patch overload and
        // the six-argument variant with an IL manipulator. Only recognize the exact
        // supported shapes; prefer the traditional overload when present. Never
        // select by reflection enumeration order or call an unknown overload.
        private static MethodInfo ResolvePatch(Type harmonyType,Type harmonyMethod){
            var candidates=harmonyType.GetMethods(Flags|BindingFlags.DeclaredOnly)
                .Where(m=>m.Name=="Patch"&&!m.IsStatic&&!m.IsGenericMethod).ToArray();
            foreach(var names in new[]{new[]{"original","prefix","postfix","transpiler","finalizer"},new[]{"original","prefix","postfix","transpiler","finalizer","ilmanipulator"}}){
                var matches=candidates.Where(m=>{
                    var ps=m.GetParameters();
                    if(ps.Length!=names.Length||ps[0].ParameterType!=typeof(MethodBase))return false;
                    for(int i=1;i<ps.Length;i++)if(ps[i].ParameterType!=harmonyMethod||!String.Equals(ps[i].Name,names[i],StringComparison.OrdinalIgnoreCase))return false;
                    return true;
                }).ToArray();
                if(matches.Length==1)return matches[0];
                if(matches.Length>1)throw new InvalidOperationException("Ambiguous exact Harmony.Patch signature");
            }
            throw new InvalidOperationException("No supported exact Harmony.Patch signature");
        }
        internal static void TryInstall(string root){
            if(attempted)return;
            var marker=Path.Combine(root,"wdp_observar_guardados.flag");
            if(!File.Exists(marker))return;
            // Wait for normal assembly loading; do not load a game assembly ourselves.
            var ui=Find("FM.UI.LoadGameHandlerModule");var save=Find("FM.UI.SaveGameHandlerModule");
            if(ui==null||save==null)return;
            attempted=true;folder=root;run=Guid.NewGuid().ToString("N");
            object? harmony=null;MethodInfo? undo=null;var installed=new List<(MethodBase original,MethodInfo prefix)>();
            string stage="verify_opt_in";string? hook=null;int? patchArity=null;
            string[] patchSignatures=Array.Empty<string>();
            try{
                if(File.ReadAllText(marker).Trim()!="DIAGNOSTIC_ONLY:"+FileHash(typeof(SaveTrace).Assembly.Location))throw new InvalidOperationException("Observer opt-in does not match this menu build");
                stage="prepare_candidate_names";PrepareCandidateNames(root);
                stage="verify_interop";
                var interop=Path.GetFullPath(Path.Combine(root,"..","..","interop"));
                foreach(var (file,hash) in Pins)if(FileHash(Path.Combine(interop,file))!=hash)throw new InvalidOperationException("Interop build mismatch");
                stage="resolve_harmony";
                var ht=Find("HarmonyLib.Harmony");var hm=Find("HarmonyLib.HarmonyMethod");
                if(ht==null||hm==null)throw new InvalidOperationException("Harmony unavailable");
                harmony=Activator.CreateInstance(ht,Owner)??throw new InvalidOperationException("Harmony unavailable");
                stage="resolve_patch";
                patchSignatures=ht.GetMethods(Flags|BindingFlags.DeclaredOnly).Where(m=>m.Name=="Patch").Select(m=>m.ToString()??"").OrderBy(x=>x,StringComparer.Ordinal).Take(20).ToArray();
                var patch=ResolvePatch(ht,hm);patchArity=patch.GetParameters().Length;
                stage="resolve_rollback";
                undo=ht.GetMethod("Unpatch",new[]{typeof(MethodBase),typeof(MethodInfo)})??throw new InvalidOperationException("No targeted rollback API");
                stage="resolve_targets";
                var nested=ui.GetNestedType("__c__DisplayClass28_0",Flags)??throw new InvalidOperationException("Load callback unavailable");
                var targets=new[]{(ui,"StartLoadingSave",typeof(Record),"LoadRequest"),(save,"DoSaveGame",typeof(Record),"SaveRequest"),(nested,"_Init_b__4",typeof(EventFromPlugin),"LoadEvent"),(save,"_Init_b__10_0",typeof(EventFromPlugin),"SaveEvent")};
                var resolved=new List<(MethodBase original,MethodInfo prefix)>();
                foreach(var (t,n,arg,prefix) in targets){
                    hook=t.FullName+"."+n;
                    var original=t.GetMethod(n,Flags,null,new[]{arg},null)??throw new InvalidOperationException("Exact hook unavailable");
                    if(original.ReturnType!=typeof(void))throw new InvalidOperationException("Unexpected return type");
                    var pre=typeof(SaveTrace).GetMethod(prefix,Flags,null,new[]{arg},null)??throw new InvalidOperationException("Prefix unavailable");
                    resolved.Add((original,pre));
                }
                stage="attach_hooks";
                foreach(var item in resolved){
                    hook=item.original.DeclaringType?.FullName+"."+item.original.Name;
                    var args=new object?[patch.GetParameters().Length];args[0]=item.original;args[1]=Activator.CreateInstance(hm,item.prefix);
                    // Track before patch invocation in case backend throws after applying a detour.
                    installed.Add(item);patch.Invoke(harmony,args);
                }
                active=true;Emit("OBSERVER_ATTACHED",new {hooks=installed.Count,scope="diagnostic_only",patch_arity=patchArity,name_evidence_version=2,structural_name_evidence=1,candidate_names_count=CandidateNames.Count});
            }catch(Exception e){
                active=false;bool rollback=true;
                if(harmony!=null&&undo!=null)foreach(var item in installed.AsEnumerable().Reverse())try{undo.Invoke(harmony,new object[]{item.original,item.prefix});}catch{rollback=false;}
                Emit("OBSERVER_BLOCKED",new {error=e.GetBaseException().GetType().Name,reason=e is InvalidOperationException?e.Message:"backend_error",stage,hook,patch_arity=patchArity,patch_signatures=patchSignatures,rollback});
            }
        }
    }
}
