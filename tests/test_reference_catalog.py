"""Catalogue remains usable without NET; numerical integration is not faked."""
from importlib.resources import files
import base64
import hashlib
import json
from gaugelink.references import catalog


def test_catalogue_distinguishes_retained_data_from_metadata():
    value=catalog()
    assert set(value['integrated'])=={'nist-pontius','ptb-mh44-first17'}
    assert len(value['metadata_only'])==4
    assert not value['policy']['automatic_training']
    assert not value['policy']['automatic_network_fetch']
    assert value['metadata_only'][0]['split_group']=='zema-hydraulic-rig-2015'


def test_packaged_rights_and_exact_source_bytes():
    folder=files('gaugelink').joinpath('fixtures')
    for name in ('reference-pontius.json','reference-mh44.json'):
        item=json.loads(folder.joinpath(name).read_bytes());meta=catalog()['integrated'][item['profile_id']]
        raw=base64.b64decode(item['source_bytes']['bytes_b64'],validate=True)
        assert len(raw)==meta['byte_count']
        assert hashlib.sha256(raw).hexdigest()==meta['sha256']
    notice=json.loads(folder.joinpath('reference-rights.json').read_bytes())
    raw=folder.joinpath(notice['academic_repository_license_file']).read_bytes()
    assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==notice['academic_license_blob_sha1']
    assert notice['product_license_changed'] is False
