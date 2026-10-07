"""Actual installed NET reference integration; no stub metrology implementation."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys

import pytest

pytest.importorskip("ciw", reason="Optional NCP package is not installed; installed NCP must provide the reference APIs")
from ciw import link_references as refs
from ciw import link_reference_io as io, link_contract as c
from ciw import link_study_cli, link_study_io, link_measurements, link_measurement_io
from ciw.control_contracts import validate_artifact
from gaugelink import references as app
from gaugelink.contracts import canonical

@pytest.fixture
def bundle(tmp_path):
    link_study_io.run(link_study_cli.example(),tmp_path/'gauge-study')
    value=link_measurements.build(tmp_path/'gauge-study')
    link_measurement_io.save(value,tmp_path/'measurements.json')
    return tmp_path/'measurements.json'

@pytest.mark.parametrize('profile',list(refs.PROFILES))
def test_client_uses_actual_net_and_supporting_attachment(tmp_path,bundle,profile):
    before=bundle.read_bytes();out=app.run(profile,tmp_path/'reference')
    assert out['status']=='completed' and out['results'][refs.OPS[1]]['data']['status']=='PASS'
    value=app.attach(bundle,tmp_path/'reference',purpose='software_benchmark')
    assert app.inspect_attachment(value,bundle,tmp_path/'reference')==value
    assert bundle.read_bytes()==before
    assert value['relation']['measurement_changed'] is False
    assert value['relation']['calibration_changed'] is False
    assert value['relation']['calibration_applicability']=='NOT_ESTABLISHED_FOR_THIS_INSTRUMENT'
    assert value['relation']['reference_result_ids']==[out['results'][op]['result_id'] for op in refs.OPS]
    validate_artifact(value['native_artifact'],canonical(value['relation']))

@pytest.mark.parametrize('purpose',['calibrate','train','accept','actuate',None,False])
def test_reference_cannot_be_used_as_hardware_authority(tmp_path,purpose):
    with pytest.raises(ValueError):app.attach(tmp_path/'absent',tmp_path/'absent',purpose=purpose)

@pytest.mark.parametrize('name',['uci-zema-hydraulic','simods-ad-enkf','../../other','unknown'])
def test_metadata_is_not_an_integrated_dataset(name):
    with pytest.raises(ValueError):app.prepare(name)


def test_replayed_reference_occurrence_cannot_replace_original(bundle,tmp_path):
    app.run('nist-pontius',tmp_path/'reference')
    value=app.attach(bundle,tmp_path/'reference',purpose='method_research')
    io.replay(tmp_path/'reference',tmp_path/'other')
    with pytest.raises(ValueError):app.inspect_attachment(value,bundle,tmp_path/'other')


def test_attachment_and_native_artifact_tampering(bundle,tmp_path):
    app.run('nist-pontius',tmp_path/'reference')
    original=app.attach(bundle,tmp_path/'reference',purpose='method_research')
    for field in ('relation','artifact','extra'):
        value=deepcopy(original)
        if field=='relation':value['relation']['calibration_changed']=True
        elif field=='artifact':value['native_artifact']['producer']='other'
        else:value['permission']='CONTROL'
        with pytest.raises(ValueError):app.inspect_attachment(value,bundle,tmp_path/'reference')


def test_real_client_cli_and_direct_net_cli(tmp_path):
    request=tmp_path/'request.json'
    commands=[['-m','gaugelink.references','catalog'],
      ['-m','gaugelink.references','prepare','nist-pontius','--output',str(request)],
      ['-m','ciw.net','link','reference','run',str(request),'--output-dir',str(tmp_path/'run')],
      ['-m','gaugelink.references','inspect',str(tmp_path/'run')],
      ['-m','gaugelink.references','report',str(tmp_path/'run'),'--output',str(tmp_path/'report.html')],
      ['-m','gaugelink.references','export',str(tmp_path/'run'),'--output-dir',str(tmp_path/'export')],
      ['-m','ciw.net','link','reference','review-export',str(tmp_path/'export')]]
    for command in commands:
        proc=subprocess.run([sys.executable,*command],capture_output=True,timeout=30)
        assert proc.returncode==0,proc.stderr.decode()
        assert json.loads(proc.stdout)
    assert 'NOT QUALIFIED' in (tmp_path/'report.html').read_text()
