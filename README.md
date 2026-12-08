# pibble-playdate

VBAS Doggo Playgroup Thingy: a small, low-cost web app for signing up for and managing dog play date events. Volunteers sign up for events, leads create and run them, and an admin designates leads. Anonymous access is not allowed.

## Stack
- Frontend: vanilla HTML/CSS/JS (`web/`)
- Backend: AWS serverless (API Gateway, Lambda with Python 3.13, DynamoDB), deployed with CDK
- Auth: AWS Cognito with social sign-in

## Local development
`./start-web.sh` serves the wireframe at http://localhost:8000, and `./stop-web.sh` stops it.

See `SPEC.md` for requirements and project phases.
