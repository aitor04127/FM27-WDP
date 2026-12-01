//! Development-only annual PA transaction core. No CLI route, writable process
//! opening, authorization, save operation or applied-ledger promotion is provided.
//! A future coordinator must establish those independently. The preflight CLI
//! remains read-only. Uses the same validated plan and full-population audits.
use super::{BUILD, Plan, Row, birthday, index, pair, same, sha, validate};
use anyhow::{Context, Result, ensure};
use fmlibre_core::{Entity, Field, Session, Target};
use serde_json::{Value, json};
use std::{collections::BTreeMap, fs::File, io::Write};

type Population = BTreeMap<u32, Value>;
trait Backend {
    fn audit(&self, expected: &Population) -> Result<()>;
    fn read(&self, r: &Row) -> Result<(i64,i64)>;
    fn change_pa(&mut self, r: &Row, old: i64, new: i64) -> Result<()>;
}
trait Journal { fn append(&mut self, v: Value) -> Result<()>; }
impl Journal for File {
    fn append(&mut self,v:Value)->Result<()> {
        serde_json::to_writer(&mut *self,&v)?;
        self.write_all(b"\n")?; self.sync_all()?; Ok(())
    }
}
#[derive(Debug, PartialEq, Eq)]
enum Outcome { HeldNotPersisted, RestoredVerified, RecoveryRequired }

/// The backend cannot be reached through the preflight command. The only
/// mutation primitive accepts expected PA; there is no CA write operation.
fn execute(raw: Value, backend: &mut impl Backend, journal: &mut impl Journal) -> Result<Outcome> {
    let (plan,before)=validate(raw)?;
    let mut after=before.clone();
    for r in &plan.changes {after.get_mut(&r.uid).context("missing UID")?["potentialAbility"]=json!(r.new_pa);}
    ensure!(sha(&Value::Array(after.values().cloned().collect()))?==plan.expected_sha,"expected SHA mismatch");
    backend.audit(&before)?;
    for r in &plan.changes {ensure!(backend.read(r)?==(r.ca,r.pa),"target mismatch before transaction");}
    journal.append(json!({"status":"ANNUAL_INTENT_START","plan_sha":plan.plan_sha,"career":plan.career,"cycle_year":plan.cycle_year,"checkpoint":plan.checkpoint,"targets":plan.changes.len(),"expected_sha":plan.expected_sha,"applied":false}))?;
    let mut attempted=Vec::new();
    let result=(||->Result<()> {
        for r in &plan.changes {
            ensure!(backend.read(r)?==(r.ca,r.pa),"stale target before write");
            // Durable intent precedes each write. Include the attempted row even
            // if the API returns an error after touching memory.
            journal.append(json!({"status":"INTENT","uid":r.uid,"field":"pa","old":r.pa,"new":r.new_pa}))?;
            attempted.push(r);
            backend.change_pa(r,r.pa,r.new_pa)?;
            ensure!(backend.read(r)?==(r.ca,r.new_pa),"readback mismatch");
        }
        backend.audit(&after)?;
        journal.append(json!({"status":"ANNUAL_HELD_NOT_PERSISTED","plan_sha":plan.plan_sha,"targets":plan.changes.len(),"expected_sha":plan.expected_sha,"applied":false}))?;
        Ok(())
    })();
    if result.is_ok() {return Ok(Outcome::HeldNotPersisted);}
    // Never force an unexpected value back. The backend rechecks session and
    // uses conditional writes. A failed journal must not prevent restoration.
    let mut restored=true;
    for r in attempted.iter().rev() {
        let step=(||->Result<()> {
            match backend.read(r)? {
                (ca,pa) if ca==r.ca && pa==r.pa => (),
                (ca,pa) if ca==r.ca && pa==r.new_pa => backend.change_pa(r,r.new_pa,r.pa)?,
                _ => anyhow::bail!("unexpected field state; no force restore"),
            }
            ensure!(backend.read(r)?==(r.ca,r.pa),"restore mismatch"); Ok(())
        })();
        if step.is_err() {restored=false;}
    }
    if backend.audit(&before).is_err(){restored=false;}
    let state=if restored {"ANNUAL_RESTORED_VERIFIED"}else{"ANNUAL_RECOVERY_REQUIRED"};
    // Without a durable final receipt, the transaction must remain pending.
    if journal.append(json!({"status":state,"plan_sha":plan.plan_sha,"attempted":attempted.len(),"applied":false,"error":format!("{:#}",result.unwrap_err())})).is_err() {restored=false;}
    Ok(if restored {Outcome::RestoredVerified}else{Outcome::RecoveryRequired})
}

