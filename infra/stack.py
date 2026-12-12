import os
from pathlib import Path
from typing import Any

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_lambda_event_sources as event_sources
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from aws_cdk import aws_ssm as ssm
from constructs import Construct

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
WEB_DIR = Path(__file__).resolve().parent.parent / "web"
LOCAL_SITE_URL = "http://localhost:8000/"
COGNITO_DOMAIN_PREFIX = "pibble-playdate"
SMTP_PASSWORD_PARAM = "/playdate/smtp-password"

ROUTES = [
    ("/events", [apigw.HttpMethod.GET, apigw.HttpMethod.POST]),
    (
        "/events/{eventId}",
        [apigw.HttpMethod.GET, apigw.HttpMethod.PUT, apigw.HttpMethod.DELETE],
    ),
    (
        "/events/{eventId}/participants/me",
        [apigw.HttpMethod.PUT, apigw.HttpMethod.DELETE],
    ),
    ("/users", [apigw.HttpMethod.GET, apigw.HttpMethod.POST]),
    ("/users/me", [apigw.HttpMethod.GET, apigw.HttpMethod.PUT]),
    ("/users/{userId}/level", [apigw.HttpMethod.PUT]),
]


class PlayDateStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs: Any) -> None:
        super().__init__(scope, construct_id, **kwargs)

        table = dynamodb.Table(
            self,
            "Table",
            table_name="playdate",
            partition_key=dynamodb.Attribute(name="PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="SK", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery_specification=dynamodb.PointInTimeRecoverySpecification(
                point_in_time_recovery_enabled=False
            ),
            removal_policy=RemovalPolicy.DESTROY,
            stream=dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
        )
        table.add_global_secondary_index(
            index_name="GSI1",
            partition_key=dynamodb.Attribute(name="GSI1PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI1SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        code = _lambda.Code.from_asset(str(SRC_DIR), exclude=["**/__pycache__", "*.pyc"])
        fn = _lambda.Function(
            self,
            "RouterFunction",
            runtime=_lambda.Runtime.PYTHON_3_13,
            handler="playdate.router.lambda_handler",
            code=code,
            memory_size=256,
            timeout=Duration.seconds(10),
            environment={"TABLE_NAME": table.table_name},
        )
        table.grant_read_write_data(fn)

        site_bucket = s3.Bucket(
            self,
            "SiteBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )
        distribution = cloudfront.Distribution(
            self,
            "SiteDistribution",
            default_root_object="index.html",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(site_bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            ),
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
        )
        site_origin = f"https://{distribution.distribution_domain_name}"
        site_url = f"{site_origin}/"

        notifier_fn = _lambda.Function(
            self,
            "NotifierFunction",
            runtime=_lambda.Runtime.PYTHON_3_13,
            handler="playdate.notifier.lambda_handler",
            code=code,
            memory_size=256,
            timeout=Duration.seconds(60),
            environment={
                "TABLE_NAME": table.table_name,
                "SITE_URL": site_url,
                "SMTP_USER": os.environ.get("SMTP_USER", ""),
                "SMTP_FROM": os.environ.get("SMTP_FROM", ""),
                "SMTP_PASSWORD_PARAM": SMTP_PASSWORD_PARAM,
                "SKIP_EMAIL_DOMAINS": "example.com",
            },
        )
        table.grant_read_data(notifier_fn)
        ssm.StringParameter.from_secure_string_parameter_attributes(
            self, "SmtpPassword", parameter_name=SMTP_PASSWORD_PARAM
        ).grant_read(notifier_fn)
        notifier_fn.add_event_source(
            event_sources.DynamoEventSource(
                table,
                starting_position=_lambda.StartingPosition.LATEST,
                batch_size=10,
                retry_attempts=2,
                report_batch_item_failures=True,
                filters=[
                    _lambda.FilterCriteria.filter(
                        {"dynamodb": {"Keys": {"PK": {"S": _lambda.FilterRule.begins_with("EVENT#")}}}}
                    )
                ],
            )
        )
        user_pool = cognito.UserPool(
            self,
            "UserPool",
            user_pool_name="playdate",
            feature_plan=cognito.FeaturePlan.LITE,
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True),
            sign_in_case_sensitive=False,
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            password_policy=cognito.PasswordPolicy(
                min_length=10,
                require_lowercase=False,
                require_uppercase=False,
                require_digits=False,
                require_symbols=False,
            ),
            user_invitation=cognito.UserInvitationConfig(
                email_subject="Your VBAS Doggo Playgroup Thingy account",
                email_body=(
                    f"You have been added to VBAS Doggo Playgroup Thingy. Sign in at {site_url} "
                    "with username {username} and temporary password {####}. "
                    "You will be asked to choose a new password. The temporary password expires in 7 days."
                ),
            ),
            removal_policy=RemovalPolicy.DESTROY,
        )
        fn.add_environment("USER_POOL_ID", user_pool.user_pool_id)
        user_pool.grant(fn, "cognito-idp:AdminCreateUser")
        user_pool_domain = user_pool.add_domain(
            "UserPoolDomain",
            cognito_domain=cognito.CognitoDomainOptions(domain_prefix=COGNITO_DOMAIN_PREFIX),
        )
        user_pool_client = user_pool.add_client(
            "WebClient",
            user_pool_client_name="playdate-web",
            generate_secret=False,
            auth_flows=cognito.AuthFlow(user_srp=True, admin_user_password=True),
            o_auth=cognito.OAuthSettings(
                flows=cognito.OAuthFlows(authorization_code_grant=True),
                scopes=[
                    cognito.OAuthScope.OPENID,
                    cognito.OAuthScope.EMAIL,
                    cognito.OAuthScope.PROFILE,
                ],
                callback_urls=[site_url, LOCAL_SITE_URL],
                logout_urls=[site_url, LOCAL_SITE_URL],
            ),
            supported_identity_providers=[cognito.UserPoolClientIdentityProvider.COGNITO],
            id_token_validity=Duration.hours(1),
            access_token_validity=Duration.hours(1),
            refresh_token_validity=Duration.days(90),
            prevent_user_existence_errors=True,
        )

        api = apigw.HttpApi(
            self,
            "Api",
            api_name="playdate",
            default_authorizer=authorizers.HttpJwtAuthorizer(
                "CognitoAuthorizer",
                f"https://cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}",
                jwt_audience=[user_pool_client.user_pool_client_id],
            ),
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=[site_origin, LOCAL_SITE_URL.rstrip("/")],
                allow_methods=[
                    apigw.CorsHttpMethod.GET,
                    apigw.CorsHttpMethod.POST,
                    apigw.CorsHttpMethod.PUT,
                    apigw.CorsHttpMethod.DELETE,
                    apigw.CorsHttpMethod.OPTIONS,
                ],
                allow_headers=["Content-Type", "Authorization"],
                max_age=Duration.hours(1),
            ),
        )
        integration = integrations.HttpLambdaIntegration(
            "RouterIntegration", fn, payload_format_version=apigw.PayloadFormatVersion.VERSION_1_0
        )
        for path, methods in ROUTES:
            api.add_routes(path=path, methods=methods, integration=integration)

        s3deploy.BucketDeployment(
            self,
            "SiteDeployment",
            destination_bucket=site_bucket,
            distribution=distribution,
            sources=[
                s3deploy.Source.asset(str(WEB_DIR), exclude=["config.js"]),
                s3deploy.Source.data(
                    "config.js",
                    f'export const API_URL = "{api.api_endpoint}";\n'
                    f'export const COGNITO_DOMAIN = "{user_pool_domain.base_url()}";\n'
                    f'export const CLIENT_ID = "{user_pool_client.user_pool_client_id}";\n',
                ),
            ],
        )

        CfnOutput(self, "ApiUrl", value=api.api_endpoint)
        CfnOutput(self, "WebsiteUrl", value=site_origin)
        CfnOutput(self, "TableName", value=table.table_name)
        CfnOutput(self, "UserPoolId", value=user_pool.user_pool_id)
        CfnOutput(self, "UserPoolClientId", value=user_pool_client.user_pool_client_id)
        CfnOutput(self, "CognitoDomainUrl", value=user_pool_domain.base_url())
