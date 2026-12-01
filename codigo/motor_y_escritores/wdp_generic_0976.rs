//! WDP 0.9.38: generic full-population preflight and explicitly reversible test only.
//! No permanent apply command; a match is not proof of the active save identity.
use anyhow::{Context, Result, ensure};
use fmlibre_core::{Change, Entity, FmDate, PlayerSummary, Session, Target};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{collections::{BTreeMap, HashSet}, fs::{File, OpenOptions}, io::Write, path::Path};
const BUILD: &str = "size of image 0x1849a000, link timestamp 0x6aff57a2";
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Row { uid:u32, birth:i64, ca:i64, pa:i64, new_ca:i64, new_pa:i64 }
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input { schema:u8, scope:String, write_authorized:bool, native_save_identity_verified:bool,
    season_closure_verified:bool, build:String, date:i64, loads:u64, plan_sha:String,
    baseline:Vec<Value>, changes:Vec<Row> }
fn valid_pair(c:i64,p:i64)->bool { (1..=200).contains(&c) && (c..=200).contains(&p) }
fn ops(r:&Row)->Vec<(bool,i64,i64)> {
    let mut v=vec![];
    if r.new_pa>r.pa {v.push((false,r.pa,r.new_pa));}
    if r.new_ca!=r.ca {v.push((true,r.ca,r.new_ca));}
    if r.new_pa<r.pa {v.push((false,r.pa,r.new_pa));}
    v
}
fn uid(p:&Value)->Result<u32> { let u=p["uid"].as_u64().context("missing UID")?; ensure!(u>0 && u<=u32::MAX as u64,"invalid UID"); Ok(u as u32) }
fn pair(p:&Value)->Result<(i64,i64)> { Ok((p["currentAbility"].as_i64().context("missing CA")?,p["potentialAbility"].as_i64().context("missing PA")?)) }
fn birth(p:&Value)->Result<i64> { let d:FmDate=serde_json::from_value(p["dateOfBirth"].clone())?; let n=d.to_number(); ensure!(FmDate::from_number(n)==Some(d),"invalid birthday"); Ok(n) }
fn indexed(rows:impl IntoIterator<Item=Value>)->Result<BTreeMap<u32,Value>> {
    let mut out=BTreeMap::new();
    for p in rows { let u=uid(&p)?; let (c,a)=pair(&p)?; ensure!(valid_pair(c,a),"invalid ability UID {u}"); ensure!(out.insert(u,p).is_none(),"duplicate UID {u}"); }
    ensure!(!out.is_empty(),"empty population"); Ok(out)
}
fn validate(m:&Input)->Result<(BTreeMap<u32,Value>,BTreeMap<u32,Value>)> {
    ensure!(m.schema==1 && m.scope=="REVERSIBLE_TEST_ONLY" && !m.write_authorized && !m.native_save_identity_verified && !m.season_closure_verified,"unsupported scope");
    ensure!(m.build==BUILD && m.loads>0 && FmDate::from_number(m.date).is_some(),"invalid session");
    ensure!(m.plan_sha.len()==64 && m.plan_sha.bytes().all(|b|b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),"invalid plan reference");
    let before=indexed(m.baseline.iter().cloned())?; let mut after=before.clone(); let mut seen=HashSet::new();
    ensure!(!m.changes.is_empty() && m.changes.len()<=256,"test limited to 1..256 players");
    for r in &m.changes {
        ensure!(seen.insert(r.uid),"duplicate proposal");
        ensure!(valid_pair(r.ca,r.pa)&&valid_pair(r.new_ca,r.new_pa),"invalid proposed abilities");
        ensure!((-3..=3).contains(&(r.new_ca-r.ca))&&(-5..=20).contains(&(r.new_pa-r.pa))&&!ops(r).is_empty(),"invalid delta");
        let p=after.get_mut(&r.uid).context("unknown target UID")?;
        ensure!(pair(p)?==(r.ca,r.pa)&&birth(p)?==r.birth,"stale target UID {}",r.uid);
        p["currentAbility"]=json!(r.new_ca);p["potentialAbility"]=json!(r.new_pa);
    }
    Ok((before,after))
}
// Additional fail-closed restriction for the separate 0.9.71 disposable-copy writer.
fn pa_only_test(m:&Input)->Result<()> {
    ensure!(m.date==20280621 && m.baseline.len()==64327, "only the Girona June 2028 test checkpoint");
    ensure!(m.changes.len()==184, "exactly 184 active-statistics trial targets required");
    for r in &m.changes {
        ensure!(r.new_ca==r.ca && valid_pair(r.ca,r.pa) && valid_pair(r.new_ca,r.new_pa), "PA only and valid abilities");
        let d=r.new_pa-r.pa;
        let cap=if r.pa>=190 {1} else if r.pa>=180 {3} else {8};
        ensure!(d!=0 && d>=-5 && d<=cap, "PA delta outside trial limits");
    }
    Ok(())
}
fn same(s:&Session,m:&Input)->bool { !s.save_changed() && s.loads()==Some(m.loads) && s.game_date().map(|d|d.to_number())==Some(m.date) }
fn audit(s:&Session,m:&Input,expected:&BTreeMap<u32,Value>)->Result<Vec<PlayerSummary>> {
    ensure!(same(s,m),"session changed before audit"); let players=s.players()?;
    let vals=players.iter().map(serde_json::to_value).collect::<std::result::Result<Vec<_>,_>>()?;
    let actual=indexed(vals)?; ensure!(actual.len()==expected.len(),"population count mismatch");
    for (u,p) in expected {ensure!(actual.get(u)==Some(p),"population mismatch UID {u}");}
    ensure!(same(s,m),"session changed during audit"); Ok(players)
}
fn record(f:&mut File,v:Value)->Result<()> {serde_json::to_writer(&mut *f,&v)?; f.write_all(b"\n")?; f.sync_all()?; Ok(())}
pub fn run(s:&Session,input:&Path,journal:&Path,reversible:bool)->Result<()> {
    ensure!(s.known_build() && s.fingerprint.to_string()==BUILD,"unsupported build");
    let m:Input=serde_json::from_reader(File::open(input)?)?; if reversible {pa_only_test(&m)?;} let (before,after)=validate(&m)?;
    let players=audit(s,&m,&before)?;
    let ca=s.field(Entity::Player,"current_ability")?;let pa=s.field(Entity::Player,"potential_ability")?;
    ensure!(s.field_lock(&ca).is_none()&&s.field_lock(&pa).is_none(),"ability field locked");
    let by_uid:BTreeMap<u32,&PlayerSummary>=players.iter().map(|p|(p.uid,p)).collect();
    let mut targets:Vec<Target>=vec![];
    for r in &m.changes {
        ensure!(same(s,&m),"session changed during preflight");
        let p=by_uid.get(&r.uid).context("target missing")?;
        ensure!(p.date_of_birth.map(|d|d.to_number())==Some(r.birth),"target birthday mismatch");
        let t=p.target();ensure!((s.read_field(&t,&ca)?,s.read_field(&t,&pa)?)==(r.ca,r.pa),"target old value mismatch"); targets.push(t);
    }
    ensure!(same(s,&m),"session changed after preflight");
    let mut log=OpenOptions::new().create_new(true).write(true).open(journal)?;
    record(&mut log,json!({"status":"PREFLIGHT_MATCH","players":before.len(),"targets":targets.len(),"writes":0,"plan_sha":m.plan_sha,"native_save_identity_verified":false,"season_closure_verified":false,"permanent_write_authorized":false}))?;
    if !reversible {println!("PREFLIGHT_MATCH: {} players; {} targets; no writes",before.len(),targets.len());return Ok(());}
    record(&mut log,json!({"status":"PERSISTENCE_TRIAL_STARTED","warning":"Only disposable copy; no continue. Reload original without saving on error."}))?;
    let mut changes:Vec<(usize,Change)>=vec![];
    let attempt=(||->Result<()> {
        for (i,r) in m.changes.iter().enumerate() {
            let t=&targets[i];ensure!(same(s,&m),"session changed before write");
            ensure!((s.read_field(t,&ca)?,s.read_field(t,&pa)?)==(r.ca,r.pa),"old values changed");
            for (is_ca,old,new) in ops(r) {
                ensure!(same(s,&m),"session changed before field write");
                record(&mut log,json!({"status":"INTENT","uid":r.uid,"field":if is_ca{"ca"}else{"pa"},"old":old,"new":new}))?;
                ensure!(same(s,&m),"session changed after intent");
                let c=s.write_field_if(t,if is_ca{&ca}else{&pa},old,new)?; changes.push((i,c));
                ensure!(same(s,&m),"session changed after write");
            }
            ensure!((s.read_field(t,&ca)?,s.read_field(t,&pa)?)==(r.new_ca,r.new_pa),"readback mismatch");
        }
        audit(s,&m,&after)?; Ok(())
    })();
    // Retain exactly one field only after complete readback and population audit.
    // If even the journal fails, fall through to rollback, never report success.
    if attempt.is_ok() && changes.len()==m.changes.len() && same(s,&m) {
        if record(&mut log,json!({"status":"PERSISTENCE_TRIAL_HELD_VERIFIED","writes":changes.len(),"players":before.len(),"permanent_write_authorized":false})).is_ok() {
            println!("DISPOSABLE PA TRIAL HELD: {} fields; full population verified",changes.len());return Ok(());
        }
    }
    // Always try to restore when the audit or journal failed. Never restore into another session.
    let rollback=(||->Result<()> {
        for (i,c) in changes.iter().rev() {ensure!(same(s,&m),"session changed; cannot safely restore");s.revert(&targets[*i],c)?;}
        audit(s,&m,&before)?;Ok(())
    })();
    if let Err(e)=rollback {let _=record(&mut log,json!({"status":"RESTORE_UNVERIFIED","error":e.to_string(),"warning":"DO NOT SAVE; reload original copy"}));return Err(e.context("DO NOT SAVE; reload original copy"));}
    record(&mut log,json!({"status":"RESTORED_VERIFIED","writes":changes.len(),"players":before.len(),"test_passed":attempt.is_ok(),"permanent_write_authorized":false}))?;
    attempt?;anyhow::bail!("Trial not retained; restored original fields")
}
#[cfg(test)]
mod tests {
 use super::*;
 #[test] fn pa_only_gate() {
    let mut m=Input{schema:1,scope:"REVERSIBLE_TEST_ONLY".into(),write_authorized:false,native_save_identity_verified:false,season_closure_verified:false,build:BUILD.into(),date:20280621,loads:1,plan_sha:"0".repeat(64),baseline:vec![Value::Null;64327],changes:(1..=184).map(|uid|Row{uid,birth:20000101,ca:100,pa:150,new_ca:100,new_pa:151}).collect()};
    assert!(pa_only_test(&m).is_ok());
    m.changes[0].new_ca=101; assert!(pa_only_test(&m).is_err());m.changes[0].new_ca=100;
    m.changes[0].new_pa=144;assert!(pa_only_test(&m).is_err());
    m.changes[0].new_pa=145;assert!(pa_only_test(&m).is_ok());
    m.changes[0].new_pa=159;assert!(pa_only_test(&m).is_err());
    m.changes[0].new_pa=150;assert!(pa_only_test(&m).is_err());
    m.changes[0].new_pa=151;m.date=20280622;assert!(pa_only_test(&m).is_err());m.date=20280621;
    m.changes.pop();assert!(pa_only_test(&m).is_err());

 }

 #[test] fn order_invariants(){for ca in 1..=200 {for pa in ca..=200 {for dc in -3..=3 {for dp in -5..=20 {let(nc,np)=(ca+dc,pa+dp);if !valid_pair(nc,np){continue;}let r=Row{uid:1,birth:20000101,ca,pa,new_ca:nc,new_pa:np};let(mut c,mut p)=(ca,pa);for (ic,o,n) in ops(&r){if ic{assert_eq!(c,o);c=n;}else{assert_eq!(p,o);p=n;}assert!(valid_pair(c,p));}assert_eq!((c,p),(nc,np));}}}}}
 #[test] fn duplicate_rejected(){let p=json!({"uid":1,"currentAbility":10,"potentialAbility":20});assert!(indexed(vec![p.clone(),p]).is_err());}
}
