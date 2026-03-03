"""
generate_db.py (GitHub submission version)

Space Mission Operations database (SQLite)

This script generates the full database from scratch (no external datasets).

Run:
  python3 generate_db.py

Output:
  space_mission_ops.sqlite

Realism choices included on purpose:
- Missing data: small % of telemetry sensor fields are set to NULL (sensor dropouts).
- Duplicate data: some spacecraft model names and experiment titles repeat (series models / repeated protocols).
"""

import os
import math
import random
import sqlite3
from datetime import date, timedelta, datetime

DB_PATH = "space_mission_ops.sqlite"

SCHEMA_SQL = r"""PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS telemetry_readings;
DROP TABLE IF EXISTS fuel_logs;
DROP TABLE IF EXISTS mission_experiments;
DROP TABLE IF EXISTS mission_astronauts;
DROP TABLE IF EXISTS experiments;
DROP TABLE IF EXISTS astronauts;
DROP TABLE IF EXISTS missions;
DROP TABLE IF EXISTS spacecraft;

CREATE TABLE spacecraft (
  spacecraft_id       INTEGER PRIMARY KEY,
  model_name          TEXT NOT NULL,
  spacecraft_type     TEXT NOT NULL CHECK (spacecraft_type IN ('Crewed','Cargo','Probe','Lander','StationModule')),
  manufacturer        TEXT NOT NULL,
  first_flight_year   INTEGER NOT NULL CHECK (first_flight_year BETWEEN 1957 AND 2100),
  fuel_capacity_kg    REAL NOT NULL CHECK (fuel_capacity_kg > 0),
  max_crew            INTEGER NOT NULL CHECK (max_crew BETWEEN 0 AND 12)
);

CREATE TABLE missions (
  mission_id            INTEGER PRIMARY KEY,
  spacecraft_id         INTEGER NOT NULL,
  mission_name          TEXT NOT NULL,
  launch_date           TEXT NOT NULL,
  planned_duration_days INTEGER NOT NULL CHECK (planned_duration_days BETWEEN 1 AND 2000),
  mission_priority      TEXT NOT NULL CHECK (mission_priority IN ('Low','Medium','High','Critical')),
  destination           TEXT NOT NULL CHECK (destination IN ('LEO','Moon','Mars','Asteroid','DeepSpace','ISS','LunarGateway')),
  budget_million_usd    REAL NOT NULL CHECK (budget_million_usd > 0),
  FOREIGN KEY (spacecraft_id) REFERENCES spacecraft(spacecraft_id)
);

CREATE TABLE astronauts (
  astronaut_id       INTEGER PRIMARY KEY,
  full_name          TEXT NOT NULL,
  nationality        TEXT NOT NULL,
  age_years          INTEGER NOT NULL CHECK (age_years BETWEEN 22 AND 70),
  experience_level   TEXT NOT NULL CHECK (experience_level IN ('Junior','Mid','Senior','Veteran')),
  medical_clearance  TEXT NOT NULL CHECK (medical_clearance IN ('Cleared','Conditional','Withheld'))
);

CREATE TABLE experiments (
  experiment_id      INTEGER PRIMARY KEY,
  experiment_title   TEXT NOT NULL,
  category           TEXT NOT NULL CHECK (category IN ('Biology','Materials','Astrophysics','Radiation','Robotics','HumanFactors')),
  risk_level         TEXT NOT NULL CHECK (risk_level IN ('Low','Medium','High','Critical')),
  required_power_kw  REAL NOT NULL CHECK (required_power_kw >= 0),
  requires_eva       INTEGER NOT NULL CHECK (requires_eva IN (0,1)),
  data_volume_gb     REAL NOT NULL CHECK (data_volume_gb >= 0)
);

CREATE TABLE mission_astronauts (
  mission_id     INTEGER NOT NULL,
  astronaut_id   INTEGER NOT NULL,
  role           TEXT NOT NULL CHECK (role IN ('Commander','Pilot','MissionSpecialist','FlightEngineer','PayloadSpecialist')),
  hours_trained  REAL NOT NULL CHECK (hours_trained >= 0),
  PRIMARY KEY (mission_id, astronaut_id),
  FOREIGN KEY (mission_id) REFERENCES missions(mission_id),
  FOREIGN KEY (astronaut_id) REFERENCES astronauts(astronaut_id)
);

CREATE TABLE mission_experiments (
  mission_id     INTEGER NOT NULL,
  experiment_id  INTEGER NOT NULL,
  scheduled_day  INTEGER NOT NULL CHECK (scheduled_day BETWEEN 1 AND 2000),
  status         TEXT NOT NULL CHECK (status IN ('Planned','Running','Complete','Aborted')),
  PRIMARY KEY (mission_id, experiment_id),
  FOREIGN KEY (mission_id) REFERENCES missions(mission_id),
  FOREIGN KEY (experiment_id) REFERENCES experiments(experiment_id)
);

CREATE TABLE fuel_logs (
  fuel_log_id        INTEGER PRIMARY KEY,
  mission_id         INTEGER NOT NULL,
  log_date           TEXT NOT NULL,
  remaining_fuel_kg  REAL NOT NULL CHECK (remaining_fuel_kg >= 0),
  burn_reason        TEXT NOT NULL CHECK (burn_reason IN ('Launch','OrbitRaise','CourseCorrection','Landing','StationKeeping','EVA')),
  FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
);

CREATE TABLE telemetry_readings (
  reading_id              INTEGER PRIMARY KEY,
  mission_id              INTEGER NOT NULL,
  timestamp_utc           TEXT NOT NULL,
  onboard_temperature_c   REAL,
  cabin_pressure_kpa      REAL,
  oxygen_pct              REAL,
  radiation_msv           REAL,
  comms_status            TEXT NOT NULL CHECK (comms_status IN ('Nominal','Degraded','Lost')),
  FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
);
"""


