//! Fixed copy trial, available only with the explicit disposable-trial feature.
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
pub(super) fn run(cli:&Cli,raw:Value,m:&Plan,before:&BTreeMap<u32,Value>)->Result<()> {
    ensure!(cfg!(windows),"Windows disposable trial only");
    trial_plan(&raw,m,before)?;
    ensure!(cli.trial_confirm.as_deref()==Some("SOLO_COPIA_GIRONA_2028"),"explicit disposable trial confirmation required");
    let pid=cli.pid.context("explicit PID required")?;
    let original=cli.trial_original.as_ref().context("original path required")?.canonicalize()?;
    let copy=cli.trial_copy.as_ref().context("copy path required")?.canonicalize()?;
    ensure!(original!=copy && original.file_name().and_then(|n|n.to_str())==Some("GIRONA_TEST_2028v086.fm") && copy.file_name().and_then(|n|n.to_str())==Some("WDP_BETA_COPY.fm"),"invalid trial paths");
    let folder=copy.parent().context("copy folder required")?;
    let journal_parent=cli.journal.parent().context("journal directory required")?.canonicalize()?;
    let reservation=cli.trial_reservation.as_ref().context("staging reservation required")?.canonicalize()?;
    ensure!(folder==journal_parent.as_path() && reservation.parent()==Some(folder) && folder.file_name().and_then(|n|n.to_str())==Some("beta_copia_girona_2028") && cli.journal.file_name().and_then(|n|n.to_str())==Some("native.jsonl") && reservation.file_name().and_then(|n|n.to_str())==Some("reservation.json"),"invalid trial directory or journal");
    let receipt:Value=serde_json::from_reader(File::open(reservation)?)?;
    ensure!(receipt==json!({"status":"RESERVED_STAGING_ONLY","plan_sha":m.plan_sha,"write_authorized":false,"permanent_write_authorized":false,"game_writes_by_ledger":0}),"staging receipt mismatch");
    ensure!(file_sha(&original)?==TRIAL_CHECKPOINT && file_sha(&copy)?==TRIAL_CHECKPOINT,"original or copy differs");
    live(pid,m,before)?;
    let mut out=OpenOptions::new().create_new(true).write(true).open(&cli.journal)?;
    let process=Process::open_read_write(find_game(Some(pid))?)?;
    let session=Session::connect(process,ArraySource::ProfileFirst)?;
    let outcome=annual_write::run_native(raw,&session,&mut out)?;
    ensure!(file_sha(&original)?==TRIAL_CHECKPOINT && file_sha(&copy)?==TRIAL_CHECKPOINT,"protected save changed; do not save");
    ensure!(outcome==annual_write::Outcome::HeldNotPersisted,"trial not held: {:?}",outcome);
    Ok(())
}
