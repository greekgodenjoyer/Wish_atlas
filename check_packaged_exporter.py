from pathlib import Path
import json, hashlib, subprocess, tempfile, struct
from PyInstaller.archive.readers import CArchiveReader
p=Path(__file__).resolve().parent
exe=p/'WishAtlasExport.exe'
def read_json(x): return json.loads(x.read_text('utf-8'))
raw=exe.read_bytes()
assert raw[:2]==b'MZ'
ofs=struct.unpack_from('<I',raw,0x3c)[0]
assert raw[ofs:ofs+4]==b'PE\0\0' and struct.unpack_from('<H',raw,ofs+4)[0]==0x8664
toc=CArchiveReader(str(exe)).toc
assert any('_tkinter' in n.lower() for n in toc)
assert any('wish_atlas_export' in n for n in toc)
def run(*args):
    return subprocess.run([str(exe),*map(str,args)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW).returncode
assert run('--self-test')==0
print('Binary self-test PASS',flush=True)
with tempfile.TemporaryDirectory(prefix='wish atlas R2 synthetic test ') as t:
    d=Path(t)
    result=d/'00 new history.json'
    assert run('--simulate','success','--output',result)==0
    demo=read_json(result)
    assert demo['uid']=='999999999999999999' and demo['format']=='wish-atlas-export-v1' and demo['demo'] is True
    assert [r['id'] for r in demo['records']]==[f'910000000000000000{i}' for i in range(1,5)]
    assert [r['gacha_type'] for r in demo['records']]==['301','400','301','302']
    assert 'SYNTHETIC_NEVER_EXPORT' not in result.read_text('utf-8')
    print('Fresh history 4 records (multi-page, overlap dedup) PASS',flush=True)
    for scenario in ('empty','repeat','uid-mismatch','expired','unavailable','cancelled'):
        new=d/(scenario+'.json')
        code=run('--simulate',scenario,'--output',new)
        assert code==(3 if scenario=='cancelled' else 2) and not new.exists(),scenario
        print('Failure no output: '+scenario+' PASS',flush=True)
    sentinel=d/'existing sentinel.json';sentinel.write_bytes(b'KEEP')
    assert run('--simulate','success','--output',sentinel)==2 and sentinel.read_bytes()==b'KEEP'
    print('No clobber PASS',flush=True)
    copy=d/'demo converted.json'
    assert run('--input',result,'--output',copy)==0 and read_json(copy)==demo
    print('Marker roundtrip PASS',flush=True)
    stripped=dict(demo);stripped.pop('demo')
    src=d/'missing marker.json';src.write_text(json.dumps(stripped),'utf-8')
    denied=d/'denied.json'
    assert run('--input',src,'--output',denied)==2 and not denied.exists()
    print('Reserved demo UID cannot become real PASS',flush=True)
    row={'uid':'123456789','id':'19000000000000000001','gacha_type':'301','name':'Test Item','item_type':'Character','rank_type':'5','time':'2026-12-01 09:00:00','extra':{'fake_secret':'DO_NOT_EXPORT'}}
    inp=d/'legacy user-owned synthetic data.json';inp.write_text(json.dumps({'wishes':[row],'authkey':'DO_NOT_EXPORT'}),'utf-8')
    original=inp.read_bytes()
    dst=d/'sanitized legacy output.json'
    assert run('--input',inp,'--output',dst)==0
    legacy=read_json(dst)
    assert legacy['uid']=='123456789' and legacy['records'][0]['id']==row['id']
    assert 'demo' not in legacy and 'DO_NOT_EXPORT' not in dst.read_text('utf-8') and original==inp.read_bytes()
    print('Real-format synthetic local converter regression PASS',flush=True)
    previous=d/'wish_history.json'
    previous.write_text(json.dumps({'wishes':[row],'banners':{},'unknown':'DO_NOT_EXPORT'}),'utf-8')
    previous_bytes=previous.read_bytes()
    new=d/'previous atlas converted.json'
    assert run('--previous-file',previous,'--output',new)==2 and not new.exists()
    print('Previous bridge consent required PASS',flush=True)
    argv=['--previous-file',previous,'--consent-previous-export','--output',new]
    assert run(*argv)==0
    previous_result=read_json(new)
    assert previous_result==legacy and previous.read_bytes()==previous_bytes
    existing=new.read_bytes()
    print('Fresh previous-app output accepted without game access PASS',flush=True)
    assert run(*argv)==2 and new.read_bytes()==existing and previous.read_bytes()==previous_bytes
    print('Bridge no-clobber PASS',flush=True)
    absent=d/'missing dir'/'wish_history.json'
    assert run('--previous-file',absent,'--consent-previous-export','--output',d/'absent output.json')==2 and not absent.exists() and not (d/'absent output.json').exists()
    print('No previous result: no fake file PASS',flush=True)
    previous.write_text('{"wishes":[]}', 'utf-8')
    empty=previous.read_bytes(); dst_empty=d/'empty bridge result.json'
    assert run('--previous-file',previous,'--consent-previous-export','--output',dst_empty)==2 and not dst_empty.exists() and previous.read_bytes()==empty
    print('Empty previous result: no fake success PASS',flush=True)
    previous.write_text(json.dumps({'wishes':[row,dict(row,uid='987654321',id='9100000000000000002')]}),'utf-8')
    dst_mixed=d/'mixed bridge result.json'
    assert run('--previous-file',previous,'--consent-previous-export','--output',dst_mixed)==2 and not dst_mixed.exists()
    print('Mixed UID previous result refused PASS',flush=True)
    assert run('--previous-file',inp,'--consent-previous-export','--output',d/'wrong name.json')==2 and not (d/'wrong name.json').exists()
    print('Exact previous filename required PASS',flush=True)
    previous.write_bytes(previous_bytes)
    assert run('--previous-file',previous,'--consent-previous-export','--output',previous)==2 and previous.read_bytes()==previous_bytes
    print('Previous source overwrite refused PASS',flush=True)
manifest={'format':'wish-atlas-helper-manifest-v1','version':'3.0.0','filename':exe.name,'platform':'Windows x64','size_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'self_test':'PASS','source_tests':50,'packaged_synthetic_checks':20,'offline':True,'unsigned':True,'previous_bridge':'Explicit existing trusted app launch; separate consent before probing exact local result path. CLI previous-file requires consent-previous-export. No auto-discovery.','direct_game_acquisition':'unavailable-unverified','scope':'Explicitly chosen local JSON conversion, offline demonstration, and optional existing trusted local WishAtlas app bridge. The old app is launched only with separate consent and runs independently. Its exact result is probed/read only after another explicit consent. No credential retrieval, log discovery or game-provider requests by this helper. Direct game acquisition is unavailable/unverified. No install.','inputs':['Atlas wishes/banners','UIGF enriched list','UIGF v4 hk4e enriched profiles','wish-atlas-export-v1'],'schema':'wish-atlas-export-v1','demo_uid':'999999999999999999','synthetic_scenarios':['success','empty','repeat','uid-mismatch','expired','unavailable','cancelled'],'demo_marker':True,'ui_test':'Tk runtime bundled, GUI not visibly launched on user desktop; external app launch mocked; no game account read or contacted.'}
(p/'exporter-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n','utf-8')
print(json.dumps(manifest,ensure_ascii=True),flush=True)
