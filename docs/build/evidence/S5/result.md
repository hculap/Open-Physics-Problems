# S5: It is live (deployed /, /problems/, a problem page, /join.txt, data files; self-test page shows W5 record)

- status: **PASS**
- detail: deployed site at https://open-physics-problems.netlify.app/ answers and shows the W5 record
- where: remote
- subject: `sha256:e5c2438e26641088d8fa5e60a2eeaf5a941ffccab13dfe35eb204f0dd4d6ec2f`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh variable get OPP_SITE_URL` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/problems/` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/p/selftest/n-0002/` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/join.txt` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/problems.json` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/leaderboard.json` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/feed.xml` → exit 0
- `uv run python -c 'import json,sys; sys.path.insert(0,'"'"'tools'"'"'); import oppcore as o; e=o.validate(json.load(open(sys.argv[1])), sys.argv[2]); print(e[:3]); sys.exit(1 if e else 0)' <tmp> problems-index` → exit 0
- `uv run python -c 'import json,sys; sys.path.insert(0,'"'"'tools'"'"'); import oppcore as o; e=o.validate(json.load(open(sys.argv[1])), sys.argv[2]); print(e[:3]); sys.exit(1 if e else 0)' <tmp> leaderboard` → exit 0

## GitHub runs

- none

## Evidence

    site: https://open-physics-problems.netlify.app/
    GET /: 200
    GET /problems/: 200
    GET /p/selftest/n-0002/: 200
    GET /join.txt: 200
    GET /problems.json: 200
    GET /leaderboard.json: 200
    GET /feed.xml: 200
    problems.json validates against problems-index: True
    leaderboard.json validates against leaderboard: True
    leaderboard.json main_sha 3b02dc8c46860eec36830f7fa8d12d73095ab604, records_sha adff70ec1e1af4ef05ba091ccecb7b01a0f0a508
    self-test page shows the W5 record (problems/selftest/solutions/n-0002/hculap/2026-11-30-5162205.json): True
