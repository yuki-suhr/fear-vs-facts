import json, os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_data as b

def test_airline_detection():
    assert b.is_airline("121") and b.is_airline("091,121") and not b.is_airline("091")

def test_airline_names():
    assert b.nice_name("AMERICAN AIRLINES INC") == "American Airlines"
    assert b.nice_name("UNITED PARCEL SERVICE CO") == "UPS"
    assert b.nice_name("COLGAN AIR INC DBA CONTINENTAL CONNECTION") == "Colgan Air (as Continental Connection)"
    assert b.nice_name("Peninsula AviationServices Inc.,") == "Peninsula AviationServices"

def test_cause_categories():
    assert b.cause_category("Personnel issues-Action/decision-Action-Incorrect action performance-Pilot - C") == "Pilot / crew / people"
    assert b.cause_category("Environmental issues-Conditions/weather/phenomena-Turbulence-Clear air turbulence") == "Weather / turbulence"
    assert b.cause_category("Aircraft-Aircraft oper/perf/capability-Performance/control parameters") == "Plane handling (control, speed)"
    assert b.cause_category("Aircraft-Aircraft systems-Fuel system") == "Aircraft / mechanical"
    assert b.cause_category("Personnel issues-Action/decision-ATC personnel") == "Air traffic control"

def test_current_data_passes_check():
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "..", "scripts", "validate_data.py")])
    assert r.returncode == 0
