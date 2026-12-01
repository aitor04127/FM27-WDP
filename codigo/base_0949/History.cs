using System;
using System.IO;
using System.Text;
using System.Reflection;
using System.Linq;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Collections.Generic;
using BepInEx;
using BepInEx.Unity.IL2CPP;
using UnityEngine;
using UnityEngine.UIElements;

namespace DynamicPotentialDiagnostic
{
    public sealed class Probe : MonoBehaviour
    {
        public Probe(IntPtr ptr) : base(ptr) { }
        internal static string Folder = "";
        private DateTime next = DateTime.MinValue;
        private string lastStatus = "";
        private const BindingFlags Flags = BindingFlags.Public | BindingFlags.NonPublic |
            BindingFlags.Static | BindingFlags.Instance;

        public void Update()
        {
            if (DateTime.UtcNow < next) return;
            next = DateTime.UtcNow.AddSeconds(3);
            RefreshGate();
            try { AutoPreview(); }
            catch (Exception ex) { ReportStatus("AUTO ERROR: " + Clean(ex.GetBaseException().Message)); }
        }

        private void ReportStatus(string status)
        {
            if (status == lastStatus) return;
            lastStatus = status;
            try { File.AppendAllText(Path.Combine(Folder,"visual_auto.log"), DateTime.Now.ToString("O") + " " + status + Environment.NewLine); }
            catch { }
        }
        private void AutoPreview()
        {
            var sb = new StringBuilder();
            var seen = new HashSet<IntPtr>();
            int visited = 0;
            foreach(var root in CollectRoots(sb)) ScanPreview(root,false,0,ref visited,seen,sb);
            string status = string.Join(" | ",sb.ToString().Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries)
                .Where(x=>x.StartsWith("VISUAL PREVIEW",StringComparison.Ordinal) || x.StartsWith("DEMO ROW SIGNATURES",StringComparison.Ordinal) || x.Contains("ERROR")));
            ReportStatus(status.Length==0?"NO VISIBLE CAREER TABLE":status);
        }
        private static void ScanPreview(VisualElement e,bool career,int depth,ref int visited,HashSet<IntPtr> seen,StringBuilder sb)
        {
            if(e==null || depth>80 || visited>=40000 || !seen.Add(e.Pointer)) return;
            visited++;
            string name=e.name??"";
            career=career||name=="CareerStatsCard"||name=="CareerStats";
            if(career && (name=="StreamedTable-NotGoalkeeper" || name=="StreamedTable-Goalkeeper"))
            {
                // Ignore hidden and unresolved layouts, use only the table already built by FM.
                if(float.IsFinite(e.layout.width) && e.layout.width>0 && float.IsFinite(e.layout.height) && e.layout.height>0)
                    Preview(e,sb);
                return;
            }
            for(int i=0;i<e.childCount;i++) ScanPreview(e.ElementAt(i),career,depth+1,ref visited,seen,sb);
        }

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

        // Use the native IL2CPP wrapper type; never enumerate native style collections.
        private static object? Native(VisualElement e, string fullName)
        {
            var t = AppDomain.CurrentDomain.GetAssemblies().Select(a => a.GetType(fullName, false)).FirstOrDefault(t => t != null);
            if (t == null) return null;
            if (t.IsInstanceOfType(e)) return e;
            var m = e.GetType().GetMethods(Flags).FirstOrDefault(m => m.Name == "Cast" && m.IsGenericMethodDefinition && m.GetGenericArguments().Length == 1 && m.GetParameters().Length == 0);
            return m?.MakeGenericMethod(t).Invoke(e, null);
        }
        private static string Info(VisualElement e) => Clean(e.ToString());
        private static string Value(object? o, string prop)
        {
            if (o == null) return "<null>";
            try { return Clean(Get(o, prop)?.ToString()); }
            catch (Exception ex) { return "<error: " + Clean(ex.GetBaseException().Message) + ">"; }
        }
        private static void DescribeList(object? list, StringBuilder sb, string label, params string[] props)
        {
            if (list == null) { sb.AppendLine(label + " <null>"); return; }
            try {
                int count = Convert.ToInt32(Get(list, "Count"));
                sb.AppendLine(label + " COUNT " + count);
                var index = list.GetType().GetProperty("Item", Flags);
                if (index == null) { sb.AppendLine("NO INDEXER"); return; }
                for (int i = 0; i < Math.Min(count, 100); i++) {
                    var obj = index.GetValue(list, new object[] { i });
                    sb.Append(label + "[" + i + "] " + (props.Length == 0 ? Clean(obj?.ToString()) : ""));
                    foreach (var prop in props) sb.Append(" " + prop + "=" + Value(obj, prop));
                    sb.AppendLine();
                }
            } catch (Exception ex) { sb.AppendLine(label + " ERROR " + Clean(ex.GetBaseException().Message)); }
        }
        private static void FindTables(VisualElement e, StringBuilder sb, string path, bool career, int depth, ref int visited, ref int tables, HashSet<IntPtr> seen)
        {
            if (e == null || visited >= 40000 || depth > 80 || !seen.Add(e.Pointer)) return;
            visited++;
            try {
                var name = Clean(e.name);
                path += "/" + name;
                career = career || name == "CareerStatsCard" || name == "CareerStats";
                if (career && Info(e).StartsWith("StreamedTable ", StringComparison.Ordinal)) {
                    tables++;
                    sb.AppendLine("CAREER TABLE " + path + " " + Info(e));
                    try {
                        var table = Native(e, "SI.Bindable.StreamedTable");
                        if (table == null) sb.AppendLine("NATIVE TABLE CAST FAILED");
                        else {
                            sb.AppendLine("TABLE TYPE " + table.GetType().FullName);
                            foreach (var p in new[] {"ListItemCount", "m_itemsContainerKey", "m_columnsRootScopeKey", "m_loadedFactoryAsset", "m_streamedTableView", "m_columnHeaders"})
                                sb.AppendLine(p + "=" + Value(table,p));
                            DescribeList(Get(table,"m_columnIDs"),sb,"COLUMN ID");
                            DescribeList(Get(table,"m_columns"),sb,"COLUMN","ColumnID");
                            var factory = Get(table,"m_loadedFactoryAsset");
                            if (factory != null) {
                                sb.AppendLine("FACTORY TYPE " + factory.GetType().FullName + " NAME " + Value(factory,"name"));
                                foreach(var p in factory.GetType().GetProperties(Flags | BindingFlags.DeclaredOnly)) sb.AppendLine("FACTORY PROPERTY " + p);
                                DumpFactory(factory, sb);
                            }
                            var view = Get(table,"m_streamedTableView");
                            if (view != null) {
                                sb.AppendLine("VIEW " + Value(view,"SerialisedName"));
                                DescribeList(Get(view,"TableConfig"),sb,"VIEW COLUMN","ColumnID");
                            }
                        }
                    } catch (Exception ex) { sb.AppendLine("TABLE DETAILS ERROR " + Clean(ex.GetBaseException().Message)); }
                    int nodes = 0;
                    if (name == "StreamedTable-NotGoalkeeper" || name == "StreamedTable-Goalkeeper")
                        Preview(e, sb);
                    WalkTable(e,sb,0,ref nodes);
                    sb.AppendLine("END TABLE NODES " + nodes);
                    return;
                }
                for (int i = 0; i < e.childCount; i++) FindTables(e.ElementAt(i),sb,path,career,depth+1,ref visited,ref tables,seen);
            } catch (Exception ex) { sb.AppendLine("SEARCH ERROR " + Clean(ex.GetBaseException().Message)); }
        }

