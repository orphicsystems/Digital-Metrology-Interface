"""Offline ideal-wire fault simulation, retained by the existing NCP hardware workflow.

This is a verification fixture, not a circuit/EMC solver or a device driver.
No acquisition, physical measurement, equipment command or network access occurs.
NCP owns the acceptance comparison, retained records and replay identities.
"""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys
import zipfile


def encoded(value):
    return (json.dumps(value, indent=2, allow_nan=False) + '\n').encode('utf-8')


def save(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value))


def continuity(model):
    """Count topology violations, with ideal undirected conductors only."""
    ports = {f'gauge.{n}' for n in range(1, 16)} | {f'adapter.{n}' for n in range(1, 10)}
    ports |= {'gauge.shell', 'adapter.shell', 'host.ground', 'shield'}
    graph = {p: set() for p in ports}
    if model['adapter_mode'] not in {'RS232', 'RS422', 'RS485_2WIRE', 'RS485_4WIRE'}:
        raise ValueError('Undeclared adapter mode')
    if type(model['nets']) is not list or len(model['nets']) > 32:
        raise ValueError('Require a bounded net list')
    for net in model['nets']:
        if type(net) is not list or not 2 <= len(net) <= len(ports) or len(set(net)) != len(net):
            raise ValueError('Require unique contacts in each net')
        if not set(net) <= ports:
            raise ValueError('Unknown contact in topology')
        for a in net:
            graph[a].update(set(net) - {a})

    def connected(a, b):
        seen, pending = set(), [a]
        while pending:
            item = pending.pop()
            if item == b:
                return True
            if item not in seen:
                seen.add(item)
                pending.extend(graph[item] - seen)
        return False

    allowed = {'gauge.1', 'gauge.4', 'adapter.2', 'adapter.5'}
    # The mode test is separate: DB9 contact 2 is not a receiver in every mode.
    outputs = {'adapter.3', 'adapter.4', 'adapter.7'} if model['adapter_mode'] == 'RS232' else {'adapter.1', 'adapter.2', 'adapter.3', 'adapter.4'}
    return {
        'rx-path-missing': int(not connected('gauge.4', 'adapter.2')),
        'return-path-missing': int(not connected('gauge.1', 'adapter.5')),
        'signal-return-shorted': int(connected('gauge.4', 'gauge.1')),
        'forbidden-populated-contacts': sum(bool(graph[p]) for p in ports - allowed),
        'host-output-to-gauge-paths': sum(connected(a, b) for a in outputs for b in ports if b.startswith('gauge.')),
        'wrong-interface-mode': int(model['adapter_mode'] != 'RS232'),
        'power-to-data-paths': sum(connected('gauge.5', b) for b in ('gauge.4', 'adapter.2', 'adapter.5')),
        'ground-domain-bridge': int(connected('gauge.1', 'host.ground')),
    }


