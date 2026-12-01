# S5: It is live (deployed /, /problems/, a problem page, /join.txt, data files; self-test page shows W5 record)

- status: **PASS**
- detail: deployed site at https://open-physics-problems.netlify.app/ is built from this commit, answers, and shows the W5 record in effect
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/problems/` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/p/selftest/n-0002/` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/join.txt` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/problems.json` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/leaderboard.json` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/feed.xml` → exit 0
- `uv run python -c 'import json,sys; sys.path.insert(0,'"'"'tools'"'"'); import oppcore as o; e=o.validate(json.load(open(sys.argv[1])), sys.argv[2]); print(e[:3]); sys.exit(1 if e else 0)' <tmp> problems-index` → exit 0
- `uv run python -c 'import json,sys; sys.path.insert(0,'"'"'tools'"'"'); import oppcore as o; e=o.validate(json.load(open(sys.argv[1])), sys.argv[2]); print(e[:3]); sys.exit(1 if e else 0)' <tmp> leaderboard` → exit 0
- `curl --fail --silent --show-error --location --proto =https --tlsv1.2 --max-time 60 --max-filesize 52428800 --output <tmp> https://open-physics-problems.netlify.app/p/lorentz-restricted-connected/v1/` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/compare/4d71c76913767f498bc2075a24e86e06989525b3...a7ef00219a4551efa972a91a2c4d3b0cad71a247 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0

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
    GET /p/lorentz-restricted-connected/v1/ (a published problem page): 200
    leaderboard.json main_sha a5ea46171acfedffd32bc529e59f7e35ad477559, records_sha a7ef00219a4551efa972a91a2c4d3b0cad71a247
    live main_sha a5ea46171acfedffd32bc529e59f7e35ad477559, this commit a5ea46171acfedffd32bc529e59f7e35ad477559
    live records_sha a7ef00219a4551efa972a91a2c4d3b0cad71a247 at or after the W5 run's records commit 4d71c76913767f498bc2075a24e86e06989525b3: True
    leaderboard.json: problems/selftest/solutions/n-0002/hculap/2026-11-30-9bebb9f.json in effect with run gh-46531920561-1 among its evaluations: True
    self-test page: the article r-9bebb9fb1dfcee01-d3658314 for 2026-11-30-9bebb9f.json has data-status ['in-effect']