        // Read template values, not just signatures. No mutation of shared factory/view assets.
        private static void DumpFactory(object factory, StringBuilder sb)
        {
            try {
                var arr = Get(factory, "RowDataList");
                if (arr == null) { sb.AppendLine("FACTORY ROW DATA NULL"); return; }
                int count = Convert.ToInt32(Get(arr,"Length") ?? Get(arr,"Count") ?? 0);
                var idx = arr.GetType().GetProperty("Item", Flags);
                sb.AppendLine("FACTORY ROW DATA COUNT " + count);
                if (idx == null) { sb.AppendLine("FACTORY NO INDEXER"); return; }
                for(int i=0;i<Math.Min(count,100);i++) {
                    var param = idx.GetIndexParameters()[0].ParameterType;
                    var row = idx.GetValue(arr,new object[]{Convert.ChangeType(i,param)});
                    if(row == null) continue;
                    sb.Append("FACTORY ROW["+i+"]");
                    foreach(var p in new[]{"ID","DefaultWidth","MinimumWidth","CellClass","UxmlRef","HeaderUxmlRef","HeaderTranslationID","SortBinding","EnableFooter"})
                        sb.Append(" "+p+"="+Value(row,p));
                    sb.AppendLine();
                    DescribeList(Get(row,"ValueBindings"),sb,"VALUE BINDINGS","Source","Destination");
                }
            } catch(Exception ex) { sb.AppendLine("FACTORY ROW ERROR " + Clean(ex.GetBaseException().Message)); }
        }

