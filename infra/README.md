# PlayDate infra (CDK)

Python CDK app: DynamoDB table `playdate` (+ `GSI1`), one router Lambda (`playdate.router.lambda_handler`, code from `../src`), and an HTTP API with explicit routes for every operation in `api/openapi.yaml`, all proxied to the Lambda.

Run from `infra/`:

```bash
uv sync
uv run pytest                 # template tests
cdk synth                     # no AWS access needed
cdk deploy                    # needs AWS credentials; first time: cdk bootstrap
uv run python seed_admin.py --display-name "Name" --email me@example.com   # after deploy
```

`seed_test_users.py` (same `--table`/`TABLE_NAME` handling) adds a few non-admin test users for trying out the UI; existing users are never overwritten. Ids: `alex`, `priya` (leads), `sam`, `jordan` (wranglers), `casey` (level none).

`seed_admin.py` takes the table from `--table` or `TABLE_NAME` (default `playdate`) and uses the standard boto3 credential chain.