def variants(base):
    yield 'nominal', deepcopy(base), set()
    changes = [
        ('extra-tx-wire', ['adapter.3', 'gauge.3'], {'forbidden-populated-contacts', 'host-output-to-gauge-paths'}),
        ('power-short', ['gauge.5', 'adapter.2'], {'forbidden-populated-contacts', 'power-to-data-paths'}),
        ('signal-short', ['gauge.4', 'gauge.1'], {'signal-return-shorted'}),
        ('shield-bypass', ['gauge.1', 'shield', 'host.ground'], {'forbidden-populated-contacts', 'ground-domain-bridge'}),
    ]
    for name, wire, expected in changes:
        model = deepcopy(base); model['nets'].append(wire)
        yield name, model, expected
    for name, wire, expected in [('open-rx', ['gauge.4', 'adapter.2'], 'rx-path-missing'),
                                 ('open-return', ['gauge.1', 'adapter.5'], 'return-path-missing')]:
        model = deepcopy(base); model['nets'].remove(wire)
        yield name, model, {expected}
    model = deepcopy(base); model['adapter_mode'] = 'RS485_4WIRE'
    yield 'wrong-mode', model, {'wrong-interface-mode', 'host-output-to-gauge-paths'}
    model = deepcopy(base); model['nets'] = [['gauge.4', 'adapter.5'], ['gauge.1', 'adapter.2']]
    yield 'swapped-pins', model, {'rx-path-missing', 'return-path-missing'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--net-wheel', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    import ciw
    from ciw import hardware_contract as contract, hardware_workflow as workflow
    package = Path(ciw.__file__).resolve().parent
    if sys.prefix == sys.base_prefix or not package.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError('Require the isolated installed native consumer')
    with zipfile.ZipFile(args.net_wheel) as archive:
        expected = {p: sha256(archive.read(p)).hexdigest() for p in archive.namelist() if p.startswith('ciw/') and not p.endswith('/')}
    actual = {'ciw/' + p.relative_to(package).as_posix(): sha256(p.read_bytes()).hexdigest()
              for p in package.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    if expected != actual:
        raise ValueError('Native package differs from supplied wheel')
    source = Path(__file__).resolve().parents[1]
    fixture = source / 'hardware/reference-rx-cable.json'
    base = json.loads(fixture.read_bytes())
    root = args.output_dir.resolve(); root.mkdir(parents=True, exist_ok=False)
    (root / fixture.name).write_bytes(fixture.read_bytes())
    report = {'status': 'RUNNING', 'source_kind': 'synthetic', 'physical_validation': 'NOT_ESTABLISHED',
              'release_authorized': False, 'simulation_scope': base['scope'],
              'net_wheel_sha256': sha256(args.net_wheel.read_bytes()).hexdigest(),
              'native_runtime': workflow.runtime_identity(), 'python': sys.version,
              'script_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
              'fixture_sha256': sha256(fixture.read_bytes()).hexdigest(), 'cases': {}}
    # Independent pinout expectations: the source drawing is not the test oracle.
    if base['nets'] != [['gauge.4', 'adapter.2'], ['gauge.1', 'adapter.5']] or base['adapter_mode'] != 'RS232':
        raise ValueError('Reference differs from reviewed pinout; review before regenerating evidence')
    for name, model, expected_faults in variants(base):
        values = continuity(model)
        faults = {key for key, value in values.items() if value}
        if faults != expected_faults:
            raise AssertionError((name, faults, expected_faults))
        folder = root / name; folder.mkdir()
        save(folder / 'model.json', model)
        model_ref = sha256(encoded(model)).hexdigest()
        configuration = {
            'schema': contract.CONFIGURATION_SCHEMA, 'asset_id': 'SYNTHETIC-GL-RX-' + name,
            'revision': model['revision'], 'manufacturer': 'Proposed simulation only',
            'model': 'GaugeLink ideal receive-only cable', 'serial_number': None,
            'components': [{'slot': 'ideal-wires', 'kind': 'topology-model', 'manufacturer': 'Synthetic',
                            'model': 'sha256:' + model_ref, 'serial_number': None, 'firmware': None}],
            'software': [{'name': 'check_reference_design.py', 'version': report['script_sha256']}]}
        checks = [{'test_id': key, 'procedure_id': 'gl.ideal-continuity.v1', 'unit': 'count',
                   'minimum': 0, 'maximum': 0, 'minimum_duration_s': 0} for key in values]
        records = [{'test_id': key, 'procedure_id': 'gl.ideal-continuity.v1', 'unit': 'count',
                    'value': value, 'duration_s': 0, 'status': 'completed',
                    'notes': 'Synthetic ideal-wire topology; no physical measurement; model sha256:' + model_ref}
                   for key, value in values.items()]
        request = {'schema': contract.REQUEST_SCHEMA, 'configuration': configuration,
                   'plan': {'schema': contract.PLAN_SCHEMA, 'plan_id': 'GL-RX-topology', 'revision': '1',
                            'purpose': 'Compare synthetic connector topology violations only; not IEC conformity', 'checks': checks},
                   'observations': {'schema': contract.OBSERVATIONS_SCHEMA, 'asset_id': configuration['asset_id'],
                                    'configuration_ref': contract.configuration_ref(configuration), 'source_kind': 'synthetic',
                                    'captured_at': datetime.now(timezone.utc).isoformat(), 'operator': 'offline simulation',
                                    'tool': {'name': 'ideal-wire graph', 'version': '1'},
                                    'environment': 'Software only; timestamp is simulation generation time', 'records': records}}
        assess_case(folder, request, 'FAIL' if expected_faults else 'PASS', workflow, report, name)
        if name == 'nominal':
            physical = deepcopy(request)
            physical['plan']['plan_id'] = 'GL-physical-evidence-presence'
            physical['plan']['purpose'] = 'Missing physical evidence remains indeterminate, never a simulated IEC pass'
            physical['plan']['checks'] = [{'test_id': key, 'procedure_id': 'gl.physical-evidence-presence.v1',
                'unit': 'count', 'minimum': 1, 'maximum': 1, 'minimum_duration_s': 0}
                for key in ('safety-assessment', 'emc-assessment', 'cable-continuity-measured', 'installed-configuration')]
            physical['observations']['records'] = []
            absent = root / 'missing-physical-evidence'; absent.mkdir()
            assess_case(absent, physical, 'INDETERMINATE', workflow, report, 'missing-physical-evidence')
    report['status'] = 'PASS_SIMULATED_TOPOLOGY_ONLY'
    report['finished_at'] = datetime.now(timezone.utc).isoformat()
    save(root / 'summary.json', report)
    print(json.dumps(report, indent=2))


def assess_case(folder, request, expected, workflow, report, name):
    raw = encoded(request)
    result = workflow.run(request, folder / 'run', raw=raw)
    if result['status'] != expected or result['source_kind'] != 'synthetic':
        raise AssertionError((name, result))
    if result['assessment']['authority']['physical_validation'] != 'not_established':
        raise AssertionError('Native physical authority changed')
    before = {p.relative_to(folder / 'run').as_posix(): sha256(p.read_bytes()).hexdigest()
              for p in (folder / 'run').rglob('*') if p.is_file()}
    reopened = workflow.inspect(folder / 'run')
    if reopened != result or reopened['provider_executed_by_inspection']:
        raise AssertionError('Inspection changed the retained outcome')
    if (folder / 'run/request.json').read_bytes() != raw:
        raise AssertionError('Original synthetic request bytes changed')
    workflow.export_report(folder / 'run', folder / 'report.html')
    replay = workflow.replay(folder / 'run', folder / 'replay')
    if (replay['evidence_id'] != result['evidence_id'] or replay['execution_id'] == result['execution_id']
            or replay['result_id'] == result['result_id'] or replay['status'] != expected):
        raise AssertionError('Replay lost origin or occurrence separation')
    after = {p.relative_to(folder / 'run').as_posix(): sha256(p.read_bytes()).hexdigest()
             for p in (folder / 'run').rglob('*') if p.is_file()}
    if before != after:
        raise AssertionError('Read/export/replay altered original evidence')
    save(folder / 'inspection.json', result)
    save(folder / 'replay-inspection.json', replay)
    report['cases'][name] = {'expected': expected, 'observed': result['status'],
        'request_sha256': sha256(raw).hexdigest(), 'configuration_ref': result['configuration_ref'],
        'evidence_id': result['evidence_id'], 'execution_id': result['execution_id'], 'result_id': result['result_id'],
        'raw_bytes_preserved': True, 'read_only_inspection': True, 'fresh_replay_occurrence': True,
        'checks': result['assessment']['checks']}


if __name__ == '__main__':
    main()
