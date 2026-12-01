//! General annual PA preflight. Optional, explicitly confirmed, fixed Girona disposable trial only.
use anyhow::{Context, Result, ensure};
use clap::Parser;
use fmlibre_core::{ArraySource, Entity, FmDate, Session, find_game};
use fmlibre_mem::Process;
use serde::Deserialize;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{collections::{BTreeMap, HashSet}, fs::{File, OpenOptions}, io::Write, path::PathBuf};

#[allow(dead_code)]
mod annual_write;

#[cfg(feature="disposable-trial")]
mod disposable_trial;

const BUILD: &str = "size of image 0x1849a000, link timestamp 0x6aff57a2";
const LIMIT: usize = 256;

#[derive(Parser)]
struct Cli {
    #[arg(long)] input: PathBuf,
    #[arg(long)] journal: PathBuf,
    /// Omit for an entirely offline contract check.
    #[arg(long)] pid: Option<u32>,
    #[arg(long)] trial_original: Option<PathBuf>,
    #[arg(long)] trial_copy: Option<PathBuf>,
    #[arg(long)] trial_confirm: Option<String>,
    #[arg(long)] trial_reservation: Option<PathBuf>,
    /// Explicit registered COPY trial; never a production write.
    #[arg(long)] registered_copy: bool,
}
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Row { uid: u32, birth: i64, ca: i64, pa: i64, new_ca: i64, new_pa: i64 }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Plan {
    schema: u8, scope: String, build: String, career: String, cycle_year: i64,
    checkpoint: String, due_date: String, date: i64, loads: u64, batch_limit: usize,
    write_authorized: bool, permanent_write_authorized: bool, native_save_identity_verified: bool,
    baseline: Vec<Value>, changes: Vec<Row>, expected_sha: String, plan_sha: String,
}
fn sha(v: &Value) -> Result<String> {
    // Canonicalize recursively, even when serde_json has preserve_order enabled.
    fn norm(v: &Value) -> Result<Value> {
        Ok(match v {
            Value::Object(m) => {
                let mut out = serde_json::Map::new();
                let sorted: BTreeMap<_,_> = m.iter().collect();
                for (k,v) in sorted { out.insert(k.clone(),norm(v)?); }
                Value::Object(out)
            },
            Value::Array(a) => Value::Array(a.iter().map(norm).collect::<Result<Vec<_>>>()?),
            Value::Number(n) => { ensure!(n.is_i64() || n.is_u64(), "noninteger number"); v.clone() },
            _ => v.clone(),
        })
    }
    Ok(format!("{:x}", Sha256::digest(serde_json::to_vec(&norm(v)?)?)))
}
fn hex(s: &str) -> bool { s.len()==64 && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) }
fn valid_pair(c: i64,p: i64) -> bool { (1..=200).contains(&c) && (c..=200).contains(&p) }
fn uid(p: &Value) -> Result<u32> {
    let n=p["uid"].as_u64().context("missing UID")?;
    ensure!(n>0 && n<=u32::MAX as u64,"invalid UID"); Ok(n as u32)
}
fn pair(p: &Value) -> Result<(i64,i64)> {
    Ok((p["currentAbility"].as_i64().context("missing CA")?,p["potentialAbility"].as_i64().context("missing PA")?))
}
fn birthday(p: &Value) -> Result<i64> {
    let d: FmDate=serde_json::from_value(p["dateOfBirth"].clone())?;
    let n=d.to_number(); ensure!(d.year>0 && FmDate::from_number(n)==Some(d),"invalid birthday"); Ok(n)
}
fn index(rows: impl IntoIterator<Item=Value>) -> Result<BTreeMap<u32,Value>> {
    let mut out=BTreeMap::new();
    for p in rows { let u=uid(&p)?; let (c,a)=pair(&p)?;
        ensure!(valid_pair(c,a),"invalid CA/PA for UID {u}"); birthday(&p)?;
        ensure!(out.insert(u,p).is_none(),"duplicate UID {u}"); }
    ensure!(!out.is_empty(),"empty population"); Ok(out)
}
fn due_number(s: &str) -> Result<i64> {
    ensure!(s.len()==10 && s.as_bytes()[4]==b'-' && s.as_bytes()[7]==b'-' && s.bytes().enumerate().all(|(i,b)| i==4 || i==7 || b.is_ascii_digit()),"invalid due date");
    let n=s.replace('-',"").parse::<i64>()?;
    ensure!(FmDate::from_number(n).is_some(),"invalid due date"); Ok(n)
}
fn uuid(s:&str)->bool {
    s.len()==36 && s.bytes().enumerate().all(|(i,b)| if [8,13,18,23].contains(&i) {b==b'-'} else {b.is_ascii_digit() || (b'a'..=b'f').contains(&b)})
}
fn validate(raw: Value) -> Result<(Plan,BTreeMap<u32,Value>)> {
    let mut unhashed=raw.clone();
    let m:Plan=serde_json::from_value(raw)?;
    unhashed.as_object_mut().context("not a plan object")?.remove("plan_sha");
    ensure!(hex(&m.plan_sha) && sha(&unhashed)?==m.plan_sha,"plan SHA mismatch");
    ensure!(m.schema==1 && m.scope=="ANNUAL_PA_PREFLIGHT_ONLY" && !m.write_authorized && !m.permanent_write_authorized && !m.native_save_identity_verified,"unsupported scope");
    ensure!(m.build==BUILD && m.loads>0 && m.batch_limit==LIMIT && FmDate::from_number(m.date).is_some(),"unsupported session");
    let due=due_number(&m.due_date)?;
    ensure!(uuid(&m.career) && hex(&m.checkpoint) && (1900..=9999).contains(&m.cycle_year) && due/10000==m.cycle_year && due<=m.date && m.date/10000<=m.cycle_year+1,"invalid cycle reference");
    let before=index(m.baseline.iter().cloned())?;
    ensure!(!m.changes.is_empty() && m.changes.len()<=before.len(),"invalid target count");
    let mut after=before.clone(); let mut seen=HashSet::new();
    for r in &m.changes {
        ensure!(seen.insert(r.uid),"duplicate target");
        ensure!(r.new_ca==r.ca && valid_pair(r.ca,r.pa) && valid_pair(r.new_ca,r.new_pa),"PA only and valid abilities");
        let d=r.new_pa-r.pa; let cap=if r.pa>=190 {1} else if r.pa>=180 {3} else {8};
        ensure!(d!=0 && (-5..=cap).contains(&d),"unsupported PA delta");
        let p=after.get_mut(&r.uid).context("unknown target UID")?;
        ensure!(pair(p)?==(r.ca,r.pa) && birthday(p)?==r.birth,"stale target UID {}",r.uid);
        p["potentialAbility"]=json!(r.new_pa);
    }
    let expected=Value::Array(after.into_values().collect());
    ensure!(hex(&m.expected_sha) && sha(&expected)?==m.expected_sha,"expected population SHA mismatch");
    Ok((m,before))
}
fn same(s:&Session,m:&Plan)->bool {
    !s.save_changed() && s.loads()==Some(m.loads) && s.game_date().map(|d|d.to_number())==Some(m.date)
}
fn live(pid:u32,m:&Plan,before:&BTreeMap<u32,Value>)->Result<()> {
    ensure!(pid>0,"explicit PID required");
    let process=Process::open_read(find_game(Some(pid))?)?;
    let s=Session::connect(process,ArraySource::ProfileFirst)?;
    ensure!(s.known_build() && s.fingerprint.to_string()==BUILD && same(&s,m),"unsupported live session");
    let players=s.players()?;
    let actual=index(players.iter().map(serde_json::to_value).collect::<std::result::Result<Vec<_>,_>>()?)?;
    ensure!(&actual==before && same(&s,m),"population/session mismatch");
    let ca=s.field(Entity::Player,"current_ability")?; let pa=s.field(Entity::Player,"potential_ability")?;
    ensure!(s.field_lock(&ca).is_none() && s.field_lock(&pa).is_none(),"ability field locked");
    let by_uid:BTreeMap<_,_>=players.iter().map(|p|(p.uid,p)).collect();
    for r in &m.changes {
        ensure!(same(&s,m),"session changed");
        let p=by_uid.get(&r.uid).context("missing target")?;
        ensure!(p.date_of_birth.map(|d|d.to_number())==Some(r.birth) && p.woman==Some(false),"target birthday or male status unverified");
        let t=p.target();
        ensure!((s.read_field(&t,&ca)?,s.read_field(&t,&pa)?)==(r.ca,r.pa),"old field mismatch");
    }
    ensure!(same(&s,m),"session changed after preflight"); Ok(())
}
fn main()->Result<()> {
    let cli=Cli::parse();
    let raw:Value=serde_json::from_reader(File::open(&cli.input)?)?;
    let (m,before)=validate(raw.clone())?;
    if cli.registered_copy || cli.trial_original.is_some() || cli.trial_copy.is_some() || cli.trial_confirm.is_some() || cli.trial_reservation.is_some() {
        #[cfg(feature="disposable-trial")]
        return disposable_trial::run(&cli,raw,&m,&before);
        #[cfg(not(feature="disposable-trial"))]
        anyhow::bail!("this build is read-only; disposable trial feature is disabled");
    }
    if let Some(pid)=cli.pid { live(pid,&m,&before)?; }
    let mut out=OpenOptions::new().create_new(true).write(true).open(cli.journal)?;
    serde_json::to_writer(&mut out,&json!({"status":if cli.pid.is_some(){"ANNUAL_LIVE_PREFLIGHT_MATCH"}else{"ANNUAL_CONTRACT_VALIDATED_OFFLINE"},
        "plan_sha":m.plan_sha,"players":before.len(),"targets":m.changes.len(),"batches":m.changes.len().div_ceil(LIMIT),"writes":0,
        "native_save_identity_verified":false,"permanent_write_authorized":false,"write_authorized":false}))?;
    out.write_all(b"\n")?; out.sync_all()?; Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    fn sign(v:&mut Value){v.as_object_mut().unwrap().remove("plan_sha");let h=sha(v).unwrap();v["plan_sha"]=json!(h);}
    fn fixture()->Value {
        let base=json!([{"uid":1,"currentAbility":100,"potentialAbility":150,"dateOfBirth":{"year":2000,"month":1,"day":1},"name":"José"}]);
        let mut after=base.clone();after[0]["potentialAbility"]=json!(151);
        let mut v=json!({"schema":1,"scope":"ANNUAL_PA_PREFLIGHT_ONLY","build":BUILD,"career":"11111111-2222-4333-8444-555555555555","cycle_year":2031,"checkpoint":"a".repeat(64),"due_date":"2031-06-20","date":20310625,"loads":2,"batch_limit":256,"write_authorized":false,"permanent_write_authorized":false,"native_save_identity_verified":false,"baseline":base,"changes":[{"uid":1,"birth":20000101,"ca":100,"pa":150,"new_ca":100,"new_pa":151}],"expected_sha":sha(&after).unwrap()});
        sign(&mut v);v
    }
    #[test] fn python_cross_language_vector(){let v=serde_json::from_str(include_str!("../fixtures/python_plan.json")).unwrap();let (m,b)=validate(v).unwrap();assert_eq!((m.changes.len(),b.len(),m.changes.len().div_ceil(LIMIT)),(257,257,2));}
    #[test] fn arbitrary_date_and_population(){assert!(validate(fixture()).is_ok());}
    #[test] fn tampered_plan(){let mut v=fixture();v["date"]=json!(20310626);assert!(validate(v).is_err());}
    #[test] fn rejects_ca(){let mut v=fixture();v["changes"][0]["new_ca"]=json!(101);sign(&mut v);assert!(validate(v).is_err());}
    #[test] fn rejects_bad_birth(){let mut v=fixture();v["changes"][0]["birth"]=json!(20000102);sign(&mut v);assert!(validate(v).is_err());}
    #[cfg(feature="disposable-trial")]
    #[test] fn trial_rejects_generic_valid_plan(){let v=fixture();let(m,b)=validate(v.clone()).unwrap();assert!(disposable_trial::trial_plan(&v,&m,&b).is_err());}
    #[test] fn rejects_authorization(){let mut v=fixture();v["write_authorized"]=json!(true);sign(&mut v);assert!(validate(v).is_err());}
    #[test] fn rejects_wrong_expected(){let mut v=fixture();v["expected_sha"]=json!("b".repeat(64));sign(&mut v);assert!(validate(v).is_err());}
}
