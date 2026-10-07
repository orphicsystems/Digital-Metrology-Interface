"""Check installed reference integration and inherited SDK/pinwheel paths.

This is a selected suite; the original core and optional data-owner bridge
regressions remain separate. No source-import fallback.

Run in an explicitly provisioned isolated venv. No dependency install, downloads,
physical hardware, data sharing, source copying or simulated passing provider.
"""
from datetime import datetime, timezone
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--net-wheel',required=True,type=Path)
    parser.add_argument('--product-wheel',required=True,type=Path)
    parser.add_argument('--output-dir',required=True,type=Path)
    args=parser.parse_args()
    root=args.output_dir.resolve();root.mkdir(parents=True,exist_ok=False)
    source=Path(__file__).resolve().parents[1]
    result={'started_at':datetime.now(timezone.utc).isoformat(),'status':'RUNNING','physical_qualification':False,
            'versions':{p:importlib.metadata.version(p) for p in ('numpy','cryptography','pytest','websockets')},'steps':[]}
    try:
        if sys.prefix==sys.base_prefix:raise ValueError('Use an isolated, explicitly provisioned virtual environment')
        import gaugelink, gaugelink.references, ciw.link_references, ciw.link_reference_io
        for prefix,path in (('gaugelink/',args.product_wheel),('ciw/',args.net_wheel)):
            with zipfile.ZipFile(path) as z:
                expected={name:hashlib.sha256(z.read(name)).hexdigest() for name in z.namelist() if name.startswith(prefix) and not name.endswith('/')}
            module=sys.modules[prefix.rstrip('/')]
            package=Path(module.__file__).resolve().parent
            if not package.is_relative_to(Path(sys.prefix).resolve()):raise ValueError('Package imported outside isolated installation')
            actual={prefix+str(p.relative_to(package)).replace(os.sep,'/') for p in package.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
            if actual!=set(expected):raise ValueError('Installed/wheel package inventory differs')
            for name,digest in expected.items():
                if hashlib.sha256((package.parent/name).read_bytes()).hexdigest()!=digest:raise ValueError('Installed bytes differ from wheel')
                if prefix=='gaugelink/' and hashlib.sha256((source/'src'/name).read_bytes()).hexdigest()!=digest:raise ValueError('Product source differs from installed wheel')
            result[prefix.rstrip('/')+'_package']={'files':len(expected),'wheel_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'all_bytes_match':True}
        tests=['test_link_sdk.py','test_pinwheel.py','test_references.py','test_reference_catalog.py']
        for name in [*tests, 'pty_support.py']:shutil.copyfile(source/'tests'/name,root/name)
        (root/'pytest.ini').write_text('[pytest]\n')
        env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','PYTHONHOME','PYTEST_ADDOPTS','PYTEST_PLUGINS'}}
        env.update(PYTHONNOUSERSITE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
        def run(name,args):
            child=subprocess.run([sys.executable,'-I',*args],cwd=root,env=env,capture_output=True,text=True,timeout=240)
            (root/(name+'.log')).write_text(child.stdout+child.stderr)
            result['steps'].append({'name':name,'exit_code':child.returncode})
            if child.returncode:raise ValueError('Installed step failed: '+name)
            return child.stdout
        run('installed-tests',['-m','pytest','-q','-c','pytest.ini','-o','pythonpath=',*tests,'--junitxml=installed.xml'])
        cases=ET.parse(root/'installed.xml').findall('.//testcase')
        if not cases or any(any(c.find(k) is not None for k in ('failure','error','skipped')) for c in cases):raise ValueError('Require zero-failure, zero-skip selected suite')
        result['tests']=len(cases)
        result['scope']='selected_SDK_pinwheel_reference_integration_not_full_core_or_data_owner_bridge'
        original=run('original-demo',['-m','gaugelink','demo','--journal','old-core.sqlite'])
        repeated=run('original-retry',['-m','gaugelink','demo','--journal','old-core.sqlite'])
        if json.loads(original)['capture_id']!=json.loads(repeated)['capture_id'] or json.loads(repeated)['created'] is not False:raise ValueError('Original core retry changed')
        run('original-verify',['-m','gaugelink','verify','--journal','old-core.sqlite'])
        for profile in ('nist-pontius','ptb-mh44-first17'):
            run(profile+'-run',['-m','gaugelink.references','run',profile,'--output-dir',profile])
            run(profile+'-inspect',['-m','gaugelink.references','inspect',profile])
            run(profile+'-report',['-m','gaugelink.references','report',profile,'--output',profile+'.html'])
        result['status']='PASS'
    except BaseException as exc:
        result['status']='BLOCKED';result['reason']=str(exc);raise
    finally:
        result['finished_at']=datetime.now(timezone.utc).isoformat()
        (root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