def choose_weighted(options, weights):
    """Weighted random choice without extra libraries."""
    r = random.random() * sum(weights)
    total = 0.0
    for opt, w in zip(options, weights):
        total += w
        if total >= r:
            return opt
    return options[-1]


def mission_priority_from_budget(budget_m):
    """Turns a budget into an ordinal priority label."""
    if budget_m < 120:
        return "Low"
    if budget_m < 250:
        return "Medium"
    if budget_m < 500:
        return "High"
    return "Critical"


def seasonal_temperature_c(d):
    """Interval-scale variable: temperature in Celsius (arbitrary zero)."""
    doy = d.timetuple().tm_yday
    base = 18 + 4 * math.sin(2 * math.pi * (doy - 120) / 365.0)
    return round(base + random.gauss(0, 1.2), 1)


def main():
    random.seed(42)

    # Always regenerate from scratch.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(SCHEMA_SQL)

    # Categorical lists
    spacecraft_types = ["Crewed", "Cargo", "Probe", "Lander", "StationModule"]
    manufacturers = ["AstraNova", "OrionWorks", "Helios Dynamics", "Kestrel Aerospace", "Polar Launch Systems"]
    destinations = ["LEO", "Moon", "Mars", "Asteroid", "DeepSpace", "ISS", "LunarGateway"]
    categories = ["Biology", "Materials", "Astrophysics", "Radiation", "Robotics", "HumanFactors"]
    risk_levels = ["Low", "Medium", "High", "Critical"]
    roles = ["Commander", "Pilot", "MissionSpecialist", "FlightEngineer", "PayloadSpecialist"]
    comms_states = ["Nominal", "Degraded", "Lost"]
    burn_reasons = ["Launch", "OrbitRaise", "CourseCorrection", "Landing", "StationKeeping", "EVA"]
    nationalities = ["USA", "UK", "India", "Japan", "Canada", "Germany", "France", "Italy", "Brazil", "Australia"]
    exp_levels = ["Junior", "Mid", "Senior", "Veteran"]
    clearances = ["Cleared", "Conditional", "Withheld"]
    statuses = ["Planned", "Running", "Complete", "Aborted"]

    # -----------------------------
    # spacecraft (20 rows)
    # Duplicate model names are deliberate: NX-005 and NX-012 appear twice.
    # -----------------------------
    model_names = ["NX-%03d" % i for i in range(1, 19)] + ["NX-005", "NX-012"]

    spacecraft_rows = []
    for sc_id in range(1, 21):
        model = model_names[sc_id - 1]
        sc_type = choose_weighted(spacecraft_types, [0.35, 0.25, 0.15, 0.15, 0.10])
        manu = random.choice(manufacturers)
        year = random.randint(1998, 2032)

        # Ratio-scale (meaningful zero)
        fuel_cap = round(random.lognormvariate(math.log(9000), 0.5), 1)

        max_crew = 0 if sc_type == "Probe" else random.randint(0, 7)
        spacecraft_rows.append((sc_id, model, sc_type, manu, year, fuel_cap, max_crew))

    conn.executemany("INSERT INTO spacecraft VALUES (?,?,?,?,?,?,?)", spacecraft_rows)

    # -----------------------------
    # missions (120 rows)
    # -----------------------------
    mission_rows = []
    start = date(2024, 1, 1)
    prefixes = ["Aurora", "Kepler", "Voyager", "Artemis", "Pioneer", "Odyssey", "Zenith"]

    for mid in range(1, 121):
        sc_id = random.randint(1, 20)
        launch = start + timedelta(days=random.randint(0, 800))
        dest = choose_weighted(destinations, [0.35, 0.12, 0.08, 0.08, 0.10, 0.22, 0.05])

        duration = int(max(3, min(1200, round(random.gauss(180, 140)))))

        # Ratio-scale
        budget = round(max(30, random.lognormvariate(math.log(180), 0.55)), 1)

        priority = mission_priority_from_budget(budget)
        name = "%s-%03d" % (random.choice(prefixes), mid)

        mission_rows.append((mid, sc_id, name, launch.isoformat(), duration, priority, dest, budget))

    conn.executemany("INSERT INTO missions VALUES (?,?,?,?,?,?,?,?)", mission_rows)

    # -----------------------------
    # astronauts (240 rows)
    # -----------------------------
    first_names = ["Asha","Liam","Noah","Maya","Ethan","Sara","Arjun","Nina","Kenji","Elena","Mateo","Ivy","Zara","Omar","Hana","Theo"]
    last_names = ["Patel","Nguyen","Smith","Garcia","Khan","Ito","Brown","Silva","Miller","Rossi","Chen","Singh","Martin","Lee","Jones","Lopez"]

    astronaut_rows = []
    for aid in range(1, 241):
        full_name = "%s %s" % (random.choice(first_names), random.choice(last_names))
        nat = random.choice(nationalities)
        age = int(min(65, max(24, round(random.gauss(38, 7)))))
        exp = choose_weighted(exp_levels, [0.36, 0.30, 0.22, 0.12])
        med = choose_weighted(clearances, [0.88, 0.10, 0.02])
        astronaut_rows.append((aid, full_name, nat, age, exp, med))

    conn.executemany("INSERT INTO astronauts VALUES (?,?,?,?,?,?)", astronaut_rows)

    # -----------------------------
    # experiments (200 rows)
    # Duplicate titles are deliberate (repeated protocols).
    # -----------------------------
    base_titles = [
        "Microgravity Plant Growth",
        "Radiation Shielding Test",
        "3D Printing Alloy Trial",
        "Crew Sleep and Alertness",
        "Autonomous Docking Demo",
        "Cosmic Ray Spectrometry",
        "Protein Crystal Growth",
        "Dust Mitigation Robotics",
    ]
    titles = base_titles + ["Microgravity Plant Growth", "Autonomous Docking Demo"]

    experiment_rows = []
    for eid in range(1, 201):
        title = random.choice(titles)
        cat = choose_weighted(categories, [0.18, 0.18, 0.16, 0.12, 0.18, 0.18])
        risk = choose_weighted(risk_levels, [0.45, 0.33, 0.17, 0.05])
        power = round(max(0, random.gauss(2.2, 1.0)), 2)
        requires_eva = 1 if (cat in ("Robotics", "Materials") and random.random() < 0.15) else 0
        data_gb = round(max(0, random.lognormvariate(math.log(8), 0.7)), 2)
        experiment_rows.append((eid, title, cat, risk, power, requires_eva, data_gb))

    conn.executemany("INSERT INTO experiments VALUES (?,?,?,?,?,?,?)", experiment_rows)

    # -----------------------------
    # mission_astronauts (composite PK)
    # -----------------------------
    assignment_rows = []
    for (mid, sc_id, _name, _launch, duration, _prio, _dest, _budget) in mission_rows:
        max_crew = conn.execute("SELECT max_crew FROM spacecraft WHERE spacecraft_id=?", (sc_id,)).fetchone()[0]
        if max_crew <= 0:
            continue

        min_crew = 2 if max_crew >= 2 else 1
        crew_size = random.randint(min_crew, min(max_crew, 6))
        crew_ids = random.sample(range(1, 241), crew_size)

        for idx, aid in enumerate(crew_ids):
            role = "Commander" if idx == 0 else choose_weighted(roles, [0.0, 0.18, 0.45, 0.22, 0.15])
            hours = round(min(5000, max(10, random.gauss(900, 450))), 1)
            assignment_rows.append((mid, aid, role, hours))

    conn.executemany("INSERT INTO mission_astronauts VALUES (?,?,?,?)", assignment_rows)

    # -----------------------------
    # mission_experiments (composite PK)
    # -----------------------------
    mission_experiment_rows = []
    for (mid, _sc_id, _name, _launch, duration, _prio, _dest, _budget) in mission_rows:
        n = int(max(3, min(10, round(random.gauss(6, 2)))))
        exp_ids = random.sample(range(1, 201), n)
        for eid in exp_ids:
            day = random.randint(1, min(duration, 2000))
            status = choose_weighted(statuses, [0.55, 0.10, 0.30, 0.05])
            mission_experiment_rows.append((mid, eid, day, status))

    conn.executemany("INSERT INTO mission_experiments VALUES (?,?,?,?)", mission_experiment_rows)

    # -----------------------------
    # fuel_logs
    # -----------------------------
    fuel_rows = []
    fuel_id = 1

    for (mid, sc_id, _name, launch, duration, _prio, _dest, _budget) in mission_rows:
        cap = conn.execute("SELECT fuel_capacity_kg FROM spacecraft WHERE spacecraft_id=?", (sc_id,)).fetchone()[0]
        remaining = cap
        launch_d = date.fromisoformat(launch)

        k = random.randint(6, 16)
        for _ in range(k):
            d = launch_d + timedelta(days=random.randint(0, min(duration, 365)))
            reason = choose_weighted(burn_reasons, [0.28, 0.12, 0.18, 0.06, 0.26, 0.10])

            burn_amt = max(0, random.gauss(cap * 0.03, cap * 0.015))
            remaining = max(0.0, remaining - burn_amt)

            fuel_rows.append((fuel_id, mid, d.isoformat(), round(remaining, 1), reason))
            fuel_id += 1

    conn.executemany("INSERT INTO fuel_logs VALUES (?,?,?,?,?)", fuel_rows)

    # -----------------------------
    # telemetry_readings (target ~2000–2500 total)
    #
    # Missing data is deliberate: small % of sensor values set to NULL.
    # -----------------------------
    tele_rows = []
    rid = 1

    for (mid, _sc_id, _name, launch, duration, _prio, _dest, _budget) in mission_rows:
        launch_d = date.fromisoformat(launch)
        n = random.randint(12, 22)  # controls total row count

        for _ in range(n):
            ts = datetime.combine(launch_d + timedelta(days=random.randint(0, min(duration, 365))), datetime.min.time())
            ts = ts + timedelta(hours=random.randint(0, 23), minutes=random.randint(0, 59))

            temp = seasonal_temperature_c(ts.date())
            press = round(random.gauss(101.3, 1.8), 1)
            oxy = round(min(23.0, max(18.0, random.gauss(20.9, 0.6))), 2)
            rad = round(max(0.0, random.gauss(0.45, 0.25)), 3)
            comms = choose_weighted(comms_states, [0.88, 0.10, 0.02])

            # deliberate NULL insertion (missing telemetry)
            if random.random() < 0.025:
                temp = None
            if random.random() < 0.020:
                press = None
            if random.random() < 0.030:
                oxy = None
            if random.random() < 0.025:
                rad = None

            tele_rows.append((rid, mid, ts.strftime("%Y-%m-%dT%H:%M:%SZ"), temp, press, oxy, rad, comms))
            rid += 1

    conn.executemany("INSERT INTO telemetry_readings VALUES (?,?,?,?,?,?,?,?)", tele_rows)

    conn.commit()
    conn.close()

    print("Created:", DB_PATH)
    print("telemetry_readings rows:", len(tele_rows))


if __name__ == "__main__":
    main()
