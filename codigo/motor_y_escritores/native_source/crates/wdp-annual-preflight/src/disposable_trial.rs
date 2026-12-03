//! Explicit copy trials. Registered-copy mode requires an additional feature.
use super::*;

// This is not a production authorization. The loaded filename cannot be
// proven natively. Operator confirmation plus a new load and the exact
// previously validated population are required for this disposable trial.
const TRIAL_CHECKPOINT: &str = "0680bef63fb5ddf37a26504c130d0f52e1aa8811623fce4a2897f95d1c3a9af6";
const TRIAL_PLAN: &str = "0501a2c00e955cc98a3a61f553989e809c041f4a30314673d434b13eefc8495e";
pub(super) fn trial_plan(raw:&Value,m:&Plan,before:&BTreeMap<u32,Value>)->Result<()> {
    ensure!(m.checkpoint==TRIAL_CHECKPOINT && m.career=="fa9aeba8-7eac-5abc-adb3-7f614495edc7" && m.date==20280621 && m.cycle_year==2028 && m.due_date=="2028-06-20" && m.loads>=2 && before.len()==64327 && m.changes.len()==184,"not the fixed disposable Girona trial");
    let mut reference=raw.clone();
    reference.as_object_mut().context("invalid reference")?.remove("plan_sha");
    reference["loads"]=json!(1);
    ensure!(sha(&reference)?==TRIAL_PLAN,"not the previously verified plan"); Ok(())
}
#[cfg(feature="sports-copy-trial")]
fn sports_gate(raw:&Value,m:&Plan,count:usize)->Result<()> {
    ensure!(m.checkpoint==TRIAL_CHECKPOINT && m.career=="fa9aeba8-7eac-5abc-adb3-7f614495edc7" && m.date==20280621 && m.cycle_year==2028 && m.due_date=="2028-06-20" && m.loads>=2 && count==64327 && m.changes.len()==13,"not the fixed sports Girona trial");
    ensure!(sha(&raw["changes"])?=="9d87bce611f1bf7d5d9175b484847c5329a6573f620b44b7fa2843f6a1d61bcd","sports targets differ");
    Ok(())
}
#[cfg(feature="sports-copy-trial")]
fn historical_projection(before:&BTreeMap<u32,Value>,intents:&Value)->Result<String> {
    let mut after=before.clone();let mut seen=HashSet::new();
    for t in intents.as_array().context("invalid historical intents")? {
        let u=uid(t)?;
        let p=after.get_mut(&u).context("missing historical UID")?;
        ensure!(t["status"]=="INTENT" && t["field"]=="pa" && seen.insert(u) && p["potentialAbility"]==t["old"],"historical population mismatch");
        p["potentialAbility"]=t["new"].clone();
    }
    sha(&Value::Array(after.into_values().collect()))
}
#[cfg(feature="sports-copy-trial")]
fn restore_historical_names(before:&BTreeMap<u32,Value>,names:&Value)->Result<BTreeMap<u32,Value>> {
    let names=names.as_object().context("invalid historical names proof")?;
    ensure!(names.len()==2,"invalid historical name proof size");
    let mut restored=before.clone();
    for u in [2002100857_u32,2002120123_u32] {
        let old=names.get(&u.to_string()).and_then(Value::as_str).context("missing historical name")?;
        let row=restored.get_mut(&u).context("missing historical name UID")?;
        ensure!(row["name"].is_string(),"invalid live short name");
        row["name"]=json!(old);
    }
    Ok(restored)
}
#[cfg(feature="sports-copy-trial")]
fn sports_reference(before:&BTreeMap<u32,Value>,names:&Value)->Result<()> {
    let restored=restore_historical_names(before,names)?;
    let intents:Value=serde_json::from_str(include_str!("../fixtures/historical_pa_intents.json"))?;
    ensure!(intents.as_array().context("invalid historical intents")?.len()==184 &&
        historical_projection(&restored,&intents)?=="064d90f4bd6400e58f103794ab71b1faa430481cb0f41c61e8f5cdaefe6ba2b8","population differs from prior native trial");
    Ok(())
}
fn file_sha(p:&std::path::Path)->Result<String>{
    use std::io::Read;
    let mut f=File::open(p)?;let mut h=Sha256::new();let mut b=[0u8;65536];
    loop {let n=f.read(&mut b)?;if n==0{break;}h.update(&b[..n]);}
    Ok(format!("{:x}",h.finalize()))
}
#[cfg(feature="registered-copy-trial")]
fn registered_gate(m:&Plan,original:&std::path::Path,copy:&std::path::Path,work:&std::path::Path,root:&std::path::Path)->Result<()> {
    ensure!(m.loads>=2 && m.career!="fa9aeba8-7eac-5abc-adb3-7f614495edc7" && m.checkpoint!=TRIAL_CHECKPOINT,"registered-copy mode is not the fixed historical trial");
    let folder=root.join(&m.career).join(m.cycle_year.to_string());
    ensure!(work==folder.as_path() && !original.starts_with(root) && original!=copy,"invalid registered copy workspace");
    let name=format!("WDP_{}_{}_COPY.fm",m.career,m.cycle_year);
    let legacy=copy.parent()==Some(folder.as_path()) && copy.file_name().and_then(|x|x.to_str())==Some("WDP_BETA_COPY.fm");
    let in_games=original.parent()==copy.parent() && copy.file_name().and_then(|x|x.to_str())==Some(name.as_str());
    ensure!(original.extension().and_then(|x|x.to_str()).is_some_and(|x|x.eq_ignore_ascii_case("fm")) && (legacy || in_games),"invalid registered copy paths");
    Ok(())
}
#[cfg(feature="sports-copy-trial")]
fn sports_paths(original:&std::path::Path,copy:&std::path::Path,work:&std::path::Path,root:&std::path::Path)->Result<()> {
    ensure!(original!=copy && original.parent()==copy.parent() && !original.starts_with(root) &&
        original.file_name().and_then(|n|n.to_str())==Some("GIRONA_TEST_2028v086.fm") &&
        copy.file_name().and_then(|n|n.to_str())==Some("WDP_SPORTS_GIRONA_2028_COPY.fm") &&
        work==root.join("ensayo_2028").as_path(),"invalid sports copy or workspace paths");
    Ok(())
}
pub(super) fn run(cli:&Cli,raw:Value,m:&Plan,before:&BTreeMap<u32,Value>)->Result<()> {
    ensure!(cfg!(windows),"Windows disposable trial only");
    let sports=cli.trial_confirm.as_deref()==Some("SOLO_COPIA_DEPORTIVA_GIRONA");
    if sports {
        ensure!(!cli.registered_copy,"incompatible trial modes");
        #[cfg(not(feature="sports-copy-trial"))]
        anyhow::bail!("sports copy trial feature is disabled");
        #[cfg(feature="sports-copy-trial")]
        {
            sports_gate(&raw,m,before.len())?;
        }
    } else if !cli.registered_copy {
        trial_plan(&raw,m,before)?;
        ensure!(cli.trial_confirm.as_deref()==Some("SOLO_COPIA_GIRONA_2028"),"explicit disposable trial confirmation required");
    } else {
        #[cfg(not(feature="registered-copy-trial"))]
        anyhow::bail!("registered copy trial feature is disabled");
        #[cfg(feature="registered-copy-trial")]
        ensure!(cli.trial_confirm.as_deref()==Some("SOLO_COPIA_REGISTRADA"),"explicit registered copy confirmation required");
    }
    let pid=cli.pid.context("explicit PID required")?;
    let original=cli.trial_original.as_ref().context("original path required")?.canonicalize()?;
    let copy=cli.trial_copy.as_ref().context("copy path required")?.canonicalize()?;
    if !cli.registered_copy && !sports {
        ensure!(original!=copy && original.file_name().and_then(|n|n.to_str())==Some("GIRONA_TEST_2028v086.fm") && copy.file_name().and_then(|n|n.to_str())==Some("WDP_BETA_COPY.fm"),"invalid trial paths");
    }
    let journal_parent=cli.journal.parent().context("journal directory required")?.canonicalize()?;
    #[cfg(feature="registered-copy-trial")]
    if cli.registered_copy {
        let local=std::env::var_os("LOCALAPPDATA").context("LOCALAPPDATA required")?;
        let root=PathBuf::from(local).join("WDP").join("beta_registered").canonicalize()?;
        registered_gate(m,&original,&copy,&journal_parent,&root)?;
    }
    let folder=if sports || cli.registered_copy {journal_parent.as_path()} else {copy.parent().context("copy folder required")?};
    if sports {
        let local=std::env::var_os("LOCALAPPDATA").context("LOCALAPPDATA required")?;
        let root=PathBuf::from(local).join("WDP").join("beta_deportiva_nativa").canonicalize()?;
        #[cfg(feature="sports-copy-trial")]
        {
            sports_paths(&original,&copy,folder,&root)?;
            let proof:Value=serde_json::from_reader(File::open(folder.join("historical_names.json"))?)?;
            sports_reference(before,&proof)?;
        }
    }
    let reservation=cli.trial_reservation.as_ref().context("staging reservation required")?.canonicalize()?;
    ensure!(folder==journal_parent.as_path() && reservation.parent()==Some(folder) && (cli.registered_copy || sports || folder.file_name().and_then(|n|n.to_str())==Some("beta_copia_girona_2028")) && cli.journal.file_name().and_then(|n|n.to_str())==Some("native.jsonl") && reservation.file_name().and_then(|n|n.to_str())==Some("reservation.json"),"invalid trial directory or journal");
    let receipt:Value=serde_json::from_reader(File::open(reservation)?)?;
    ensure!(receipt==json!({"status":"RESERVED_STAGING_ONLY","plan_sha":m.plan_sha,"write_authorized":false,"permanent_write_authorized":false,"game_writes_by_ledger":0}),"staging receipt mismatch");
    let checkpoint=if cli.registered_copy {m.checkpoint.as_str()} else {TRIAL_CHECKPOINT};
    ensure!(file_sha(&original)?==checkpoint && file_sha(&copy)?==checkpoint,"original or copy differs");
    live(pid,m,before)?;
    let mut out=OpenOptions::new().create_new(true).write(true).open(&cli.journal)?;
    let process=Process::open_read_write(find_game(Some(pid))?)?;
    let session=Session::connect(process,ArraySource::ProfileFirst)?;
    let outcome=annual_write::run_native(raw,&session,&mut out)?;
    ensure!(file_sha(&original)?==checkpoint && file_sha(&copy)?==checkpoint,"protected save changed; do not save");
    ensure!(outcome==annual_write::Outcome::HeldNotPersisted,"trial not held: {:?}",outcome);
    Ok(())
}

