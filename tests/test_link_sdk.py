"""New optional SDK consumer only; no physical qualification or old-core replacement."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys
import threading
import time
import os
import pytest

# This test remains callable both in the real package and as an isolated addition.
from gaugelink import link_sdk
pytest.importorskip('ciw.link_study',reason='Optional shared-Link integration requires its separately installed NET candidate')
from ciw import link_contract as c, link_study as study,link_study_io


def profile():
    return link_sdk.prepare_profile(device_id='GL-DEV-001',instrument_id='GAUGE-001',model='Mark-10 Series 5',
        serial='declared.serial.1',reported_firmware='operator-reported-2.3',hardware_revision='sbc-prototype',
        procedure=b'Synthetic test procedure. No physical instrument.',context=dict.fromkeys(c.CONTEXT_FIELDS))


def test_profile_is_only_declaration():
    p=profile();link_sdk.validate_profile(p)
    assert p['manifest']['capabilities']==['READ'] and p['manifest']['gateware'] is None
    assert p['qualification']['device_model']=='NOT_QUALIFIED'
    assert p['procedure']['sha256']==c.bytes_ref(b'Synthetic test procedure. No physical instrument.')


@pytest.mark.parametrize('field,value',[('model','other'),('baud',115200),('mode','peak'),('polarity','unsigned'),('format','number_only')])
def test_wrong_configuration(field,value):
    p=profile();p['instrument_declaration'][field]=value
    p['profile_id']=c.content_identity({k:v for k,v in p.items() if k!='profile_id'})
    with pytest.raises(ValueError):link_sdk.validate_profile(p)


def test_no_consent_no_files(tmp_path):
    with pytest.raises(PermissionError):link_sdk.acquire(profile(),'/dev/no-such-tty',tmp_path/'capture')
    assert not (tmp_path/'capture').exists()


def test_runtime_drift_refuses_before_open(tmp_path):
    p=profile();p['net_runtime']['code_sha256']='0'*64
    p['profile_id']=c.content_identity({k:v for k,v in p.items() if k!='profile_id'})
    with pytest.raises(ValueError):link_sdk.acquire(p,'/dev/no-such-tty',tmp_path/'capture',allow_read=True)
    assert not (tmp_path/'capture').exists()


@pytest.mark.skipif(sys.platform!='linux',reason='Linux TTY backend')
def test_sdk_actual_pty_capture_to_native_study(tmp_path):
    import pty
    master,slave=pty.openpty();path=os.ttyname(slave)
    def producer():
        time.sleep(.10);os.write(master,b'1.724 N\r\n');time.sleep(.08);os.close(master)
    worker=threading.Thread(target=producer);worker.start()
    try:
        p=profile();receipt=link_sdk.acquire(p,path,tmp_path/'capture',duration_s=1,allow_read=True,allow_pty=True)
        cap=c.loads((tmp_path/'capture/capture.json').read_bytes())
        r={'schema':study.SCHEMA,'capture':cap,'channel_id':'CH0','calibration':{
            'gain':1,'offset':0,'input_range':[-10,10],'declaration':None,'joint_covariance':None},
            'model':{'reference_kind':'declared_exact','expected_mean':1.724,'residual_limit':0}}
        out=link_study_io.run(r,tmp_path/'investigation')
        assert out['status']=='completed' and out['origin']=='synthetic'
        decoded=out['results'][study.OPS[0]]['data']
        assert decoded['procedure_ref']==p['procedure']['sha256']
        assert decoded['rows'][0]['value']==1.724 and receipt['bytes_transmitted']==0
    finally:
        worker.join();os.close(slave)


@pytest.mark.skipif(sys.platform!='linux',reason='Linux TTY backend')
def test_zero_observations_retains_receipt_without_fabricating_capture(tmp_path):
    import pty
    master,slave=pty.openpty()
    try:
        receipt=link_sdk.acquire(profile(),os.ttyname(slave),tmp_path/'empty',duration_s=.03,allow_read=True,allow_pty=True)
        assert receipt['chunks']==0 and receipt['capture_available'] is False
        assert (tmp_path/'empty/receipt.json').is_file()
        assert not (tmp_path/'empty/capture.json').exists()
    finally:
        os.close(master);os.close(slave)


@pytest.mark.parametrize('duration',[float('inf'),float('nan'),0,-1,True])
def test_invalid_duration_has_no_output(duration,tmp_path):
    with pytest.raises(ValueError):
        link_sdk.acquire(profile(),'/dev/no-such-tty',tmp_path/'bad',duration_s=duration,allow_read=True)
    assert not (tmp_path/'bad').exists()
