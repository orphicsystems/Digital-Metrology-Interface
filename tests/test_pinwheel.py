"""Installed NET consumer: real Linux PTY or explicit non-Linux software OS seam.

All instrument data stays synthetic; the OS seam does not qualify a driver.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest
from gaugelink import link_sdk, pinwheel
pytest.importorskip("ciw", reason="Optional NCP package is not installed; installed NCP must provide the required Link APIs")
from ciw import link_contract as c, link_improvement as imp, link_pinwheel as wheel
from ciw import link_measurement_io as exchange, link_measurements as measurements, link_study as study
from ciw import link_gateway
from ciw.core.covariance import create_covariance_artifact


@pytest.fixture
def captured(tmp_path, monkeypatch):
    profile=link_sdk.prepare_profile(device_id='synthetic.GL1',instrument_id='synthetic.gauge',model='Mark-10 Series 5',
        serial='synthetic.serial',reported_firmware='unknown',hardware_revision='test',
        procedure=b'Synthetic procedure only',context=dict.fromkeys(c.CONTEXT_FIELDS))
    if sys.platform != 'linux':
        from test_acquisition import Terminal
        Terminal(monkeypatch, [b'1.0 N\r\n', b'2.0 N\r', b'\n3.0 N\r\n', b''])
        receipt=link_sdk.acquire(profile,'/dev/pts/42',tmp_path/'captured',duration_s=.5,
                                allow_read=True,allow_pty=True)
        assert receipt['bytes']==len(b'1.0 N\r\n2.0 N\r\n3.0 N\r\n')
        return tmp_path/'captured'
    import pty
    master,slave=pty.openpty()
    def produce():
        time.sleep(.08)
        os.write(master,b'1.0 N\r\n');time.sleep(.02)
        os.write(master,b'2.0 N\r');time.sleep(.02)
        os.write(master,b'\n3.0 N\r\n');time.sleep(.08);os.close(master)
    t=threading.Thread(target=produce);t.start()
    try:
        receipt=link_sdk.acquire(profile,os.ttyname(slave),tmp_path/'captured',duration_s=.5,allow_read=True,allow_pty=True)
    finally:
        t.join();os.close(slave)
    assert receipt['bytes']==len(b'1.0 N\r\n2.0 N\r\n3.0 N\r\n')
    return tmp_path/'captured'


def spec():
    return pinwheel.analysis_example(instance_id='local.synthetic',expected_mean=2.,target_uncertainty=.05)


def test_sdk_capture_to_review_preserves_original_bytes_and_unknowns(captured,tmp_path,monkeypatch):
    before={p.name:p.read_bytes() for p in captured.iterdir() if p.is_file()}
    import socket
    monkeypatch.setattr(socket,'create_connection',lambda *a,**k: (_ for _ in ()).throw(AssertionError('network')))
    result=pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    assert result['status']=='RETAINED_LOCAL_REVIEW' and result['sharing']=='NOT_PERFORMED'
    assert result['feedback']['results'][imp.OPS[0]]['data']['feedback']['status']=='UNCERTAINTY_UNKNOWN'
    assert result['feedback']['results'][imp.OPS[1]]['data']['status']=='PASS'
    assert result['physical_qualification']=='NOT_ESTABLISHED'
    assert {p.name:p.read_bytes() for p in captured.iterdir() if p.is_file()}==before
    for name in pinwheel.FILES:assert (tmp_path/'processed/source'/name).read_bytes()==before[name]
    # Offline review depends on the retained source, not the old cache or a port.
    for p in captured.iterdir():p.unlink()
    assert pinwheel.inspect(tmp_path/'processed')==result
    wheel.restore_source(tmp_path/'processed/feedback',tmp_path/'recovered')
    assert measurements.build(tmp_path/'recovered')['bundle_id']==result['bundle_id']


def test_supplied_full_budget_produces_a_proposal_not_physical_improvement(captured,tmp_path):
    a=spec();cap=c.loads((captured/'capture.json').read_bytes())
    request=pinwheel._request(a,cap);rows=study.decode(request)['rows'];n=len(rows)
    matrix=[[0.]*(n+2) for _ in range(n+2)]
    for i in range(n):matrix[i][i]=.01
    matrix[-1][-1]=.04
    a['calibration']['joint_covariance']=create_covariance_artifact(matrix=matrix,
        quantity_ids=[r['id']+':input' for r in rows]+['gain','offset'],units=['N']*n+['1','N'],
        frame=cap['manifest']['channels'][0]['frame'],reference_values=[r['value'] for r in rows]+[1.,0.],
        method='synthetic_full_budget',basis={'kind':'parameter','id':study.calibration_basis(request)},
        provenance={'provider':'synthetic.test','source_evidence_ids':[c.content_identity(cap)],'source_covariance_ids':[]},
        assumptions=['Authored synthetic fixture, no calibration claim'])
    result=pinwheel.process(captured,c.bounded(a),tmp_path/'processed')
    review=result['feedback']['results'][imp.OPS[0]]['data']
    assert review['feedback']['proposed_candidate_id']=='offset-half'
    assert review['hub']['status']=='NOT_ESTABLISHED'


@pytest.mark.parametrize('field',['profile_id','boot_id','bytes','chunks','origin','bytes_transmitted','capture_available'])
def test_receipt_mismatch_refuses_before_processing(captured,tmp_path,field):
    path=captured/'receipt.json';receipt=c.loads(path.read_bytes())
    receipt[field]=False if field=='capture_available' else 999 if field in ('bytes','chunks','bytes_transmitted') else 'other'
    path.write_bytes(c.bounded(receipt))
    with pytest.raises((ValueError,TypeError)):pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    assert not (tmp_path/'processed').exists()


def test_original_journal_required_and_read_only(captured,tmp_path):
    (captured/'outbox.sqlite').unlink()
    with pytest.raises((ValueError,OSError)):pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    assert not (captured/'outbox.sqlite').exists() and not (tmp_path/'processed').exists()


@pytest.mark.parametrize('value',[True,0,-1,float('inf'),float('nan')])
def test_bad_objective(value):
    with pytest.raises(ValueError):pinwheel.analysis_example(instance_id='local',expected_mean=2,target_uncertainty=value)


def test_exact_original_procedure_refusal(captured,tmp_path):
    path=captured/'profile.json';p=c.loads(path.read_bytes());p['procedure']=c.packed(b'other procedure',32768)
    p['profile_id']=c.content_identity({k:v for k,v in p.items() if k!='profile_id'});path.write_bytes(c.bounded(p))
    receipt=c.loads((captured/'receipt.json').read_bytes());receipt['profile_id']=p['profile_id'];(captured/'receipt.json').write_bytes(c.bounded(receipt))
    with pytest.raises(ValueError):pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    assert not (tmp_path/'processed').exists()


def test_resealed_manifest_cannot_replace_feedback(captured,tmp_path):
    pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    path=tmp_path/'processed/analysis.json';s=c.loads(path.read_bytes());s['target_uncertainty']=1.
    path.write_bytes(c.bounded(s));mp=tmp_path/'processed/manifest.json';v=c.loads(mp.read_bytes());v['analysis_ref']=c.bytes_ref(path.read_bytes());mp.write_bytes(c.bounded(v))
    with pytest.raises(ValueError):pinwheel.inspect(tmp_path/'processed')


def test_cli_process_and_inspection(captured,tmp_path):
    args=[['example','--instance-id','local','--expected-mean','2','--target-uncertainty','.05','--output',str(tmp_path/'a.json')],
        ['process',str(captured),str(tmp_path/'a.json'),'--output-dir',str(tmp_path/'output')],
        ['inspect',str(tmp_path/'output')]]
    for command in args:
        result=subprocess.run([sys.executable,'-m','gaugelink.pinwheel',*command],capture_output=True,timeout=60)
        assert result.returncode==0,result.stderr.decode()
        assert json.loads(result.stdout)
    with pytest.raises(FileExistsError):pinwheel.process(captured,c.bounded(spec()),tmp_path/'output')


def test_pending_wal_refuses_without_changing_source(captured,tmp_path):
    (captured/'outbox.sqlite-wal').write_bytes(b'pending')
    before={p.name:p.read_bytes() for p in captured.iterdir() if p.is_file()}
    with pytest.raises(ValueError,match='checkpoint'):pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    assert {p.name:p.read_bytes() for p in captured.iterdir() if p.is_file()}==before
    assert not (tmp_path/'processed').exists()


def test_symlinked_capture_refuses(captured,tmp_path):
    source=captured/'capture.json';target=tmp_path/'source';source.rename(target);source.symlink_to(target)
    with pytest.raises(ValueError):pinwheel.process(captured,c.bounded(spec()),tmp_path/'processed')
    assert not (tmp_path/'processed').exists()


@pytest.mark.skipif(sys.platform != "linux", reason="Actual Linux PTY duration integration")
def test_duration_completed_capture_can_be_processed(tmp_path):
    import pty
    master,slave=pty.openpty()
    profile=link_sdk.prepare_profile(device_id='test',instrument_id='gauge',model='Mark-10 Series 5',serial='s',
        reported_firmware='unknown',hardware_revision='test',procedure=b'synthetic',context=dict.fromkeys(c.CONTEXT_FIELDS))
    def produce():
        time.sleep(.06);os.write(master,b'2.0 N\r\n')
    thread=threading.Thread(target=produce);thread.start()
    try:
        receipt=link_sdk.acquire(profile,os.ttyname(slave),tmp_path/'capture',duration_s=.15,allow_read=True,allow_pty=True)
    finally:
        thread.join();os.close(master);os.close(slave)
    assert receipt['status']=='DURATION_BOUND_REACHED'
    assert pinwheel.process(tmp_path/'capture',c.bounded(spec()),tmp_path/'processed')['status']=='RETAINED_LOCAL_REVIEW'