#[cfg(all(test,feature="registered-copy-trial"))]
mod registered_tests {
    use super::*;
    fn plan()->Plan {let raw:Value=serde_json::from_str(include_str!("../fixtures/python_plan.json")).unwrap();let(m,_)=validate(raw).unwrap();m}
    #[test] fn arbitrary_registered_paths() {
        let mut m=plan();m.loads=2;m.career="11111111-2222-4333-8444-555555555555".into();let root=PathBuf::from("workspace");let copy=root.join(&m.career).join(m.cycle_year.to_string()).join("WDP_BETA_COPY.fm");
        assert!(registered_gate(&m,&PathBuf::from("source.fm"),&copy,copy.parent().unwrap(),&root).is_ok());
    }
    #[test] fn registered_copy_in_games_with_reserved_name_and_workspace() {
        let mut m=plan();m.loads=2;m.career="11111111-2222-4333-8444-555555555555".into();
        let root=PathBuf::from("workspace");let work=root.join(&m.career).join(m.cycle_year.to_string());
        let original=PathBuf::from("games/source.fm");let copy=PathBuf::from("games").join(format!("WDP_{}_{}_COPY.fm",m.career,m.cycle_year));
        assert!(registered_gate(&m,&original,&copy,&work,&root).is_ok());
        assert!(registered_gate(&m,&original,&copy,&root,&root).is_err());
        assert!(registered_gate(&m,&original,&original,&work,&root).is_err());
        assert!(registered_gate(&m,&original,&PathBuf::from("games/other.fm"),&work,&root).is_err());
        assert!(registered_gate(&m,&original,&PathBuf::from("elsewhere").join(copy.file_name().unwrap()),&work,&root).is_err());
    }
    #[test] fn blocks_foreign_workspace_and_old_trial() {
        let mut m=plan();m.loads=2;let root=PathBuf::from("workspace");let copy=PathBuf::from("other/WDP_BETA_COPY.fm");
        assert!(registered_gate(&m,&PathBuf::from("source.fm"),&copy,copy.parent().unwrap(),&root).is_err());
        m.career="fa9aeba8-7eac-5abc-adb3-7f614495edc7".into();let copy=root.join(&m.career).join(m.cycle_year.to_string()).join("WDP_BETA_COPY.fm");
        assert!(registered_gate(&m,&PathBuf::from("source.fm"),&copy,copy.parent().unwrap(),&root).is_err());
    }
}

