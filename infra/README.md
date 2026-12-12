# PlayDate infra (CDK)

Python CDK app: DynamoDB table `playdate` (+ `GSI1`), one router Lambda (`playdate.router.lambda_handler`, code from `../src`), and an HTTP API with explicit routes for every operation in `api/openapi.yaml`, all proxied to the Lambda.

The stack also hosts `web/` from a private S3 bucket behind CloudFront (HTTPS, default `*.cloudfront.net` certificate, Origin Access Control). `cdk deploy` uploads the site, writes `config.js` with the deployed API URL, and invalidates the CloudFront cache; the URL is the `WebsiteUrl` output. For local runs, `start-web.sh` generates `web/config.js` (gitignored) from the repo `.env`.

A Cognito user pool (Lite tier, email + password, self sign-up) with a hosted login domain (`pibble-playdate`) and a public web app client (authorization code + PKCE, callbacks to the CloudFront URL and `http://localhost:8000/`). Outputs: `UserPoolId`, `UserPoolClientId`, `CognitoDomainUrl`. The app client also allows `ADMIN_USER_PASSWORD_AUTH`, which needs AWS credentials, so tests and scripts can get tokens. Every API route requires a Cognito token (HTTP API JWT authorizer, audience = the web client). CORS allows only the CloudFront URL and `http://localhost:8000`.

Run from `infra/`:

```bash
uv sync
uv run pytest                 # template tests
cdk synth                     # no AWS access needed
set -a; . ../.env; set +a     # SMTP_USER / SMTP_FROM are required for synth/deploy
cdk deploy                    # needs AWS credentials; first time: cdk bootstrap
uv run python seed_admin.py --email me@example.com --display-name "Name" --level lead   # after deploy
```

`seed_admin.py` makes someone an admin. If they have no Cognito user yet, it creates one, and Cognito emails them a temporary password and the site link. They choose a new password on first sign-in. It then sets `isAdmin` on their profile, creating the profile if needed. Run it again for an existing user to promote them.

`seed_test_users.py` adds demo users for trying out the UI: `pd-demo-{alex,priya}@example.com` (leads), `pd-demo-{sam,jordan}@example.com` (wranglers), and `pd-demo-casey@example.com` (level none). All share the password from `PLAYDATE_DEMO_PASSWORD` (e.g. in `.env`) or `--password`. No email is sent, and existing users are skipped.

Both scripts read the user pool ID from the `PlayDateStack` outputs (or `--user-pool-id` / `USER_POOL_ID`) and the table from `--table` / `TABLE_NAME` (default `playdate`), and use the standard boto3 credential chain.
