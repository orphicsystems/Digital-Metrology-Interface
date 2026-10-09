"""Deterministic software fault model; no physical device, clock or EMC evidence."""
import hashlib

import pytest

pytest.importorskip("ciw", reason="Optional NCP package is not installed")
from ciw import link_contract as c
from gaugelink import link_sdk, station, pinwheel
from test_acquisition import Terminal, capture
from test_station_bounds import inputs


@pytest.mark.parametrize('split', range(1, 10))
def test_all_single_splits_preserve_bounded_prefix(tmp_path, monkeypatch, split):
    raw = b'1 N\r\n2 N\r\n'
    receipt, retained, terminal, _ = capture(tmp_path, monkeypatch,
                                            [raw[:split], raw[split:]], max_records=1)
    assert retained == b'1 N\r\n'
    assert b''.join(terminal.chunks) == b'2 N\r\n'
    assert receipt['status'] == 'RECORD_BOUND_REACHED'
    assert receipt['acquisition']['records'] == 1
    assert receipt['bytes_transmitted'] == 0


def test_finish_after_manifest_write_failure_reopens_existing_analysis(tmp_path, monkeypatch):
    raw = b'1 N\r\n'
    terminal = Terminal(monkeypatch, [raw])
    selected, analysis = inputs()
    root = tmp_path/'run'
    save = station._save
    def fail_last_publish(path, value):
        if path.name == 'station.json':
            raise OSError('synthetic interrupted final station publication')
        save(path, value)
    monkeypatch.setattr(station, '_save', fail_last_publish)
    with pytest.raises(OSError, match='synthetic interrupted'):
        station.run(selected, analysis, '/dev/pts/42', root, allow_read=True,
                    synthetic_fixture=raw, max_records=1)
    assert not (root/'station.json').exists()
    assert (root/'analysis/manifest.json').is_file()
    def snapshot():
        return {p.relative_to(root/'analysis').as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (root/'analysis').rglob('*') if p.is_file()}
    before = snapshot()
    def forbidden(*a, **kw):
        raise AssertionError('restart must not acquire or recompute an existing analysis')
    monkeypatch.setattr(station, '_save', save)
    monkeypatch.setattr(link_sdk, 'acquire', forbidden)
    monkeypatch.setattr(pinwheel, 'process', forbidden)
    result = station.finish(root)
    assert result['status'] == 'COMPLETE'
    assert result['transport_health']['status'] == 'BOUNDED_STOP'
    assert terminal.open_flags == [7] and terminal.closed == [42]
    assert snapshot() == before
    assert station.finish(root) == result
    assert snapshot() == before
