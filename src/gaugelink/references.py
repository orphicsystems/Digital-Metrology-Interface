"""Institutional reference data client; NET owns parsing, uncertainty and checks.

No acquisition endpoint, numerical kernel, source fetch, model training or
calibration update is implemented here. Published references remain distinct
from the user's own GaugeLink measurements.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
from importlib.resources import files
import json
from pathlib import Path
import sys

from .cli import write_new, read_bounded
from .contracts import canonical, decode, keys, Refusal


def _net():
    try:
        from ciw import link_references, link_reference_io, link_measurement_io
        from ciw import link_contract
        from ciw.control_contracts import artifact, validate_artifact
    except ImportError as exc:
        raise RuntimeError("Install the reviewed NET Link reference-data package separately; no automatic download") from exc
    return link_references, link_reference_io, link_measurement_io, link_contract, artifact, validate_artifact


def catalog():
    return decode(files("gaugelink").joinpath("fixtures/academic-reference-catalog.json").read_bytes())


def prepare(profile):
    refs,_,_,c,*_=_net()
    entries=catalog()["integrated"]
    if type(profile) is not str or profile not in entries:
        raise ValueError("Only actually retained dataset profiles can be prepared; metadata-only entries are not data")
    # Filenames are fixed in installed code; catalogue input never chooses a path.
    name={"nist-pontius":"reference-pontius.json","ptb-mh44-first17":"reference-mh44.json"}[profile]
    saved=decode(files("gaugelink").joinpath("fixtures",name).read_bytes())
    keys(saved,{"schema","profile_id","source_bytes"})
    if saved["schema"]!="gaugelink.reference-fixture.v1" or saved["profile_id"]!=profile:
        raise ValueError("Packaged reference identity mismatch")
    return refs.request(profile,c.unpack(saved["source_bytes"],8192))


def run(profile,output):
    _,io,_,_,*_=_net()
    return io.run(prepare(profile),output)


def attach(measurement_path,reference_directory,*,purpose):
    """Supporting-reference association, not a scientific/calibration dependency."""
    refs,io,measurements,c,artifact,_=_net()
    if purpose not in {"software_benchmark","method_research"}:
        raise ValueError("References cannot authorize calibration, training or physical acceptance")
    bundle=measurements.load(measurement_path)
    reference=io.inspect(reference_directory)
    if reference["status"]!="completed" or reference["results"][refs.OPS[1]]["data"]["status"]!="PASS":
        raise ValueError("Supporting reference requires its completed numerical audit")
    relation={"schema":"gaugelink.reference-context.v1","purpose":purpose,
        "measurement_bundle_id":bundle["bundle_id"],
        "measurement_ids":[x["identity"]["measurement_id"] for x in bundle["measurements"]],
        "reference_profile_id":reference["profile_id"],"reference_evidence_id":reference["evidence_id"],
        "reference_result_ids":[reference["results"][op]["result_id"] for op in refs.OPS],
        "relation_kind":"supporting_reference_not_measurement_or_calibration_dependency",
        "calibration_applicability":"NOT_ESTABLISHED_FOR_THIS_INSTRUMENT",
        "measurement_changed":False,"calibration_changed":False,"model_changed":False,"limits":dict(refs.LIMITS)}
    raw=canonical(relation)
    native=artifact(raw,media_type="application/vnd.notation.reference-context+json",producer="gaugelink.references",
        experiment_id=bundle["bundle_id"],metadata={"payload":relation,"purpose":purpose})
    return {"schema":"gaugelink.reference-attachment.v1","relation":relation,"relation_id":c.bytes_ref(raw),"native_artifact":native}


def inspect_attachment(value,measurement_path,reference_directory):
    """Validate exact original occurrences; a computational replay is not interchangeable."""
    _,_,_,c,_,validate_artifact=_net()
    keys(value,{"schema","relation","relation_id","native_artifact"})
    if value["schema"]!="gaugelink.reference-attachment.v1":raise ValueError("Unsupported reference attachment")
    expected=attach(measurement_path,reference_directory,purpose=value["relation"]["purpose"])
    if c.canonical_json(value["relation"])!=c.canonical_json(expected["relation"]) or value["relation_id"]!=expected["relation_id"]:
        raise ValueError("Reference attachment does not match the original source/result occurrences")
    raw=canonical(value["relation"]);native=value["native_artifact"]
    validate_artifact(native,raw)
    for field in ("media_type","producer","experiment_id","metadata"):
        if c.canonical_json(native[field])!=c.canonical_json(expected["native_artifact"][field]):
            raise ValueError("Native reference artifact binding mismatch")
    return deepcopy(value)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="command",required=True)
    subs.add_parser("catalog")
    for name in ("prepare","run"):
        q=subs.add_parser(name);q.add_argument("profile")
        q.add_argument("--output" if name=="prepare" else "--output-dir",required=True)
    for name in ("inspect","report","export","replay","mcp"):
        q=subs.add_parser(name);q.add_argument("directory")
        if name in ("export","replay"):q.add_argument("--output-dir",required=True)
        if name=="report":q.add_argument("--output",required=True)
    q=subs.add_parser("attach");q.add_argument("measurements");q.add_argument("reference_directory")
    q.add_argument("--purpose",choices=("software_benchmark","method_research"),required=True);q.add_argument("--output",required=True)
    q=subs.add_parser("inspect-attachment");q.add_argument("attachment");q.add_argument("measurements");q.add_argument("reference_directory")
    a=p.parse_args(argv)
    try:
        if a.command=="catalog":out=catalog()
        elif a.command=="prepare":
            value=prepare(a.profile);write_new(a.output,canonical(value));out={"status":"PREPARED","profile_id":a.profile}
        elif a.command=="run":out=run(a.profile,a.output_dir)
        elif a.command=="attach":
            out=attach(a.measurements,a.reference_directory,purpose=a.purpose);write_new(a.output,canonical(out))
        elif a.command=="inspect-attachment":out=inspect_attachment(decode(read_bounded(a.attachment)),a.measurements,a.reference_directory)
        else:
            _,io,*_=_net()
            if a.command=="inspect":out=io.inspect(a.directory)
            elif a.command=="report":out=io.report(a.directory,a.output)
            elif a.command=="export":out=io.export(a.directory,a.output_dir)
            elif a.command=="replay":out=io.replay(a.directory,a.output_dir)
            else:return io.main(["mcp",a.directory])
        print(json.dumps(out,indent=2,allow_nan=False));return 2 if out.get("status")=="incomplete" else 0
    except (Refusal,ValueError,KeyError,TypeError,OSError,RuntimeError) as exc:
        print(f"gaugelink references: {exc}",file=sys.stderr);return 2


if __name__=="__main__":raise SystemExit(main())
