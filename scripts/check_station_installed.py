"""Verify the noneditable installed GaugeLink Station with an installed NET wheel.

Provision the environment explicitly first. No package download, source-path
fallback, hardware contact, credential discovery or network service is performed.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

PINS = {"numpy": "2.4.3", "cryptography": "46.0.0", "websockets": "16.0", "pytest": "9.0.2"}
TESTS = ("test_core.py", "test_net_bridge.py", "test_link_sdk.py", "test_pinwheel.py",
         "test_reference_catalog.py", "test_references.py", "test_station.py")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-wheel", type=Path, required=True)
    parser.add_argument("--net-wheel", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--allow-host-dependencies", action="store_true")
    parser.add_argument("--with-consolidated", action="store_true")
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    root = args.output_dir.resolve(); root.mkdir(parents=True, exist_ok=False)
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "status": "RUNNING",
              "python": sys.version, "physical_hardware_tested": False, "steps": []}
    try:
        if sys.prefix == sys.base_prefix:
            raise ValueError("Use an explicitly provisioned isolated virtual environment")
        versions = {name: metadata.version(name) for name in PINS}
        mismatches = {name: {"required": pin, "actual": versions[name]}
                      for name, pin in PINS.items() if versions[name] != pin}
        report.update(versions=versions, dependency_mismatches=mismatches,
                      exact_dependency_pins=not bool(mismatches))
        if mismatches and not args.allow_host_dependencies:
            raise ValueError("Exact dependency-pin gate blocked; no pins changed")
        import gaugelink, ciw
        for prefix, module, wheel in (("gaugelink", gaugelink, args.product_wheel),
                                      ("ciw", ciw, args.net_wheel)):
            package = Path(module.__file__).resolve().parent
            if not package.is_relative_to(Path(sys.prefix).resolve()) or package.is_relative_to(source):
                raise ValueError("Package must import from the isolated installation, not source")
            with zipfile.ZipFile(wheel) as archive:
                expected = {name: hashlib.sha256(archive.read(name)).hexdigest()
                            for name in archive.namelist()
                            if name.startswith(prefix + "/") and not name.endswith("/")}
            actual = {prefix + "/" + p.relative_to(package).as_posix()
                      for p in package.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
            if actual != set(expected):
                raise ValueError("Complete installed package inventory differs from wheel")
            for name, digest in expected.items():
                if hashlib.sha256((package.parent / name).read_bytes()).hexdigest() != digest:
                    raise ValueError("Installed package bytes differ from wheel")
                if prefix == "gaugelink" and hashlib.sha256((source / "src" / name).read_bytes()).hexdigest() != digest:
                    raise ValueError("Product source differs from installed wheel")
            report[prefix] = {"files": len(expected), "path": str(package),
                              "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
                              "complete_inventory_and_bytes_match": True}
        names = list(TESTS) + (["test_link_consolidated.py"] if args.with_consolidated else [])
        for name in [*names, "pty_support.py"]:
            shutil.copyfile(source / "tests" / name, root / name)
        (root / "pytest.ini").write_text("[pytest]\n")
        env = {k: v for k, v in os.environ.items()
               if k not in {"PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"}}
        env.update(PYTHONNOUSERSITE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")

        def run(name: str, arguments: list[str], expected_exit: int = 0) -> str:
            child = subprocess.run([sys.executable, "-I", *arguments], cwd=root, env=env,
                                   capture_output=True, text=True, timeout=300)
            (root / (name + ".log")).write_text(child.stdout + child.stderr)
            report["steps"].append({"name": name, "exit_code": child.returncode})
            if child.returncode != expected_exit:
                raise ValueError("Installed execution failed: " + name)
            return child.stdout

        run("tests", ["-m", "pytest", "-q", "-c", "pytest.ini", "-o", "pythonpath=",
                      *names, "--junitxml=installed.xml"])
        cases = ET.parse(root / "installed.xml").findall(".//testcase")
        skips = [case for case in cases if case.find("skipped") is not None]
        if (not cases or any(case.find("failure") is not None or case.find("error") is not None for case in cases)
                or len(skips) != 1 or skips[0].attrib.get("name") != "test_missing_net_is_explicit"):
            raise ValueError("Require passing full product tests and only the intentional core-only alternate-case skip")
        report.update(passed=len(cases) - len(skips), intentional_skips=len(skips))
        old = json.loads(run("core-demo", ["-m", "gaugelink", "demo", "--journal", "original.sqlite"]))
        repeated = json.loads(run("core-retry", ["-m", "gaugelink", "demo", "--journal", "original.sqlite"]))
        if old["capture_id"] != repeated["capture_id"] or repeated["created"] is not False:
            raise ValueError("Original core idempotency changed")
        run("core-verify", ["-m", "gaugelink", "verify", "--journal", "original.sqlite"])
        scenarios = {}
        for scenario in ("normal", "outside-limit", "malformed", "empty"):
            output = "station-" + scenario
            text = run(output, ["-m", "gaugelink", "station", "demo", "--scenario", scenario,
                                "--output-dir", output], 2 if scenario in {"malformed", "empty"} else 0)
            scenarios[scenario] = json.loads(text)
            run(output + "-inspect", ["-m", "gaugelink", "station", "inspect", output],
                2 if scenario in {"malformed", "empty"} else 0)
            run(output + "-restore", ["-m", "gaugelink", "station", "restore-raw", output,
                                       "--output", output + ".bin"])
            if (root / (output + ".bin")).read_bytes() != (root / output / "fixture.bin").read_bytes():
                raise ValueError("Restored original bytes differ from synthetic source")
        report.update(scenarios=scenarios, status="PASS", scope="complete_product_tests_not_full_NET_monorepo")
    except BaseException as exc:
        report.update(status="BLOCKED", reason=str(exc))
        raise
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        (root / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
