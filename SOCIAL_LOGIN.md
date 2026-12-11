# Social Login Setup Worksheet (Google, Facebook)

Fill this in as the Google and Meta apps get created. **Don't put secrets here.** This file is committed, so client secrets go in `.env` under the variable names listed below.

## 1. Values from Cognito (already deployed)

You'll paste these into the Google and Meta consoles.

All of these live in `.env` (not committed):

| Item | `.env` variable |
|---|---|
| AWS region | `AWS_REGION` |
| User pool ID | `COGNITO_USER_POOL_ID` |
| Web app client ID | `COGNITO_CLIENT_ID` |
| Cognito domain | `COGNITO_DOMAIN` |
| **OAuth redirect URI** | `$COGNITO_DOMAIN/oauth2/idpresponse` |
| Site URL | `SITE_URL` |
| Privacy policy URL | `$SITE_URL/privacy.html` |
| Terms of service URL | `$SITE_URL/terms.html` |

Cognito redirects back to the site at the end of login (`$SITE_URL/` and `http://localhost:8000/`). That is set on the Cognito app client and isn't entered at Google or Meta.

## 2. Google

Set up in Google Cloud Console → APIs & Services.

| Setting at Google | Enter |
|---|---|
| OAuth consent screen, user type | External |
| Consent screen publishing status | **In production** (in Testing, only listed test users can log in and refresh tokens expire after 7 days) |
| Scopes | `openid`, `email`, `profile` (no Google verification needed) |
| Authorized domains | `amazoncognito.com`, `cloudfront.net` |
| Credentials → OAuth client ID, type | Web application |
| Authorized JavaScript origins | `$COGNITO_DOMAIN` |
| Authorized redirect URIs | `$COGNITO_DOMAIN/oauth2/idpresponse` |
| App privacy policy link | `$SITE_URL/privacy.html` |
| App terms of service link | `$SITE_URL/terms.html` |

Values to bring back:

| Item | Value / location |
|---|---|
| Google Cloud project ID | `.env`: `GOOGLE_PROJECT_ID` |
| Client ID | `.env`: `GOOGLE_CLIENT_ID` |
| Client secret | `.env`: `GOOGLE_CLIENT_SECRET` |
| Consent screen published? | not yet |

## 3. ~~Facebook (Meta)~~

~~Set up in Meta for Developers. Create an app with the "Authenticate and request data from users with Facebook Login" use case.~~

| ~~Setting at Meta~~ | ~~Enter~~ |
|---|---|
| ~~Facebook Login → Valid OAuth Redirect URIs~~ | ~~`$COGNITO_DOMAIN/oauth2/idpresponse`~~ |
| ~~Client OAuth login / Web OAuth login~~ | ~~On~~ |
| ~~Enforce HTTPS~~ | ~~On~~ |
| ~~App settings → App domains~~ | ~~Cognito domain host~~ |
| ~~Permissions~~ | ~~`public_profile`, `email` (no app review needed)~~ |
| ~~Privacy policy URL~~ | ~~_required before going Live; page not written yet_~~ |
| ~~User data deletion instructions URL~~ | ~~_required before going Live; page not written yet_~~ |
| ~~App mode~~ | ~~**Live** (in Development mode, only app roles/testers can log in)~~ |

~~Values to bring back:~~

| ~~Item~~ | ~~Value / location~~ |
|---|---|
| ~~App ID~~ | |
| ~~App secret~~ | ~~`.env`: `FACEBOOK_APP_SECRET`~~ |
| ~~Graph API version~~ | ~~(e.g. `v21.0`, shown in the app dashboard)~~ |
| ~~App is Live?~~ | ~~yes / no~~ |



## 4. Feedback from Rick
**BIG CHANGE:** I am dropping Facebook (Meta) login completely.

TODO 1: I need to supply url's for Privacy Policy and TOS documents. Let's just generate minimal Privacy and TOS docs and stick them in the web bucket.

TODO 2: I prefer to keep significant identifiers like Client ID and Project ID in `.env` and not in the public git repo. Let's move the Cognito IDs there as well.

My Google Auth is currently in Testing status.



## 5.  What happens next (for Claude)

Once the values above are filled in:

- Add `UserPoolIdentityProviderGoogle`  to `infra/stack.py`. Map attributes `email → email` and `name → name`, and read the secrets from `.env` at synth time.
- Add `GOOGLE`  to the app client's supported identity providers.
- ~~Write the privacy policy and data deletion pages (served from `web/`).~~ Done: `web/privacy.html` (includes data deletion) and `web/terms.html`.
- Notes:
  - ~~Facebook accounts with no email address can't match an invite.~~
  - Each invite allows one login method.
