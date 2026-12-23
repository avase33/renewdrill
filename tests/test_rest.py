# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
import json
from datetime import date

import pytest
from conftest import HERE, client

from renewdrill import dates, report
from renewdrill.cli import main
from renewdrill.config import Client, ConfigError, parse
from renewdrill.rehearse import Outcome, Record


@pytest.mark.parametrize("data,message", [
    ({}, "no clients"), ({"clients": []}, "unknown setting clients"), ({"client": [{"name": "a"}]}, "run is a command"), ({"client": [{"run": "x {urll}"}]}, r"no \{urll\}"),
    ({"service": {"key": "dsa"}, "client": [{"run": "x"}]}, "rsa or ec"), ({"service": {"host": "a", "names": ["b"]}, "client": [{"run": "x"}]}, "contains service.host"),
    ({"client": [{"name": "a", "run": "x"}, {"name": "a", "run": "y"}]}, "same name"), ({"client": [{"run": "x", "mutal": True}]}, "unknown setting mutal")])
def test_mistakes_in_the_file(data, message):
    with pytest.raises(ConfigError, match=message):
        parse(data, HERE)


def test_braces_of_the_command_are_left_alone():
    c = parse({"client": [{"run": ["awk", "{print $1}", "{url}"]}]}, HERE).clients[0]
    from renewdrill.config import fill
    assert [fill(x, {"url": "U"}) for x in c.run] == ["awk", "{print $1}", "U"]


def test_dates():
    plan = dates.renewals(date(2027, 2, 10), date(2029, 12, 31))
    assert plan[0] == (date(2027, 1, 11), 200) and plan[1] == (date(2027, 5, 24), 100)
    assert all(b[0] > a[0] for a, b in zip(plan, plan[1:], strict=False))
    assert {days for day, days in plan if day >= date(2029, 3, 15)} == {47}
    assert "2028: 6 renewals" in dates.text(date(2027, 2, 10), date(2029, 12, 31)) or "2028: 5 renewals" in dates.text(date(2027, 2, 10), date(2029, 12, 31))


def records():
    c = Client("<b>app</b>", ("x",))
    good = {d: Outcome(True) for d in ("today", "same-key", "100-days", "47-days")}
    return [Record(c, {**good, "new-key": Outcome(False, "error: <script>alert(1)</script>"), "expired": Outcome(True)}), Record(Client("gone", ("y",)), skipped="y is not installed")]


def test_reports():
    text, md, page = report.text(records()), report.markdown(records()), report.page(records())
    assert text.startswith("1 of 1 clients will break at a renewal. 1 accepts certificates that should be refused.")
    assert "BREAKS" in text and "OPEN" in text and "skipped: y is not installed" in text and "**BREAKS**" in md
    assert "<script>" not in page and "<b>app" not in page
    for body in (text, md, page, report.dump(records())):
        assert "renewdrill by Akhil Vase" in body
    codes = [f["code"] for f in json.loads(report.dump(records()))["clients"][0]["findings"]]
    assert codes == ["remembers-key", "too-trusting"]


def _file(tmp_path, *clients):
    lines = []
    for c in clients:
        lines += ["[[client]]", f"name = {json.dumps(c['name'])}", f"run = {json.dumps(c['run'])}"]
    path = tmp_path / "drill.toml"
    path.write_text("\n".join(lines))
    return str(path)


def test_exit_codes(tmp_path, capsys):
    assert main(["run", _file(tmp_path, client("ready"))]) == 0
    assert "0 of 1 clients will break" in capsys.readouterr().out
    assert main(["run", _file(tmp_path, client("key", "{today_key_pin}")), "--format", "json", "--out", str(tmp_path / "o")]) == 1
    assert json.loads((tmp_path / "o").read_text())["clients"][0]["findings"][0]["code"] == "remembers-key"
    assert main(["run", _file(tmp_path, client("ready", roots="/dev/null"))]) == 2
    assert main(["run", str(tmp_path / "nothing.toml")]) == 3
    assert main(["dates", "--expires", "2027-02-10"]) == 0 and main(["drills"]) == 0


def test_nothing_is_left_behind(tmp_path, monkeypatch):
    import tempfile
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    path = _file(tmp_path, client("ready"))
    main(["run", path, "--out", str(tmp_path / "o")])
    assert not list(tmp_path.glob("renewdrill-*"))