/// Real session adapter, compiled but NOT exposed or constructed by any CLI.
/// No process is opened here. The future authorized caller supplies a Session.
struct NativeBackend<'a> {
    session: &'a Session, plan: &'a Plan, ca: Field, pa: Field, targets: BTreeMap<u32,Target>,
}
impl<'a> NativeBackend<'a> {
    fn new(session:&'a Session,plan:&'a Plan,before:&Population)->Result<Self>{
        ensure!(session.known_build() && session.fingerprint.to_string()==BUILD && same(session,plan),"unsupported session");
        let players=session.players()?;
        let actual=index(players.iter().map(serde_json::to_value).collect::<std::result::Result<Vec<_>,_>>()?)?;
        ensure!(&actual==before && same(session,plan),"population mismatch");
        let ca=session.field(Entity::Player,"current_ability")?;
        let pa=session.field(Entity::Player,"potential_ability")?;
        ensure!(session.field_lock(&ca).is_none() && session.field_lock(&pa).is_none(),"ability locked");
        let by_uid:BTreeMap<_,_>=players.iter().map(|p|(p.uid,p)).collect();
        let mut targets=BTreeMap::new();
        for r in &plan.changes {
            let p=by_uid.get(&r.uid).context("missing target")?;
            ensure!(p.woman==Some(false) && p.date_of_birth.map(|d|d.to_number())==Some(r.birth) && birthday(&actual[&r.uid])?==r.birth && pair(&actual[&r.uid])?==(r.ca,r.pa),"target identity mismatch");
            targets.insert(r.uid,p.target());
        }
        let backend=Self{session,plan,ca,pa,targets};
        for r in &plan.changes {ensure!(backend.read(r)?==(r.ca,r.pa),"target field mismatch");}
        Ok(backend)
    }
    fn check(&self)->Result<()> {ensure!(same(self.session,self.plan),"session changed");Ok(())}
}
/// Future integration point. Deliberately unreachable from the preflight CLI.
fn run_native(raw:Value, session:&Session, journal:&mut File)->Result<Outcome>{
    let (plan,before)=validate(raw.clone())?;
    let mut backend=NativeBackend::new(session,&plan,&before)?;
    execute(raw,&mut backend,journal)
}
impl Backend for NativeBackend<'_> {
    fn audit(&self,expected:&Population)->Result<()> {
        self.check()?;
        let actual=index(self.session.players()?.iter().map(serde_json::to_value).collect::<std::result::Result<Vec<_>,_>>()?)?;
        ensure!(&actual==expected,"population mismatch"); self.check()
    }
    fn read(&self,r:&Row)->Result<(i64,i64)> {
        self.check()?; let t=self.targets.get(&r.uid).context("unknown target")?;
        let result=(self.session.read_field(t,&self.ca)?,self.session.read_field(t,&self.pa)?);
        self.check()?; Ok(result)
    }
    fn change_pa(&mut self,r:&Row,old:i64,new:i64)->Result<()> {
        ensure!((old,new)==(r.pa,r.new_pa)||(old,new)==(r.new_pa,r.pa),"not a plan PA change");
        ensure!(self.read(r)?==(r.ca,old),"stale PA or CA");
        let t=self.targets.get(&r.uid).context("unknown target")?;
        self.check()?; self.session.write_field_if(t,&self.pa,old,new)?; self.check()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Fake { pop:Population, calls:usize, fail_after:Option<usize>, changed_session:bool, lose_session_after:Option<usize> }
    impl Backend for Fake {
        fn audit(&self,expected:&Population)->Result<()> {ensure!(!self.changed_session && &self.pop==expected,"audit failed");Ok(())}
        fn read(&self,r:&Row)->Result<(i64,i64)>{ensure!(!self.changed_session,"session changed");pair(&self.pop[&r.uid])}
        fn change_pa(&mut self,r:&Row,old:i64,new:i64)->Result<()>{ensure!(self.read(r)?==(r.ca,old),"old mismatch");self.calls+=1;self.pop.get_mut(&r.uid).unwrap()["potentialAbility"]=json!(new);if self.lose_session_after==Some(self.calls){self.changed_session=true;anyhow::bail!("session changed");}ensure!(self.fail_after!=Some(self.calls),"failed after touching PA");Ok(())}
    }
    #[derive(Default)] struct Log { rows:Vec<Value>, fail_at:Option<usize> }
    impl Journal for Log {fn append(&mut self,v:Value)->Result<()>{ensure!(self.fail_at!=Some(self.rows.len()),"journal failed");self.rows.push(v);Ok(())}}
    fn data()->(Value,Fake){let raw:Value=serde_json::from_str(include_str!("../fixtures/python_plan.json")).unwrap();let (_,pop)=validate(raw.clone()).unwrap();(raw,Fake{pop,calls:0,fail_after:None,changed_session:false,lose_session_after:None})}
    #[test] fn holds_257_and_never_marks_applied(){let(raw,mut f)=data();let mut j=Log::default();assert_eq!(execute(raw.clone(),&mut f,&mut j).unwrap(),Outcome::HeldNotPersisted);assert_eq!(f.calls,257);assert_eq!(sha(&Value::Array(f.pop.into_values().collect())).unwrap(),raw["expected_sha"].as_str().unwrap());assert_eq!(j.rows.last().unwrap()["applied"],json!(false));}
    #[test] fn rollback_includes_failed_write(){let(raw,mut f)=data();let before=f.pop.clone();f.fail_after=Some(3);assert_eq!(execute(raw,&mut f,&mut Log::default()).unwrap(),Outcome::RestoredVerified);assert_eq!(f.pop,before);assert_eq!(f.calls,6);}
    #[test] fn session_change_prevents_rollback(){let(raw,mut f)=data();f.lose_session_after=Some(2);let mut j=Log::default();assert_eq!(execute(raw,&mut f,&mut j).unwrap(),Outcome::RecoveryRequired);assert_eq!(f.calls,2);}
    #[test] fn journal_failure_restores_but_keeps_pending(){let(raw,mut f)=data();let before=f.pop.clone();let mut j=Log{rows:vec![],fail_at:Some(2)};assert_eq!(execute(raw,&mut f,&mut j).unwrap(),Outcome::RecoveryRequired);assert_eq!(f.pop,before);assert_eq!(f.calls,2);}
    #[test] fn stale_population_never_writes(){let(raw,mut f)=data();f.pop.values_mut().next().unwrap()["potentialAbility"]=json!(199);assert!(execute(raw,&mut f,&mut Log::default()).is_err());assert_eq!(f.calls,0);}
    #[test] fn invalid_plan_never_writes(){let(mut raw,mut f)=data();raw["changes"][0]["new_ca"]=json!(101);assert!(execute(raw,&mut f,&mut Log::default()).is_err());assert_eq!(f.calls,0);}
    #[test] fn failure_of_final_journal_restores_all(){let(raw,mut f)=data();let before=f.pop.clone();let mut j=Log{rows:vec![],fail_at:Some(258)};assert_eq!(execute(raw,&mut f,&mut j).unwrap(),Outcome::RecoveryRequired);assert_eq!(f.pop,before);assert_eq!(f.calls,514);}
}
