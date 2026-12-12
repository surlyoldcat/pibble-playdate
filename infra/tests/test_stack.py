import sys

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

from stack import ROUTES, SRC_DIR, PlayDateStack


@pytest.fixture(scope="module")
def template() -> Template:
    return Template.from_stack(PlayDateStack(cdk.App(), "Test"))


def test_table(template: Template) -> None:
    template.has_resource_properties(
        "AWS::DynamoDB::Table",
        {
            "TableName": "playdate",
            "BillingMode": "PAY_PER_REQUEST",
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
    )
    template.has_resource("AWS::DynamoDB::Table", {"DeletionPolicy": "Delete"})


def test_lambda(template: Template) -> None:
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "playdate.router.lambda_handler",
            "Runtime": "python3.13",
            "Environment": {"Variables": Match.object_like({"TABLE_NAME": Match.any_value()})},
        },
    )


def test_routes(template: Template) -> None:
    expected = {f"{m.value} {path}" for path, methods in ROUTES for m in methods}
    assert len(expected) == 12
    routes = template.find_resources("AWS::ApiGatewayV2::Route")
    actual = {r["Properties"]["RouteKey"] for r in routes.values()}
    assert actual == expected


def test_outputs(template: Template) -> None:
    template.has_output("ApiUrl", {})
    template.has_output("TableName", {})


def test_cors(template: Template) -> None:
    template.has_resource_properties(
        "AWS::ApiGatewayV2::Api",
        {
            "CorsConfiguration": {
                "AllowOrigins": [Match.any_value(), "http://localhost:8000"],
                "AllowMethods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                "AllowHeaders": ["Content-Type", "Authorization"],
                "MaxAge": 3600,
            }
        },
    )


def test_site_bucket_is_private(template: Template) -> None:
    template.has_resource(
        "AWS::S3::Bucket",
        {
            "Properties": {
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True,
                },
                "WebsiteConfiguration": Match.absent(),
            },
            "DeletionPolicy": "Delete",
        },
    )
    template.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": "s3:GetObject",
                                "Effect": "Allow",
                                "Principal": {"Service": "cloudfront.amazonaws.com"},
                            }
                        )
                    ]
                )
            }
        },
    )


def test_site_distribution(template: Template) -> None:
    template.resource_count_is("AWS::CloudFront::OriginAccessControl", 1)
    template.has_resource_properties(
        "AWS::CloudFront::Distribution",
        {
            "DistributionConfig": Match.object_like(
                {
                    "DefaultRootObject": "index.html",
                    "DefaultCacheBehavior": Match.object_like(
                        {"ViewerProtocolPolicy": "redirect-to-https"}
                    ),
                }
            )
        },
    )
    template.has_resource_properties(
        "Custom::CDKBucketDeployment", {"DistributionId": Match.any_value()}
    )
    template.has_output("WebsiteUrl", {})


def test_user_pool(template: Template) -> None:
    template.has_resource(
        "AWS::Cognito::UserPool",
        {
            "Properties": Match.object_like(
                {
                    "UserPoolTier": "LITE",
                    "UsernameAttributes": ["email"],
                    "AutoVerifiedAttributes": ["email"],
                    "AdminCreateUserConfig": Match.object_like({"AllowAdminCreateUserOnly": True}),
                }
            ),
            "DeletionPolicy": "Delete",
        },
    )
    template.has_resource_properties("AWS::Cognito::UserPoolDomain", {"Domain": "pibble-playdate"})


def test_user_pool_client(template: Template) -> None:
    template.has_resource_properties(
        "AWS::Cognito::UserPoolClient",
        {
            "GenerateSecret": False,
            "AllowedOAuthFlows": ["code"],
            "AllowedOAuthFlowsUserPoolClient": True,
            "AllowedOAuthScopes": ["openid", "email", "profile"],
            "CallbackURLs": Match.array_with(["http://localhost:8000/"]),
            "SupportedIdentityProviders": ["COGNITO"],
            "RefreshTokenValidity": 129600,
            "TokenValidityUnits": Match.object_like({"RefreshToken": "minutes"}),
        },
    )
    for name in ("UserPoolId", "UserPoolClientId", "CognitoDomainUrl"):
        template.has_output(name, {})


def test_router_can_create_cognito_users(template: Template) -> None:
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "playdate.router.lambda_handler",
            "Environment": {"Variables": {"TABLE_NAME": Match.any_value(), "USER_POOL_ID": Match.any_value()}},
        },
    )
    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [Match.object_like({"Action": "cognito-idp:AdminCreateUser", "Effect": "Allow"})]
                )
            }
        },
    )
    template.has_resource_properties("AWS::Cognito::UserPool", {"LambdaConfig": Match.absent()})


def test_jwt_authorizer_on_all_routes(template: Template) -> None:
    template.has_resource_properties(
        "AWS::ApiGatewayV2::Authorizer",
        {
            "AuthorizerType": "JWT",
            "IdentitySource": ["$request.header.Authorization"],
            "JwtConfiguration": {"Audience": [Match.any_value()], "Issuer": Match.any_value()},
        },
    )
    routes = template.find_resources("AWS::ApiGatewayV2::Route")
    assert routes and all(r["Properties"].get("AuthorizationType") == "JWT" for r in routes.values())


def test_routes_match_lambda_router() -> None:
    sys.path.insert(0, str(SRC_DIR))
    from playdate.router import ROUTES as LAMBDA_ROUTES

    cdk_routes = {(m.value, path) for path, methods in ROUTES for m in methods}
    assert cdk_routes == {(m, path) for m, path, _ in LAMBDA_ROUTES}


def test_invitation_email_links_to_site(template: Template) -> None:
    template.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "AdminCreateUserConfig": Match.object_like(
                {"InviteMessageTemplate": Match.object_like({"EmailSubject": Match.any_value()})}
            )
        },
    )


def test_notifier(template: Template) -> None:
    template.has_resource_properties(
        "AWS::DynamoDB::Table", {"StreamSpecification": {"StreamViewType": "NEW_AND_OLD_IMAGES"}}
    )
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "playdate.notifier.lambda_handler",
            "Environment": {
                "Variables": Match.object_like(
                    {
                        "SMTP_PASSWORD_PARAM": "/playdate/smtp-password",
                        "SKIP_EMAIL_DOMAINS": "example.com",
                        "SITE_URL": Match.any_value(),
                    }
                )
            },
        },
    )
    template.has_resource_properties(
        "AWS::Lambda::EventSourceMapping",
        {
            "StartingPosition": "LATEST",
            "MaximumRetryAttempts": 2,
            "FunctionResponseTypes": ["ReportBatchItemFailures"],
            "FilterCriteria": {
                "Filters": [{"Pattern": '{"dynamodb":{"Keys":{"PK":{"S":[{"prefix":"EVENT#"}]}}}}'}]
            },
        },
    )
    template.has_resource_properties(
        "AWS::IAM::Policy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [Match.object_like({"Action": Match.array_with(["ssm:GetParameter"])})]
                )
            }
        },
    )
