# Bowling Center Management and League System (PostgreSQL)

This PostgreSQL project supports bowling-center bookings, leagues, teams, scores, tournaments, and equipment. The standalone GUI uses Psycopg 3 and prompts for database credentials at startup. Sample data is fictional.

## Files

- `schema.sql` is the current PostgreSQL schema, including group bookings, six guests per lane, and five-bowler team/score limits.
- `seed.sql` loads the compact starter dataset.
- `large_sample_data.sql` adds about 216,700 varied sample records to a fresh seeded database.
- `upgrade_capacity_rules.sql` migrates an existing database from the earlier schema and repairs its generated roster/inventory data.
- `postgres_pycopg_milestone.py` is the standalone graphical application.
- `app.py` provides optional CLI subcommands through `DATABASE_URL`; `gui.py` is a compatibility launcher.
- `requirements.txt`, `data_dictionary.md`, and `bowling_center_erd.drawio` provide dependencies and design documentation.

## Start with a fresh database

Install PostgreSQL (including `psql` and `createdb`) and Python 3.10 or newer. The schema creates PostgreSQL's `btree_gist` extension for lane-overlap checks; the database role running the schema needs permission to create it. Then from this folder create the database and load the files:

```text
createdb bowling_center
psql -d bowling_center -f schema.sql
psql -d bowling_center -f seed.sql
psql -d bowling_center -f large_sample_data.sql
python -m pip install -r requirements.txt
```

The large sample script is a one-time load. It generates 10,000 named bowlers, leagues with random meeting days, 500 teams with five active members each, 30,000 games with 150,000 scores (five per team per game), 5,000 booking groups with one or two lane rows, tournaments, and consolidated named inventory with randomized quantities and conditions. The exact total varies slightly because the inventory is combined by product.

## Upgrade an existing database

If your database already has the earlier schema and sample rows, back it up, then run this migration once:

```text
psql -d YOUR_DATABASE_NAME -f upgrade_capacity_rules.sql
```

It adds paired lanes 5–8, converts each existing reservation into a booking group, splits parties over six across a second lane, combines matching inventory into one row with summed quantity, and caps active rosters and team-assigned scores at five. Excess active memberships are kept as history, and excess scores remain in the database without a team assignment. It does not add another large sample batch.

If PostgreSQL reports that the current transaction is aborted, first run `ROLLBACK;` in that same Query Tool session, then run the migration again. Do not rerun `large_sample_data.sql` against a database where it has already loaded; the updated script detects its generated customer email pattern and stops.

## Install and run the GUI

Install the Psycopg dependency:

```text
python -m pip install -r requirements.txt
```

Run the standalone file:

```text
python postgres_pycopg_milestone.py
```

Enter your existing PostgreSQL database name, username, and password in the startup prompts. The password is masked and kept in memory only for that run. It connects to `localhost` on port `5432` by default. Set `PGHOST` and/or `PGPORT` in PowerShell first if your server uses a different host or port.

The Reservations tab prompts for lane IDs separated by commas. A party of 1–6 needs one lane; a party of 7–12 needs exactly two. Each lane holds at most six guests. The booking group and its lane rows are inserted in one transaction, so the entire booking is rolled back if one lane is unavailable.

The Leagues & Scores tab shows meeting days, rosters, and scoring averages. The database rejects a sixth active roster member on a team and a sixth score for a team in one game. Bowler IDs appear beside names because different fictional bowlers can share a name.

## Safe access and migration decisions

Application values are passed to Psycopg as parameters (`%s` placeholders), keeping user input separate from SQL instructions. The multi-lane booking is transactional. The SQLite relationships transferred cleanly; PostgreSQL uses native date/time types, a lane-overlap exclusion constraint, and database triggers for the five-bowler roster and score limits.