        private const string Prefix = "wdp-preview-0911-";
        private sealed class DemoFile
        {
            public DemoFile() { }
            public int schema { get; set; }
            public string scope { get; set; } = "";
            public DemoEntry[] players { get; set; } = Array.Empty<DemoEntry>();
        }
        private sealed class DemoEntry
        {
            public DemoEntry() { }
            public long uid { get; set; }
            public string name { get; set; } = "";
            public string target { get; set; } = "";
            public string corroborating { get; set; } = "";
            public int delta_ca { get; set; }
            public int delta_pa { get; set; }
            public string evidence { get; set; } = "";
        }
        private static DemoFile? demo;
        private static DateTime demoStamp;
        private static DemoEntry[] ReadDemo()
        {
            // File is explicitly installed as a test fixture. It never asserts the active save identity.
            string path=Path.Combine(Folder,"demo_historial.json");
            if(!File.Exists(path)) { demo=null; demoStamp=DateTime.MinValue; return Array.Empty<DemoEntry>(); }
            try {
                var stamp=File.GetLastWriteTimeUtc(path);
                if(demo==null || stamp!=demoStamp) {
                    var d=JsonSerializer.Deserialize<DemoFile>(File.ReadAllText(path));
                    if(d==null || d.schema!=1 || d.scope!="explicit_visual_demo_not_active_save" || d.players==null || d.players.Length!=3 ||
                        d.players.Any(p=>p==null || p.uid<=0 || string.IsNullOrEmpty(p.target) || string.IsNullOrEmpty(p.corroborating) ||
                            p.delta_ca < -3 || p.delta_ca > 3 || p.delta_pa < -5 || p.delta_pa > 8))
                        throw new InvalidDataException("Invalid demo fixture");
                    demo=d; demoStamp=stamp;
                }
                return demo.players;
            } catch { demo=null; return Array.Empty<DemoEntry>(); }
        }
        private static string CellText(VisualElement e,int depth=0)
        {
            if(depth>25) return "";
            if(Info(e).StartsWith("SIText ",StringComparison.Ordinal)) {
                var v=Value(Native(e,"SI.Bindable.SIText"),"text");
                // Strip FM rich-text tags, not the underlying content.
                v=Regex.Replace(v,"<[^>]*>","").Trim();
                if(v=="—" || v=="–") return "-";
                if(v.Length>0) return v;
            }
            for(int i=0;i<e.childCount;i++) {
                var v=CellText(e.ElementAt(i),depth+1);
                if(v.Length>0) return v;
            }
            return "";
        }
        private static string RowSignature(VisualElement row,int[] indices)
        {
            return string.Join("|",indices.Select(i=>CellText(row.ElementAt(i))));
        }
        private static readonly HashSet<string> identitySeen = new HashSet<string>();
        private static bool identityTypesWritten;
        private static string IdentityLog => Path.Combine(Folder, "historial_identidad.log");
        private static void IdentityTypes(StringBuilder sb)
        {
            if(identityTypesWritten) return;
            identityTypesWritten=true;
            var names=new HashSet<string>(new[]{"PlayerHistoryModule","PlayerHistoryDataHandler","PlayerHistoryReference","CareerStatsReference","PersonReference","SaveGameReference","SaveGameHandlerModule","SaveGameEvent","BindingSubsystem","BindingRootCore","Parameter","BindingReferenceVariable","BindingValueVariable","Record","Key","IReadOnlyNode","Bindings","HandlerAccess","BindingPath"});
            foreach(var a in AppDomain.CurrentDomain.GetAssemblies()) {
                if(!new[]{"FM.UI","SI.Bindable","SI.Core"}.Contains(a.GetName().Name)) continue;
                foreach(var t in Types(a).Where(t=>names.Contains(t.Name))) {
                    if(t.Name=="Parameter" && t.DeclaringType?.Name!="BindingRoot") continue;
                    sb.AppendLine("IDENTITY TYPE "+t.FullName);
                    foreach(var p in t.GetProperties(Flags|BindingFlags.DeclaredOnly)) sb.AppendLine(" PROPERTY "+p);
                    foreach(var m in t.GetMethods(Flags|BindingFlags.DeclaredOnly).Where(m=>!m.IsSpecialName)) sb.AppendLine(" METHOD "+m);
                    foreach(var f in t.GetFields(Flags|BindingFlags.DeclaredOnly).Where(f=>!f.Name.StartsWith("Native",StringComparison.Ordinal))) sb.AppendLine(" FIELD "+f);
                }
            }
        }
        private static void ScalarProperties(object obj,StringBuilder sb,string prefix)
        {
            // No setters, arbitrary method invocation, record conversion, or binding requests.
            var allowed=new HashSet<string>(new[]{"name","type","isOptional","Name","ID","Id","UID","Key","Value","Keyword","Path","ReferenceID","PropertyID","PropertyName","VariableName","ReferenceName","TypeID","ReferenceType","BindingKeyword","BindingPath","m_name","m_id","m_keyword","m_path","m_bindingPath","m_referenceID","m_propertyID","m_value","m_referenceName"});
            foreach(var p in obj.GetType().GetProperties(Flags).Where(p=>p.CanRead && p.GetIndexParameters().Length==0 && allowed.Contains(p.Name))) {
                try {
                    if(p.GetMethod==null || p.GetMethod.IsStatic) continue;
                    if(p.PropertyType.IsPrimitive || p.PropertyType==typeof(string) || p.PropertyType.IsEnum || p.PropertyType.Name=="Key")
                        sb.AppendLine(prefix+" "+p.Name+"="+Clean(p.GetValue(obj)?.ToString()));
                    else sb.AppendLine(prefix+" "+p.Name+" TYPE "+p.PropertyType.FullName);
                } catch(Exception ex) {sb.AppendLine(prefix+" "+p.Name+" ERROR "+Clean(ex.GetBaseException().Message));}
            }
        }
        private static void IdentityList(object? list,StringBuilder sb,string prefix)
        {
            if(list==null) return;
            var count=Convert.ToInt32(Get(list,"Count")??0);
            var idx=list.GetType().GetProperty("Item",Flags);
            sb.AppendLine(prefix+" COUNT "+count);
            if(idx==null) return;
            for(int i=0;i<Math.Min(count,24);i++) {
                var item=idx.GetValue(list,new object[]{i});
                if(item==null) continue;
                sb.AppendLine(prefix+"["+i+"] TYPE "+item.GetType().FullName);
                ScalarProperties(item,sb,prefix+"["+i+"]");
            }
        }
        private static void Trace(StringBuilder sb,string line)
        {
            sb.AppendLine(line);
            // Commit before a subsequent native getter; avoid losing all evidence on a crash.
            File.AppendAllText(IdentityLog,"TRACE "+line+Environment.NewLine,Encoding.UTF8);
        }
        private static MethodInfo? ReadMethod(object obj,string name,int args=0)
        {
            return obj.GetType().GetMethods(Flags).FirstOrDefault(m=>!m.IsStatic && !m.IsGenericMethod && m.Name==name && m.GetParameters().Length==args);
        }
        private static object? ReadZero(object obj,string name)
        {
            var m=ReadMethod(obj,name); return m==null?null:m.Invoke(obj,null);
        }
        private static string Simple(object? obj)
        {
            if(obj==null) return "<null>";
            var t=obj.GetType();
            return t.IsPrimitive || t.IsEnum || obj is string ? Clean(obj.ToString()) : "TYPE "+t.FullName;
        }
        private static void ReadRecordValue(object? value,StringBuilder sb,string prefix)
        {
            if(value==null) {Trace(sb,prefix+" NULL");return;}
            Trace(sb,prefix+" "+Simple(value));
            if(value.GetType().IsPrimitive || value is string) return;
            object? actual=value;
            // TypedValue.Get() is explicitly present in the supplied runtime metadata.
            {
                // Restrict Get() to an actual TypedValue wrapper, not arbitrary objects.
                var typed=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("SI.Core.TypedValue",false)).FirstOrDefault(t=>t!=null);
                if(typed!=null && typed.IsInstanceOfType(value)) {
                    var dataType=Get(value,"DataType");
                    Trace(sb,prefix+" TYPED DATA TYPE "+Value(dataType,"FullName"));
                    actual=ReadZero(value,"Get");
                    Trace(sb,prefix+" BOXED "+Simple(actual));
                    // Read a string only if its type is explicitly reported as System.String.
                    if(Value(dataType,"FullName")=="System.String") Trace(sb,prefix+" STRING "+Simple(ReadZero(value,"AsString")));
                }
            }
            // The title record also contains booleans and strings; never try casting them.
            if(actual==null || value.GetType().FullName!="SI.Core.TypedValue") return;
            if(Value(Get(value,"DataType"),"FullName")!="FM.UI.PersonReference") return;
            var personType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("FM.UI.PersonReference",false)).FirstOrDefault(t=>t!=null);
            if(personType==null) return;
            object? person=personType.IsInstanceOfType(actual)?actual:null;
            if(person==null) {
                var cast=actual.GetType().GetMethods(Flags).FirstOrDefault(m=>!m.IsStatic && m.Name=="TryCast" && m.IsGenericMethodDefinition && m.GetGenericArguments().Length==1 && m.GetParameters().Length==0);
                if(cast!=null) person=cast.MakeGenericMethod(personType).Invoke(actual,null);
            }
            if(person==null || !personType.IsInstanceOfType(person)) {Trace(sb,prefix+" PERSON REFERENCE NOT AVAILABLE");return;}
            // UID on PersonReference returned 0x44420001 for four distinct players.
            // The native PersonUIDRetriever uses CombinedIndexAndType, not this UID.
            // The following getters are diagnostics only: never treat an index as a database UID.
            for(Type? t=person.GetType();t!=null;t=t.BaseType) {
                Trace(sb,prefix+" REFERENCE HIERARCHY "+t.FullName);
                foreach(var p in t.GetProperties(Flags|BindingFlags.DeclaredOnly).Where(p=>new[]{"UID","Index","Type","CombinedIndexAndType","Data1","ID","Identifier"}.Contains(p.Name))) {
                    var getter=p.GetGetMethod(true);
                    Trace(sb,prefix+" REFERENCE PROPERTY "+t.FullName+"."+p.Name+" TYPE "+p.PropertyType.FullName+" STATIC "+(getter?.IsStatic.ToString()??"unknown"));
                }
            }
            foreach(string field in new[]{"Index","Type","CombinedIndexAndType","Data1"}) {
                try {
                    var p=person.GetType().GetProperty(field,Flags);
                    var getter=p?.GetGetMethod(true);
                    if(p==null || getter==null || getter.IsStatic || p.GetIndexParameters().Length!=0 || !(p.PropertyType.IsPrimitive||p.PropertyType.IsEnum)) {
                        Trace(sb,prefix+" REFERENCE VALUE "+field+" UNAVAILABLE");continue;
                    }
                    Trace(sb,prefix+" REFERENCE GET BEFORE "+field);
                    Trace(sb,prefix+" REFERENCE VALUE "+field+" "+Simple(p.GetValue(person)));
                } catch(Exception ex) {Trace(sb,prefix+" REFERENCE GET ERROR "+field+" "+Clean(ex.GetBaseException().Message));}
            }
            Trace(sb,prefix+" REFERENCE READ COMPLETE (NOT DATABASE UID)");
        }

        private static void ReadTitleRecord(object record,StringBuilder sb)
        {
            // Only inspect the single already-rendered PlayerName link. No mutation or binding requests.
            Trace(sb,"PLAYER LINK RECORD TYPE "+record.GetType().FullName+" BASE "+record.GetType().BaseType);
            foreach(var m in record.GetType().GetMethods(Flags).Where(m=>!m.IsStatic && new[]{"GetEnumerator","get_Count","get_Item","get_Keys","get_Values","TryGetValue"}.Contains(m.Name)))
                Trace(sb,"RECORD API "+m);
            var count=Get(record,"Count");
            Trace(sb,"RECORD COUNT "+Simple(count));
            if(!(count is int c) || c<0 || c>32) {Trace(sb,"RECORD READ BLOCKED: unexpected count");return;}
            if(c==0) return;
            var em=ReadMethod(record,"GetEnumerator");
            if(em==null) {Trace(sb,"RECORD READ BLOCKED: no concrete enumerator");return;}
            Trace(sb,"RECORD GETENUMERATOR "+em.ReturnType.FullName);
            var en=em.Invoke(record,null);
            if(en==null) return;
            var move=ReadMethod(en,"MoveNext");
            var cur=en.GetType().GetProperty("Current",Flags);
            if(move==null || move.ReturnType!=typeof(bool) || cur==null) {Trace(sb,"RECORD READ BLOCKED: enumerator API unavailable");return;}
            for(int i=0;i<c;i++) {
                Trace(sb,"RECORD ENTRY BEFORE "+i);
                if(!(move.Invoke(en,null) is bool more) || !more) {Trace(sb,"RECORD EARLY END");break;}
                var pair=cur.GetValue(en);
                if(pair==null) continue;
                var key=Get(pair,"Key"); var v=Get(pair,"Value");
                string prefix="RECORD ENTRY "+i+" KEY "+Simple(key);
                Trace(sb,prefix);
                try {ReadRecordValue(v,sb,prefix);} catch(Exception ex) {Trace(sb,prefix+" ERROR "+Clean(ex.GetBaseException().Message));}
            }
        }
        private static void ReadPlayerLink(object text,StringBuilder sb)
        {
            var links=Get(text,"EmbeddedData");
            if(links==null || !(Get(links,"Count") is int n) || n!=1) {Trace(sb,"PLAYER LINK BLOCKED: expected one record");return;}
            var idx=links.GetType().GetProperty("Item",Flags);
            var record=idx?.GetValue(links,new object[]{0});
            if(record!=null && record.GetType().FullName=="SI.Core.Record") ReadTitleRecord(record,sb);
            else Trace(sb,"PLAYER LINK BLOCKED: record unavailable");
        }
        private static void ReadTitleLinks(VisualElement e,StringBuilder sb,ref int visited,ref int found,int depth=0)
        {
            if(e==null || depth>55 || visited>=18000 || found>=25) return;
            visited++;
            // Only inspect displayed text in the top navigation band, not unrelated data.
            if(Info(e).StartsWith("SIText ",StringComparison.Ordinal) && e.worldBound.y>=0 && e.worldBound.y<105 && e.worldBound.width>0 && e.worldBound.height>0) {
                var text=Native(e,"SI.Bindable.SIText");
                if(text!=null) {
                    string raw=Value(text,"text");
                    if(raw.Length>0 && raw.Length<500) {
                        found++;
                        sb.AppendLine("TOP TEXT "+Clean(e.name)+" "+raw);
                        try { if(e.name=="PlayerName") { Trace(sb,"PLAYER TITLE "+Clean(raw)); ReadPlayerLink(text,sb); } else IdentityList(Get(text,"EmbeddedData"),sb,"TOP LINK"); }
                        catch(Exception ex) {sb.AppendLine("TOP LINK ERROR "+Clean(ex.GetBaseException().Message));}
                    }
                }
            }
            for(int i=0;i<e.childCount;i++) ReadTitleLinks(e.ElementAt(i),sb,ref visited,ref found,depth+1);
        }
        private static void CaptureIdentity(VisualElement table, List<string> signatures, DemoEntry? match)
        {
            // Each distinct rendered history at most once per session, up to 20.
            // A signature or Key is NOT a verified person UID or save ID.
            if(signatures.Count==0 || signatures.All(string.IsNullOrEmpty)) return;
            string sig=string.Join(";",signatures);
            if(identitySeen.Count>=20 || !identitySeen.Add(sig)) return;
            var sb=new StringBuilder();
            sb.AppendLine("=== IDENTITY SAMPLE "+DateTime.Now.ToString("O")+" ===");
            sb.AppendLine("DEMO EXPECTED UID (NOT DETECTED): "+(match==null?"unknown":match.uid+" "+match.name));
            sb.AppendLine("ROWS "+sig);
            // Flush immediately so even a fatal native getter leaves a useful last marker.
            File.AppendAllText(IdentityLog,sb.ToString(),Encoding.UTF8); sb.Clear();
            try {
                IdentityTypes(sb);
                File.AppendAllText(IdentityLog,sb.ToString(),Encoding.UTF8); sb.Clear();
                VisualElement? current=table; VisualElement root=table;
                for(int level=0;current!=null && level<45;level++) {
                    root=current;
                    sb.AppendLine("ANCESTOR "+level+" "+Clean(current.name)+" "+Info(current));
                    if(Info(current).StartsWith("BindingRoot ",StringComparison.Ordinal)) {
                        var br=Native(current,"SI.Bindable.BindingRoot");
                        if(br!=null) {
                            sb.AppendLine("BINDING ROOT KEY (not UID) "+Value(br,"Key"));
                            IdentityList(Get(br,"Parameters"),sb,"ROOT PARAMETER");
                        }
                    }
                    File.AppendAllText(IdentityLog,sb.ToString(),Encoding.UTF8);sb.Clear();
                    current=current.parent;
                }
                int visited=0,found=0;
                ReadTitleLinks(root,sb,ref visited,ref found);
                sb.AppendLine("TOP TEXT SEARCH visited="+visited+" found="+found);
                sb.AppendLine("IDENTITY SAMPLE END (NO PLAYER OR SAVE ID ASSERTED)");
            } catch(Exception ex) {sb.AppendLine("IDENTITY ERROR "+Clean(ex.GetBaseException().Message));}
            File.AppendAllText(IdentityLog,sb.ToString(),Encoding.UTF8);
        }
        private static DemoEntry? MatchDemo(DemoEntry[] entries,List<string> signatures)
        {
            // Two exact rows must match uniquely. No name-only match, no cross-save inference.
            var matches=entries.Where(p=>signatures.Count(x=>x==p.target)==1 &&
                signatures.Count(x=>x==p.corroborating)==1).ToArray();
            return matches.Length==1?matches[0]:null;
        }
        // This map is valid only as an archived demonstration from the uploaded Girona save.
        // Never authorize player writes or claim active-save identity from this map.
        private sealed class WorldDemoFile {
            public WorldDemoFile() { }
            public int schema { get; set; }
            public string scope { get; set; } = "";
            public int game_date { get; set; }
            public string checkpoint_id { get; set; } = "";
            public string generation { get; set; } = "";
            public string career_id { get; set; } = "";
            public WorldDemoEntry[] records { get; set; } = Array.Empty<WorldDemoEntry>();
        }
        private sealed class WorldDemoEntry {
            public WorldDemoEntry() { }
            public int index { get; set; }
            public long uid { get; set; }
            public string name { get; set; } = "";
            public string[] aliases { get; set; } = Array.Empty<string>();
            public string season { get; set; } = "";
            public int delta_ca { get; set; }
            public int delta_pa { get; set; }
            public string evidence { get; set; } = "";
        }
        private static Dictionary<int,List<WorldDemoEntry>>? worldDemo;
        private static string worldGeneration="", activeGeneration="", activeCareer="", activeCheckpoint="";
        private static int activeDate=0, activeCount=0;
        private static Dictionary<int,List<WorldDemoEntry>>? ReadWorldDemo() {
            if(worldDemo!=null && worldGeneration==activeGeneration) return worldDemo;
            worldDemo=null;
            string path=Path.Combine(Folder,"historial_activo.json");
            if(!File.Exists(path))return null;
            var d=JsonSerializer.Deserialize<WorldDemoFile>(File.ReadAllText(path));
            if(d==null || d.schema!=1 || d.scope!="registered_test_history_read_only" || d.checkpoint_id!=activeCheckpoint || d.career_id!=activeCareer || d.generation!=activeGeneration || d.game_date!=activeDate || d.records==null || d.records.Length!=activeCount)
                throw new InvalidDataException("Invalid history map");
            var m=new Dictionary<int,List<WorldDemoEntry>>(); var ids=new Dictionary<long,int>();
            foreach(var r in d.records) {
                if(r==null || r.index<0 || r.index>=16777216 || r.uid<=0 || r.uid>uint.MaxValue || r.aliases==null || r.aliases.Length==0 || r.aliases.Any(string.IsNullOrWhiteSpace) || !Regex.IsMatch(r.season,@"^\d{4}/\d{2}$") || r.delta_ca< -3 || r.delta_ca>3 || r.delta_pa< -5 || r.delta_pa>20)
                    throw new InvalidDataException("Invalid history entry");
                if(ids.TryGetValue(r.uid,out int idx) && idx!=r.index)throw new InvalidDataException("Ambiguous history UID");
                ids[r.uid]=r.index;
                if(!m.TryGetValue(r.index,out var list)){list=new List<WorldDemoEntry>();m.Add(r.index,list);}
                if(list.Any(x=>x.uid!=r.uid || x.season==r.season))throw new InvalidDataException("Ambiguous history index or season");
                list.Add(r);
            }
            worldGeneration=activeGeneration;worldDemo=m;return m;
        }
        private static string CanonicalName(string s) => Regex.Replace(s.Normalize(NormalizationForm.FormC).Trim(),@"\s+"," ");
        private static void FindTitleAndDate(VisualElement e,List<VisualElement> titles,List<string> dates,ref int visited,int depth=0) {
            if(depth>55 || visited>=18000) return;
            visited++;
            if((e.name=="PlayerName" || e.name=="Month") && Info(e).StartsWith("SIText ",StringComparison.Ordinal) && e.worldBound.y>=0 && e.worldBound.y<105 && e.worldBound.width>0 && e.worldBound.height>0) {
                if(e.name=="PlayerName") titles.Add(e);
                else {
                    var txt=Value(Native(e,"SI.Bindable.SIText"),"text");
                    if(DateTime.TryParseExact(txt,"d/M/yyyy",System.Globalization.CultureInfo.InvariantCulture,System.Globalization.DateTimeStyles.None,out var date)) dates.Add(date.ToString("yyyyMMdd",System.Globalization.CultureInfo.InvariantCulture));
                }
            }
            for(int i=0;i<e.childCount;i++) FindTitleAndDate(e.ElementAt(i),titles,dates,ref visited,depth+1);
        }
        private static object? RecordField(object record,uint key) {
            var item=record.GetType().GetProperties(Flags).FirstOrDefault(p=>p.Name=="Item" && p.GetIndexParameters().Length==1 && p.GetIndexParameters()[0].ParameterType==typeof(uint));
            return item?.GetValue(record,new object[]{key});
        }
        private static bool TryWorldIdentity(VisualElement table,out int index,out string name,out string date) {
            index=-1;name="";date="";
            VisualElement root=table;
            for(int i=0;i<45 && root.parent!=null;i++) root=root.parent;
            var titles=new List<VisualElement>();var dates=new List<string>();int visited=0;
            FindTitleAndDate(root,titles,dates,ref visited);
            if(visited>=18000 || titles.Count!=1 || dates.Distinct().Count()!=1) return false;
            date=dates[0];
            var text=Native(titles[0],"SI.Bindable.SIText");if(text==null)return false;
            var links=Get(text,"EmbeddedData");if(links==null || !(Get(links,"Count") is int count) || count!=1)return false;
            var item=links.GetType().GetProperty("Item",Flags);
            var record=item?.GetValue(links,new object[]{0});
            if(record==null || record.GetType().FullName!="SI.Core.Record" || !(Get(record,"Count") is int c) || c!=4) return false;
            // Both keys and their TypedValue types were observed in the four real title records.
            var personValue=RecordField(record,825307424u);var nameValue=RecordField(record,1751740020u);
            if(personValue==null || nameValue==null || personValue.GetType().FullName!="SI.Core.TypedValue" || nameValue.GetType().FullName!="SI.Core.TypedValue" || Value(Get(personValue,"DataType"),"FullName")!="FM.UI.PersonReference" || Value(Get(nameValue,"DataType"),"FullName")!="System.String")return false;
            string prefix="Haz clic para ver el perfil de ";
            string tooltip=Simple(ReadZero(nameValue,"AsString"));
            if(!tooltip.StartsWith(prefix,StringComparison.Ordinal)) return false;
            name=CanonicalName(tooltip.Substring(prefix.Length));if(name.Length==0)return false;
            var actual=ReadZero(personValue,"Get");if(actual==null)return false;
            var personType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("FM.UI.PersonReference",false)).FirstOrDefault(t=>t!=null);
            if(personType==null)return false;
            object? person=personType.IsInstanceOfType(actual)?actual:null;
            if(person==null) {
                var cast=actual.GetType().GetMethods(Flags).FirstOrDefault(m=>!m.IsStatic && m.Name=="TryCast" && m.IsGenericMethodDefinition && m.GetGenericArguments().Length==1 && m.GetParameters().Length==0);
                if(cast!=null)person=cast.MakeGenericMethod(personType).Invoke(actual,null);
            }
            if(person==null || !personType.IsInstanceOfType(person))return false;
            if(!(Get(person,"Index") is int i2) || i2<0 || i2>=16777216 || Value(person,"Type")!="Person" || !(Get(person,"CombinedIndexAndType") is int combined) || combined!=16777216+i2 || !(Get(person,"Data1") is long data) || data!=combined)return false;
            index=i2;return true;
        }
        private static bool gateOpen=false;
        private static string gateStatus="not checked",lastGateStatus="";
        private static void GateLog(string status) {
            if(lastGateStatus==status)return;lastGateStatus=status;
            try{File.AppendAllText(Path.Combine(Folder,"historial_gate.log"),DateTime.UtcNow.ToString("O")+" "+status+Environment.NewLine);}catch{}
        }
        private static void RefreshGate() {
            gateOpen=false;activeDate=0;activeCheckpoint="";activeGeneration="";activeCareer="";activeCount=0;
            try {
                var state=WorldwideDynamicPotentialMenu.Menu.HistoryState();
                if(state==null){gateStatus="BLOCKED: no current known state";GateLog(gateStatus);return;}
                var t=state.Value;
                activeDate=t.GetProperty("date").GetInt32();activeCheckpoint=t.GetProperty("checkpoint").GetString()??"";
                activeCareer=t.GetProperty("career").GetString()??"";activeGeneration=t.GetProperty("history_generation").GetString()??"";activeCount=t.GetProperty("history_visible").GetInt32();
                gateOpen=activeGeneration.Length==32 && activeCount>0;
                gateStatus=gateOpen?"OPEN: registered test history; date="+activeDate+" rows="+activeCount:"NO HISTORY for current checkpoint";GateLog(gateStatus);
            }catch(Exception ex){gateOpen=false;gateStatus="BLOCKED: "+Clean(ex.GetBaseException().Message);GateLog(gateStatus);}
        }

        private static string lastRowLog="";
        private static void RowLog(string message) {
            if(message==lastRowLog)return;lastRowLog=message;
            try{File.AppendAllText(Path.Combine(Folder,"historial_filas.log"),DateTime.Now.ToString("O")+" "+message+Environment.NewLine);}catch{}
        }
        private static string lastWorldLog="";
        private static void WorldLog(string message) {
            if(message==lastWorldLog)return;lastWorldLog=message;
            try{File.AppendAllText(IdentityLog,DateTime.Now.ToString("O")+" "+message+Environment.NewLine,Encoding.UTF8);}catch{}
        }
        private static List<WorldDemoEntry>? MatchWorld(VisualElement table,StringBuilder sb) {
            try {
                if(!gateOpen) {WorldLog("HISTORY BLOCKED: "+gateStatus);return null;}
                if(!TryWorldIdentity(table,out int index,out string name,out string date)) {WorldLog("UNRESOLVED TITLE REFERENCE; no values");return null;}
                if(date!=activeDate.ToString(System.Globalization.CultureInfo.InvariantCulture)) {WorldLog("ARCHIVE DATE MISMATCH "+date+" INDEX "+index+" "+name+"; no values");return null;}
                var map=ReadWorldDemo();
                if(map==null || !map.TryGetValue(index,out var r)) {WorldLog("NO ARCHIVED RECORD INDEX "+index+" "+name);return null;}
                if(r.Any(x=>!x.aliases.Any(a=>string.Equals(CanonicalName(a),name,StringComparison.OrdinalIgnoreCase)))) {WorldLog("ARCHIVE NAME MISMATCH INDEX "+index+" "+name+"; no values");return null;}
                WorldLog("REGISTERED TEST HISTORY DATE "+activeDate+" INDEX "+index+" UID "+r[0].uid+" NAME "+name+" SEASONS "+r.Count+"; ACTIVE FILE PATH NOT VERIFIED");
                return r;
            }catch(Exception ex){WorldLog("IDENTITY ERROR "+Clean(ex.GetBaseException().Message));sb.AppendLine("IDENTITY ERROR "+Clean(ex.GetBaseException().Message));return null;}
        }
        private static string Delta(int v) => v>0?"+"+v.ToString():v<0?"−"+(-v).ToString():"0";
        private static Color DeltaColor(int? v) => v>0?new Color(.39f,.84f,.58f,1f):v<0?new Color(1f,.40f,.40f,1f):new Color(.65f,.65f,.65f,1f);

        private static VisualElement? FindNode(VisualElement e, string name, string? type, int depth=0)
        {
            if(depth>40) return null;
            if(e.name==name && (type==null || Info(e).StartsWith(type+" ",StringComparison.Ordinal))) return e;
            for(int i=0;i<e.childCount;i++) {
                var found=FindNode(e.ElementAt(i),name,type,depth+1);
                if(found!=null) return found;
            }
            return null;
        }
        private static void RemovePreview(VisualElement e,int depth=0)
        {
            if(depth>45) return;
            for(int i=e.childCount-1;i>=0;i--) {
                var c=e.ElementAt(i);
                if((c.name??"").StartsWith(Prefix,StringComparison.Ordinal)) c.RemoveFromHierarchy();
                else RemovePreview(c,depth+1);
            }
        }
        private static void AddPreviewLabel(VisualElement host,string suffix,string text,float left,float right,bool header,int? delta=null)
        {
            string key=Prefix+suffix;
            VisualElement? existing=null;
            for(int i=0;i<host.childCount;i++) {
                var c=host.ElementAt(i);
                if(c.name!=key) continue;
                existing=c;
                break;
            }
            bool created=existing==null;
            VisualElement label;
            if(created) {
                var fresh=new Label();
                fresh.name=key;
                fresh.text=text;
                label=fresh;
            } else {
                label=existing!;
                // ElementAt may return a base wrapper; use the known Label type.
                var existingLabel=label as Label ?? Native(label,"UnityEngine.UIElements.Label") as Label;
                if(existingLabel==null) throw new InvalidOperationException("demo label cast failed");
                if(existingLabel.text!=text) existingLabel.text=text;
            }
            label.pickingMode=PickingMode.Ignore;
            label.style.position=Position.Absolute;
            label.style.left=left;
            label.style.right=right;
            label.style.top=0;
            label.style.bottom=0;
            label.style.fontSize=10.5f;
            // Use the default text alignment to avoid an extra Unity module dependency.
            label.style.color=new StyleColor(header?new Color(0.94f,0.94f,0.94f,1f):DeltaColor(delta));
            if(created) host.Add(label);
        }
        // Only a rendering experiment inside existing Media header and cells.
        // No AddColumn, no changes to column IDs, no modification of existing text or sizes.
        // Archived test values ONLY, and explicitly marked as demo; active save identity is unresolved.
        private static void Preview(VisualElement e,StringBuilder sb)
        {
            try {
                var table=Native(e,"SI.Bindable.StreamedTable");
                if(table==null) throw new InvalidOperationException("no native table");
                var ids=Get(table,"m_columnIDs");
                if(ids==null) throw new InvalidOperationException("no column IDs");
                int n=Convert.ToInt32(Get(ids,"Count"));
                var idx=ids.GetType().GetProperty("Item",Flags);
                if(idx==null || n<3 || (string?)idx.GetValue(ids,new object[]{n-1})!="average-rating")
                    throw new InvalidOperationException("last column is not average-rating");
                var headers=FindNode(e,"column-headers","ResizablePanes");
                var view=FindNode(e,"View","DropTarget");
                if(headers==null || view==null || headers.childCount!=n || view.childCount==0)
                    throw new InvalidOperationException("unexpected header/row structure");
                var pane=headers.ElementAt(n-1);
                if(pane.childCount!=1) throw new InvalidOperationException("unexpected last header pane");
                var host=pane.ElementAt(0);
                float w=host.layout.width;
                if(!float.IsFinite(w)||w<125f) throw new InvalidOperationException("Media column too narrow for visual test: "+w);
                var cells=new List<VisualElement>();
                var signatures=new List<string>();
                var nativeIds=Enumerable.Range(0,n).Select(i=>(string?)idx.GetValue(ids,new object[]{i})).ToArray();
                var signatureIndices=new[]{"year","team","total-apps","goals","assists"}.Select(id=>Array.IndexOf(nativeIds,id)).ToArray();
                bool canMatch=signatureIndices.All(i=>i>=0);
                int yearIndex=Array.IndexOf(nativeIds,"year");
                var seasons=new List<string>();
                for(int i=0;i<view.childCount;i++) {
                    var row=view.ElementAt(i);
                    if(!Info(row).StartsWith("BindingRoot ",StringComparison.Ordinal)||row.childCount!=n)
                        throw new InvalidOperationException("unexpected row structure");
                    var cell=row.ElementAt(n-1);
                    if(!Info(cell).StartsWith("Cell ",StringComparison.Ordinal)||!float.IsFinite(cell.layout.width)||cell.layout.width<125f)
                        throw new InvalidOperationException("unexpected rating cell");
                    cells.Add(cell);
                    seasons.Add(yearIndex>=0?CellText(row.ElementAt(yearIndex)):"");
                    signatures.Add(canMatch?RowSignature(row,signatureIndices):RowSignature(row,Enumerable.Range(0,n-1).ToArray()));
                }
                // No standalone window. Draw two visual subcells in unused space of Media.
                var match=MatchWorld(e,sb);
                // Show one archived annual delta in the first displayed matching season row.
                // It is not a club-specific change. Do not duplicate it across transfers.
                var matches=new Dictionary<int,WorldDemoEntry>();
                if(match!=null)foreach(var entry in match){int row=seasons.FindIndex(y=>y==entry.season);if(row>=0)matches.Add(row,entry);}
                if(match!=null) RowLog(match[0].uid+" date="+activeDate+" displayed="+matches.Count+" rows="+string.Join(",",seasons));
                AddPreviewLabel(host,"nivel-header","Nivel",52f,49f,true);
                AddPreviewLabel(host,"potencial-header","Potencial",w-49f,0f,true);
                for(int i=0;i<cells.Count;i++) {
                    var cell=cells[i];matches.TryGetValue(i,out var entry);
                    int? dc=entry?.delta_ca;int? dp=entry?.delta_pa;
                    AddPreviewLabel(cell,"nivel",dc.HasValue?Delta(dc.Value):"—",52f,49f,false,dc);
                    AddPreviewLabel(cell,"potencial",dp.HasValue?Delta(dp.Value):"—",cell.layout.width-49f,0f,false,dp);
                }
                sb.AppendLine("VISUAL PREVIEW OK: "+cells.Count+" rows; registered test history; displayed="+matches.Count);

            } catch(Exception ex) {
                RemovePreview(e);
                sb.AppendLine("VISUAL PREVIEW SKIPPED: "+Clean(ex.GetBaseException().Message));
            }
        }

        private static void WalkTable(VisualElement e, StringBuilder sb, int depth, ref int nodes)
        {
            if (e == null || nodes >= 5000 || depth > 60) return;
            nodes++;
            try {
                string info = Info(e);
                sb.Append(' ', depth*2).Append(info).Append(" children=").Append(e.childCount);
                if (info.StartsWith("SIText ", StringComparison.Ordinal)) {
                    try {
                        var text = Native(e,"SI.Bindable.SIText");
                        sb.Append(" TEXT=").Append(Value(text,"text"));
                        sb.Append(" Text=").Append(Value(text,"Text"));
                    } catch (Exception ex) { sb.Append(" TEXT ERROR ").Append(Clean(ex.GetBaseException().Message)); }
                }
                sb.AppendLine();
                for (int i=0; i<e.childCount; i++) WalkTable(e.ElementAt(i),sb,depth+1,ref nodes);
            } catch (Exception ex) { sb.AppendLine("NODE ERROR " + Clean(ex.GetBaseException().Message)); }
        }
    }
}
