"""Offline installed-package qualification with a synthetic OS seam, not a PTY.

Build/install both wheels explicitly first. No hardware or network is used here.
Native decoding, journal, study, measurements, replay and MCP are real consumers.
"""
from contextlib import redirect_stdout
from datetime import datetime, timezone
import argparse
import base64
import hashlib
import importlib.metadata as metadata
from importlib.resources import files
import importlib.util
import io as stdio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--product-wheel',type=Path,required=True)
    parser.add_argument('--net-wheel',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    root=args.output_dir.resolve(); root.mkdir(parents=True,exist_ok=False)
    source=Path(__file__).resolve().parents[1]
    report={'started_at':datetime.now(timezone.utc).isoformat(),'python':sys.version,
            'qualification':'synthetic_OS_seam_not_PTY_or_device','steps':[]}
    def save():
        (root/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    try:
        if sys.prefix==sys.base_prefix: raise ValueError('Require an isolated installed environment')
        import gaugelink, ciw, pytest
        from gaugelink import link_sdk
        from gaugelink.contracts import canonical
        from gaugelink.journal import Journal, validate_evidence
        from gaugelink.net_bridge import export_net
        from ciw import link_contract as c, link_study as study, link_study_io as io
        from ciw.control_contracts import validate_artifact
        from ciw.data_sources import descriptor, native_record
        for name,module,wheel in [('gaugelink',gaugelink,args.product_wheel),('ciw',ciw,args.net_wheel)]:
            package=Path(module.__file__).resolve().parent
            if not package.is_relative_to(Path(sys.prefix).resolve()):
                raise ValueError('Package imports outside isolated installation')
            with zipfile.ZipFile(wheel) as archive:
                expected={p:hashlib.sha256(archive.read(p)).hexdigest() for p in archive.namelist()
                          if p.startswith(name+'/') and not p.endswith('/')}
            actual={name+'/'+p.relative_to(package).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in package.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
            if expected!=actual: raise ValueError('Installed package differs from complete wheel inventory')
            if name=='gaugelink':
                if any(hashlib.sha256((source/'src'/p).read_bytes()).hexdigest()!=digest for p,digest in expected.items()):
                    raise ValueError('GaugeLink source differs from installed package')
            report[name]={'wheel_sha256':hashlib.sha256(wheel.read_bytes()).hexdigest(),
                          'package':str(package),'files':len(expected),'all_bytes_match':True}
        pins={'numpy':'2.4.3','cryptography':'46.0.0','websockets':'16.0','pytest':'9.0.2'}
        report['versions']={name:metadata.version(name) for name in pins}
        if report['versions']!=pins: raise ValueError('Exact dependency pins required')
        report['net_runtime']=study.runtime_identity()
        fixture=files('gaugelink').joinpath('fixtures')
        with Journal(root/'paired-data-source.sqlite3') as journal:
            manifest,_=journal.capture(fixture.joinpath('readings.jsonl').read_bytes(),
                fixture.joinpath('context.json').read_bytes(),'gaugelink.jsonl.v1')
            evidence=journal.load(manifest['capture_id'])
        source_record=export_net(evidence,dataset_id='gaugelink/paired-qualification')
        native=native_record(source_record)
        payload=base64.b64decode(''.join(native['metadata']['payload_chunks']),validate=True)
        validate_artifact(native,payload)
        if payload!=canonical(evidence) or validate_evidence(json.loads(payload))!=evidence:
            raise ValueError('Paired ciw.data_sources round-trip changed GaugeLink evidence bytes')
        source_descriptor=descriptor(source_record)
        if (source_record['schema']!='ciw.data-source.v1' or native['schema']!='ciw.artifact.v1'
                or source_descriptor['physical_validation']!='not_performed'
                or source_descriptor['state_admission']!='not_performed'):
            raise ValueError('Paired ciw.data_sources envelope changed qualification or admission authority')
        report['paired_data_source']={'module':'ciw.data_sources','required':True,
            'source_schema':source_record['schema'],'native_schema':native['schema'],
            'payload_bytes':len(payload),'payload_sha256':hashlib.sha256(payload).hexdigest(),
            'byte_preserving_round_trip':True,'physical_validation':'not_performed',
            'state_admission':'not_performed'}
        test=root/'test_acquisition.py';shutil.copyfile(source/'tests/test_acquisition.py',test)
        report['test_helper_sha256']=hashlib.sha256(test.read_bytes()).hexdigest()
        station_test=root/'test_station_bounds.py'
        shutil.copyfile(source/'tests/test_station_bounds.py',station_test)
        report['station_test_sha256']=hashlib.sha256(station_test.read_bytes()).hexdigest()
        report['product_scope_test_sha256']={}
        for name in ('test_readiness.py','test_core.py','test_station_health.py'):
            target=root/name
            shutil.copyfile(source/'tests'/name,target)
            report['product_scope_test_sha256'][name]=hashlib.sha256(target.read_bytes()).hexdigest()
        (root/'pytest.ini').write_text('[pytest]\n',encoding='utf-8')
        env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','PYTHONHOME','PYTEST_ADDOPTS','PYTEST_PLUGINS'}}
        env.update(PYTHONNOUSERSITE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
        def run(name,arguments,expected=0,input=None,timeout=180):
            command=[sys.executable,'-I',*arguments]
            child=subprocess.run(command,cwd=root,env=env,capture_output=True,input=input,timeout=timeout)
            (root/(name+'.log')).write_bytes(child.stdout+child.stderr)
            report['steps'].append({'name':name,'command':command,'exit_code':child.returncode,'timeout_s':timeout})
            if child.returncode!=expected: raise ValueError('Failed '+name)
            return child.stdout
        run('tests',['-m','pytest','-q','-c','pytest.ini','test_acquisition.py','test_station_bounds.py','test_readiness.py','test_core.py','test_station_health.py','--junitxml=installed.xml'],timeout=600)
        spec=importlib.util.spec_from_file_location('acquisition_test_support',test)
        helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        report['cases']={}
        for case in helper.corpus():
            name=case['name'];folder=root/name;folder.mkdir()
            raw=''.join(case['chunks']).encode('ascii');(folder/'original.bin').write_bytes(raw)
            profile=helper.profile(context=case['context'])
            (folder/'profile.json').write_bytes(c.bounded(profile))
            output=stdio.StringIO()
            with pytest.MonkeyPatch.context() as monkeypatch, redirect_stdout(output):
                terminal=helper.Terminal(monkeypatch,[part.encode('ascii') for part in case['chunks']]+[b''])
                status=link_sdk.main(['capture',str(folder/'profile.json'),'/dev/pts/42',
                    '--output-dir',str(folder/'capture'),'--duration','1','--idle-timeout','0.2',
                    '--max-bytes','8192','--max-chunks','64','--max-records','32','--allow-read','--allow-pty'])
            (folder/'capture-entrypoint.log').write_text(output.getvalue(),encoding='utf-8')
            if status or terminal.open_flags!=[7] or terminal.closed!=[42]: raise ValueError('Installed capture entrypoint failed')
            run(name+'-analysis-example',['-m','gaugelink.pinwheel','example','--instance-id','synthetic-case',
                '--expected-mean','0.03125','--target-uncertainty','0.1','--output',str(folder/'analysis.json')])
            result=json.loads(run(name+'-process',['-m','gaugelink.pinwheel','process',str(folder/'capture'),
                str(folder/'analysis.json'),'--output-dir',str(folder/'analysis')],2 if name=='interrupted' else 0))
            native=json.loads(run(name+'-inspect',['-m','ciw.link_study_cli','inspect',str(folder/'analysis/study')],
                                  2 if name=='interrupted' else 0))
            captured=c.loads((folder/'capture/capture.json').read_bytes())
            actual=helper.semantic_result(result,native,captured)
            if actual!=case['golden']: raise ValueError('Golden mismatch: '+name)
            from ciw.link_gateway import validate_capture
            restored=b''.join(c.unpack(row['raw'],c.MAX_RAW) for row in validate_capture(captured)['observations'])
            if restored!=raw: raise ValueError('Raw restoration mismatch')
            (folder/'restored.bin').write_bytes(restored)
            replay=json.loads(run(name+'-replay',['-m','ciw.link_study_cli','replay',str(folder/'analysis/study'),
                '--output-dir',str(folder/'replay')],2 if name=='interrupted' else 0))
            if replay['evidence_id']!=native['evidence_id'] or not set(replay['executions']).isdisjoint(native['executions']):
                raise ValueError('Replay lost origin or occurrence identity')
            messages=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'gaugelink-test','version':'1'}}},
                {'jsonrpc':'2.0','method':'notifications/initialized'},
                {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'net_inspect','arguments':{'artifact':'investigation','selector':['session','run','evidence_id']}}},
                {'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'net_execute','arguments':{'source':'investigation','graph':'other','attempt':'a'}}}]
            response=run(name+'-mcp',['-m','ciw.link_study_cli','mcp',str(folder/'analysis/study')],
                input=b''.join(json.dumps(m).encode()+b'\n' for m in messages))
            replies=[json.loads(line) for line in response.splitlines()]
            if len(replies)!=3 or replies[1]['result'].get('isError') or not replies[2]['result']['isError']:
                raise ValueError('Read-only MCP boundary failed')
            report['cases'][name]={'golden':actual,'raw_sha256':hashlib.sha256(raw).hexdigest(),
                'bytes':len(raw),'original_origin':'synthetic','replay_occurrences_distinct':True,'mcp_read_only':True,
                'unresolved':['physical instrument and hardware unknown','calibration and uncertainty absent']+
                    (['all component context absent'] if not case['context'] else ['material not established; method not validated'])}
        report['status']='PASS_SOFTWARE_SEAM_ONLY'
        report['finished_at']=datetime.now(timezone.utc).isoformat();save()
        print(json.dumps(report,indent=2));return 0
    except Exception as exc:
        report.update(status='FAILED',error=repr(exc));save();raise


if __name__=='__main__': raise SystemExit(main())