#[cfg(all(test,feature="sports-copy-trial"))]
mod sports_tests {
    use super::*;
    #[test] fn sports_copy_in_games_and_evidence_in_appdata() {
        let original=PathBuf::from("games/GIRONA_TEST_2028v086.fm");
        let copy=PathBuf::from("games/WDP_SPORTS_GIRONA_2028_COPY.fm");
        let root=PathBuf::from("appdata/beta_deportiva_nativa");let work=root.join("ensayo_2028");
        assert!(sports_paths(&original,&copy,&work,&root).is_ok());
        assert!(sports_paths(&original,&original,&work,&root).is_err());
        assert!(sports_paths(&original,&PathBuf::from("games/WDP_BETA_COPY.fm"),&work,&root).is_err());
        assert!(sports_paths(&original,&work.join("WDP_SPORTS_GIRONA_2028_COPY.fm"),&work,&root).is_err());
        assert!(sports_paths(&original,&copy,&root,&root).is_err());
    }
    fn fixture()->(Value,Plan) {
        let mut raw:Value=serde_json::from_str(include_str!("../fixtures/python_plan.json")).unwrap();
        raw["career"]=json!("fa9aeba8-7eac-5abc-adb3-7f614495edc7");
        raw["checkpoint"]=json!(TRIAL_CHECKPOINT);
        raw["date"]=json!(20280621);raw["cycle_year"]=json!(2028);
        raw["due_date"]=json!("2028-06-20");raw["loads"]=json!(2);
        raw["changes"]=serde_json::from_str(include_str!("../fixtures/sports_targets.json")).unwrap();
        let plan:Plan=serde_json::from_value(raw.clone()).unwrap();
        (raw,plan)
    }
    #[test] fn historical_projection_is_read_only_and_strict() {
        let before=BTreeMap::from([(1,json!({"uid":1,"potentialAbility":150}))]);
        let intents=json!([{"uid":1,"field":"pa","status":"INTENT","old":150,"new":151}]);
        let expected=json!([{"uid":1,"potentialAbility":151}]);
        assert_eq!(historical_projection(&before,&intents).unwrap(),sha(&expected).unwrap());
        assert_eq!(before[&1]["potentialAbility"],json!(150));
        let bad=json!([{"uid":1,"field":"pa","status":"INTENT","old":149,"new":151}]);
        assert!(historical_projection(&before,&bad).is_err());
    }
    #[test] fn historical_name_projection_is_narrow_and_read_only() {
        let before=BTreeMap::from([
            (2002100857,json!({"uid":2002100857_u32,"name":"Live A","fullName":"Full A","potentialAbility":150})),
            (2002120123,json!({"uid":2002120123_u32,"name":"Live B","fullName":"Full B","potentialAbility":151}))]);
        let names=json!({"2002100857":"Old A","2002120123":"Old B"});
        let restored=restore_historical_names(&before,&names).unwrap();
        assert_eq!(restored[&2002100857],json!({"uid":2002100857_u32,"name":"Old A","fullName":"Full A","potentialAbility":150}));
        assert_eq!(before[&2002100857]["name"],"Live A");
        assert!(restore_historical_names(&before,&json!({"2002100857":"Old A","3":"Old B"})).is_err());
        assert!(restore_historical_names(&before,&json!({"2002100857":"Old A","2002120123":42})).is_err());
        assert!(restore_historical_names(&before,&json!({"2002100857":"Old A","2002120123":"Old B","3":"Other"})).is_err());
    }
    #[test] fn exact_sports_targets() {
        let(raw,m)=fixture();assert!(sports_gate(&raw,&m,64327).is_ok());
    }
    #[test] fn wrong_targets_and_population_blocked() {
        let(mut raw,mut m)=fixture();assert!(sports_gate(&raw,&m,64326).is_err());
        m.loads=1;assert!(sports_gate(&raw,&m,64327).is_err());m.loads=2;
        raw["changes"][0]["new_pa"]=json!(164);
        assert!(sports_gate(&raw,&m,64327).is_err());
    }
}
