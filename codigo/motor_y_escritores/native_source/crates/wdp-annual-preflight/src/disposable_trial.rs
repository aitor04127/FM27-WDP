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
fn file_sha(p:&std::path::Path)->Result<String>{
    use std::io::Read;
    let mut f=File::open(p)?;let mut h=Sha256::new();let mut b=[0u8;65536];
    loop {let n=f.read(&mut b)?;if n==0{break;}h.update(&b[..n]);}
    Ok(format!("{:x}",h.finalize()))
}
#[cfg(feature="registered-copy-trial")]
fn registered_gate(m:&Plan,original:&std::path::Path,copy:&std::path::Path,root:&std::path::Path)->Result<()> {
    ensure!(m.loads>=2 && m.career!="fa9aeba8-7eac-5abc-adb3-7f614495edc7" && m.checkpoint!=TRIAL_CHECKPOINT,"registered-copy mode is not the fixed historical trial");
    let folder=root.join(&m.career).join(m.cycle_year.to_string());
    ensure!(copy.parent()==Some(folder.as_path()) && !original.starts_with(root) && original!=copy,"invalid registered copy workspace");
    ensure!(original.extension().and_then(|x|x.to_str()).is_some_and(|x|x.eq_ignore_ascii_case("fm")) && copy.file_name().and_then(|x|x.to_str())==Some("WDP_BETA_COPY.fm"),"invalid registered copy paths");
    Ok(())
}
pub(super) fn run(cli:&Cli,raw:Value,m:&Plan,before:&BTreeMap<u32,Value>)->Result<()> {
    ensure!(cfg!(windows),"Windows disposable trial only");
    if !cli.registered_copy {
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
    if !cli.registered_copy {
        ensure!(original!=copy && original.file_name().and_then(|n|n.to_str())==Some("GIRONA_TEST_2028v086.fm") && copy.file_name().and_then(|n|n.to_str())==Some("WDP_BETA_COPY.fm"),"invalid trial paths");
    }
    #[cfg(feature="registered-copy-trial")]
    if cli.registered_copy {
        let local=std::env::var_os("LOCALAPPDATA").context("LOCALAPPDATA required")?;
        let root=PathBuf::from(local).join("WDP").join("beta_registered").canonicalize()?;
        registered_gate(m,&original,&copy,&root)?;
    }
    let folder=copy.parent().context("copy folder required")?;
    let journal_parent=cli.journal.parent().context("journal directory required")?.canonicalize()?;
    let reservation=cli.trial_reservation.as_ref().context("staging reservation required")?.canonicalize()?;
    ensure!(folder==journal_parent.as_path() && reservation.parent()==Some(folder) && (cli.registered_copy || folder.file_name().and_then(|n|n.to_str())==Some("beta_copia_girona_2028")) && cli.journal.file_name().and_then(|n|n.to_str())==Some("native.jsonl") && reservation.file_name().and_then(|n|n.to_str())==Some("reservation.json"),"invalid trial directory or journal");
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
        assert!(registered_gate(&m,&PathBuf::from("source.fm"),&copy,&root).is_ok());
    }
    #[test] fn blocks_foreign_workspace_and_old_trial() {
        let mut m=plan();m.loads=2;let root=PathBuf::from("workspace");let copy=PathBuf::from("other/WDP_BETA_COPY.fm");
        assert!(registered_gate(&m,&PathBuf::from("source.fm"),&copy,&root).is_err());
        m.career="fa9aeba8-7eac-5abc-adb3-7f614495edc7".into();let copy=root.join(&m.career).join(m.cycle_year.to_string()).join("WDP_BETA_COPY.fm");
        assert!(registered_gate(&m,&PathBuf::from("source.fm"),&copy,&root).is_err());
    }
}
