"""Automatic read-only native preflight. Never invokes a writer or trial flags."""
import json
import subprocess
import tempfile
from pathlib import Path
from registro import sha_file, hex_valid

FLAGS=dict(write_authorized=False,permanent_write_authorized=False,native_save_identity_verified=False,game_writes=0)


def validate_receipt(receipt,plan):
    if (receipt.get('status')!='ANNUAL_LIVE_PREFLIGHT_MATCH' or receipt.get('plan_sha')!=plan['plan_sha'] or any(type(receipt.get(k)) is not int or receipt[k]!=v for k,v in dict(players=len(plan['baseline']),targets=len(plan['changes']),batches=(len(plan['changes'])+255)//256,writes=0).items()) or any(receipt.get(k) is not False for k in ('write_authorized','permanent_write_authorized','native_save_identity_verified'))):raise ValueError('Recibo nativo no coincide')
    return receipt

class NativePreflight:
    def __init__(self,root,*,runner=subprocess.run):self.root=Path(root);self.runner=runner
    def __call__(self,plan,state,read):
        def result(status,**kw):return dict(status=status,**kw,**FLAGS)
        manifest=self.root/'readonly_manifest.json';exe=self.root/'wdp-annual-preflight-readonly.exe'
        if not manifest.is_file() or not exe.is_file():return result('WAITING_NATIVE_READONLY_PACKAGE')
        try:
            if plan.get('schema')!=1 or plan.get('scope')!='ANNUAL_PA_PREFLIGHT_ONLY' or any(plan.get(k) is not False for k in ('write_authorized','permanent_write_authorized','native_save_identity_verified')):raise ValueError('Plan no seguro')
            m=json.loads(manifest.read_text(encoding='utf-8'));h=hex_valid(m['sha256'])
            if m.get('schema')!=1 or m.get('scope')!='READ_ONLY_NO_TRIAL_FEATURES' or sha_file(exe)[0]!=h:raise ValueError('Paquete nativo no coincide')
            if type(state.get('pid')) is not int or state['pid']<=0 or (state['career'],state['checkpoint'],state['date'],state['loads'],state['count'])!=(plan['career'],plan['checkpoint'],plan['date'],plan['loads'],len(plan['baseline'])):raise ValueError('Estado cambiado')
            def check_live():
                s=read()
                if (s['build'],s['game_date'],s['saves_loaded'],sorted(s['players'],key=lambda x:x['uid']))!=(plan['build'],plan['date'],plan['loads'],plan['baseline']):raise ValueError('Poblacion cambiada')
            check_live()
            with tempfile.TemporaryDirectory(prefix='wdp_native_readonly_') as td:
                inp=Path(td)/'plan.json';out=Path(td)/'receipt.json'
                inp.write_text(json.dumps(plan,ensure_ascii=False,allow_nan=False),encoding='utf-8')
                p=self.runner([str(exe),'--pid',str(state['pid']),'--input',str(inp),'--journal',str(out)],capture_output=True,timeout=300,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                if p.returncode!=0 or not out.is_file():raise ValueError('Preflight nativo bloqueado')
                r=validate_receipt(json.loads(out.read_text(encoding='utf-8')),plan)
            check_live()
            if sha_file(exe)[0]!=h or json.loads(manifest.read_text(encoding='utf-8'))!=m:raise ValueError('Paquete cambiado')
            return result(r['status'],plan_sha=r['plan_sha'],players=r['players'],targets=r['targets'],batches=r['batches'],native_target_sex_checked=True)
        except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError) as e:return result('BLOCKED_NATIVE_PREFLIGHT',error=str(e)[:300])
