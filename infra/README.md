# PlayDate infra (CDK)

Python CDK app: DynamoDB table `playdate` (+ `GSI1`), one router Lambda (`playdate.router.lambda_handler`, code from `../src`), and an HTTP API with explicit routes for every operation in `api/openapi.yaml`, all proxied to the Lambda.

The stack also hosts `web/` from a private S3 bucket behind CloudFront (HTTPS, default `*.cloudfront.net` certificate, Origin Access Control). `cdk deploy` uploads the site, writes `config.js` with the deployed API URL, and invalidates the CloudFront cache; the URL is the `WebsiteUrl` output. The repo's own `web/config.js` is only used for local runs.

A Cognito user pool (Lite tier, email + password, self sign-up) with a hosted login domain (`pibble-playdate`) and a public web app client (authorization code + PKCE, callbacks to the CloudFront URL and `http://localhost:8000/`). Outputs: `UserPoolId`, `UserPoolClientId`, `CognitoDomainUrl`. The app client also allows `ADMIN_USER_PASSWORD_AUTH`, which needs AWS credentials, so tests and scripts can get tokens. Every API route requires a Cognito token (HTTP API JWT authorizer, audience = the web client). CORS allows only the CloudFront URL and `http://localhost:8000`.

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
