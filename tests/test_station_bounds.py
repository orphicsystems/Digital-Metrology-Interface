"""Station bounds over the real Link receiver and native NCP, using an OS seam."""
import hashlib

import pytest

pytest.importorskip("ciw", reason="Optional NCP package is not installed; installed NCP must provide the required Link APIs")
from ciw import link_contract as c
from gaugelink import pinwheel, station
from test_acquisition import Terminal, profile


def inputs():
    return c.bounded(profile()), c.bounded(pinwheel.analysis_example(
        instance_id='synthetic-station-bounds', expected_mean=1, target_uncertainty=.1))


def run(tmp_path, monkeypatch, chunks, **bounds):
    terminal = Terminal(monkeypatch, chunks)
    root = tmp_path/'run'
    selected, analysis = inputs()
    raw = b''.join(chunk for chunk in chunks if type(chunk) is bytes)
    result = station.run(selected, analysis, '/dev/pts/42', root, allow_read=True,
                         synthetic_fixture=raw, **bounds)
    assert terminal.open_flags == [7] and terminal.closed == [42]
    assert terminal.controls == [1, 2]
    assert result['bytes_transmitted'] == 0 and result['origin'] == 'synthetic'
    return root, result, terminal


def reseal(root):
    """Check semantic consistency even when an inventory hash has been recomputed."""
    request = c.loads((root/'station-request.json').read_bytes())
    request['request_id'] = c.content_identity({k:v for k,v in request.items() if k!='request_id'})
    (root/'station-request.json').write_bytes(c.bounded(request))
    manifest = c.loads((root/'station.json').read_bytes())
    manifest['request_id'] = request['request_id']
    manifest['files'] = station._inventory(root)
    manifest['manifest_id'] = c.content_identity({k:v for k,v in manifest.items() if k!='manifest_id'})
    (root/'station.json').write_bytes(c.bounded(manifest))


@pytest.mark.parametrize('bounds,chunks,termination,retained,state', [
    ({'max_records':1}, [b'1 N\r\n2 N\r\n'], 'RECORD_BOUND_REACHED', b'1 N\r\n', 'COMPLETE'),
    ({'max_bytes':4}, [b'1 N\r\n'], 'SIZE_BOUND_REACHED', b'1 N\r', 'ANALYSIS_INCOMPLETE'),
    ({'max_chunks':1}, [b'1 N\r\n', b'2 N\r\n'], 'SIZE_BOUND_REACHED', b'1 N\r\n', 'COMPLETE'),
    ({'idle_timeout_s':.05}, [b'1 N\r\n'], 'IDLE_TIMEOUT', b'1 N\r\n', 'COMPLETE'),
])
def test_station_selected_limits_retain_exact_stream(tmp_path, monkeypatch, bounds, chunks, termination, retained, state):
    root, result, terminal = run(tmp_path, monkeypatch, chunks, **bounds)
    assert result['capture_termination'] == termination and result['status'] == state
    request = c.loads((root/'station-request.json').read_bytes())
    receipt = c.loads((root/'capture/receipt.json').read_bytes())
    assert request['acquisition'] == {k:v for k,v in receipt['acquisition'].items() if k!='records'}
    assert request['acquisition'].items() >= bounds.items()
    station.restore_raw(root, tmp_path/'original.bin')
    assert (tmp_path/'original.bin').read_bytes() == retained
    if bounds.get('max_records') == 1:
        assert b''.join(terminal.chunks) == b'2 N\r\n'


def test_station_host_cancellation_retains_prefix_without_serializing_callback(tmp_path, monkeypatch):
    stops = iter([False, True])
    root, result, _ = run(tmp_path, monkeypatch, [b'1 N\r\n', b'2 N\r\n'], cancelled=lambda:next(stops))
    assert result['capture_termination'] == 'CANCELLED'
    assert result['readings'] == 1 and result['mean'] == 1
    request = c.loads((root/'station-request.json').read_bytes())
    assert 'cancelled' not in request['acquisition']
    station.restore_raw(root, tmp_path/'original.bin')
    assert (tmp_path/'original.bin').read_bytes() == b'1 N\r\n'


