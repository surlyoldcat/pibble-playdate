from pathlib import Path
from typing import Any

from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from constructs import Construct

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
WEB_DIR = Path(__file__).resolve().parent.parent / "web"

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
    ("/users", [apigw.HttpMethod.GET]),
    ("/users/me", [apigw.HttpMethod.GET]),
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
        )
        table.add_global_secondary_index(
            index_name="GSI1",
            partition_key=dynamodb.Attribute(name="GSI1PK", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="GSI1SK", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        fn = _lambda.Function(
            self,
            "RouterFunction",
            runtime=_lambda.Runtime.PYTHON_3_13,
            handler="playdate.router.lambda_handler",
            code=_lambda.Code.from_asset(str(SRC_DIR), exclude=["**/__pycache__", "*.pyc"]),
            memory_size=256,
            timeout=Duration.seconds(10),
            environment={"TABLE_NAME": table.table_name},
        )
        table.grant_read_write_data(fn)

        api = apigw.HttpApi(
            self,
            "Api",
            api_name="playdate",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[
                    apigw.CorsHttpMethod.GET,
                    apigw.CorsHttpMethod.POST,
                    apigw.CorsHttpMethod.PUT,
                    apigw.CorsHttpMethod.DELETE,
                    apigw.CorsHttpMethod.OPTIONS,
                ],
                allow_headers=["Content-Type", "X-User-Id"],
                max_age=Duration.hours(1),
            ),
        )
        integration = integrations.HttpLambdaIntegration(
            "RouterIntegration", fn, payload_format_version=apigw.PayloadFormatVersion.VERSION_1_0
        )
        for path, methods in ROUTES:
            api.add_routes(path=path, methods=methods, integration=integration)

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
        s3deploy.BucketDeployment(
            self,
            "SiteDeployment",
            destination_bucket=site_bucket,
            distribution=distribution,
            sources=[
                s3deploy.Source.asset(str(WEB_DIR), exclude=["config.js"]),
                s3deploy.Source.data(
                    "config.js", f'export const API_URL = "{api.api_endpoint}";\n'
                ),
            ],
        )

        CfnOutput(self, "ApiUrl", value=api.api_endpoint)
        CfnOutput(self, "WebsiteUrl", value=f"https://{distribution.distribution_domain_name}")
        CfnOutput(self, "TableName", value=table.table_name)