@pytest.mark.parametrize('bounds', [
    {'max_records':0}, {'max_records':33}, {'max_records':None}, {'max_bytes':True},
    {'max_bytes':8193}, {'max_chunks':129}, {'idle_timeout_s':0},
    {'idle_timeout_s':float('nan')}, {'cancelled':'device bytes are data'},
])
def test_station_invalid_bounds_precede_files_and_device(tmp_path, monkeypatch, bounds):
    terminal = Terminal(monkeypatch, [])
    selected, analysis = inputs()
    with pytest.raises(ValueError):
        station.run(selected, analysis, '/dev/pts/42', tmp_path/'run', allow_read=True,
                    synthetic_fixture=b'', **bounds)
    assert not (tmp_path/'run').exists() and not terminal.open_flags


@pytest.mark.parametrize('field,value', [('duration_s',20), ('max_bytes',8000),
    ('max_chunks',63), ('max_records',31), ('idle_timeout_s',.5)])
def test_resealed_receipt_cannot_change_selected_bounds(tmp_path, monkeypatch, field, value):
    root, _, _ = run(tmp_path, monkeypatch, [b''])
    path = root/'capture/receipt.json'
    receipt = c.loads(path.read_bytes())
    receipt['acquisition'][field] = value
    path.write_bytes(c.bounded(receipt)); reseal(root)
    with pytest.raises(ValueError, match='acquisition|duration'):
        station.inspect(root)


def test_empty_station_cannot_claim_delimiters(tmp_path, monkeypatch):
    root, _, _ = run(tmp_path, monkeypatch, [b''])
    path = root/'capture/receipt.json'
    receipt = c.loads(path.read_bytes()); receipt['acquisition']['records'] = 1
    path.write_bytes(c.bounded(receipt)); reseal(root)
    with pytest.raises(ValueError, match='record count'):
        station.inspect(root)


def test_current_station_requires_selected_receipt_metadata(tmp_path, monkeypatch):
    root, _, _ = run(tmp_path, monkeypatch, [b''])
    path = root/'capture/receipt.json'
    receipt = c.loads(path.read_bytes()); receipt.pop('acquisition')
    path.write_bytes(c.bounded(receipt)); reseal(root)
    with pytest.raises(ValueError, match='acquisition'):
        station.inspect(root)


def test_legacy_station_stays_readable_without_new_occurrences(tmp_path, monkeypatch):
    root, _, _ = run(tmp_path, monkeypatch, [b''])
    for path in (root/'station-request.json', root/'capture/receipt.json'):
        data = c.loads(path.read_bytes()); data.pop('acquisition', None)
        path.write_bytes(c.bounded(data))
    reseal(root)
    def snapshot():
        return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file()}
    before = snapshot()
    assert station.inspect(root)['status'] == 'NO_DATA'
    assert station.finish(root)['status'] == 'NO_DATA'
    assert snapshot() == before


def test_station_cli_accepts_bounds_and_refuses_invalid_value_before_open(tmp_path, monkeypatch, capsys):
    terminal = Terminal(monkeypatch, [])
    selected, analysis = inputs()
    (tmp_path/'profile.json').write_bytes(selected); (tmp_path/'analysis.json').write_bytes(analysis)
    code = station.main(['run', str(tmp_path/'profile.json'), str(tmp_path/'analysis.json'),
        '/dev/pts/42', '--allow-read', '--output-dir', str(tmp_path/'run'),
        '--duration', '2', '--max-records', '0', '--max-bytes', '128',
        '--max-chunks', '16', '--idle-timeout', '.2'])
    assert code == 2 and 'ERROR' in capsys.readouterr().err
    assert not terminal.open_flags and not (tmp_path/'run').exists()
