"""
OmniStylistStack — Complete AWS infrastructure for the Omni-Stylist application.

Provisions:
  - VPC (2 AZs, 1 NAT gateway)
  - S3 bucket for product images (Glacier lifecycle)
  - CloudFront distribution (CDN over S3)
  - Amazon OpenSearch domain (t3.small, k-NN enabled, in VPC)
  - ElastiCache Redis cluster (cache.t3.micro)
  - Lambda functions: Intent Extractor, Search Handler, Inventory Checker
  - API Gateway REST API with throttling
  - IAM roles with least-privilege policies
  - CloudWatch dashboard + alarms
  - Stack outputs for all key endpoints
"""
from __future__ import annotations

import os

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
)
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_elasticache as elasticache
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_opensearchservice as opensearch
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_secretsmanager as secretsmanager
from aws_cdk import aws_sns as sns
from constructs import Construct


class OmniStylistStack(Stack):
    # Directory containing the lambda/ folder (i.e. infrastructure/)
    _INFRA_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ── VPC ───────────────────────────────────────────────────────────────
        vpc = ec2.Vpc(
            self,
            "OmniStylistVPC",
            max_azs=2,
            nat_gateways=1,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24,
                ),
            ],
        )

        # ── Security Groups ───────────────────────────────────────────────────
        lambda_sg = ec2.SecurityGroup(
            self,
            "LambdaSG",
            vpc=vpc,
            description="Security group for Lambda functions",
            allow_all_outbound=True,
        )

        opensearch_sg = ec2.SecurityGroup(
            self,
            "OpenSearchSG",
            vpc=vpc,
            description="Security group for OpenSearch domain",
            allow_all_outbound=False,
        )
        opensearch_sg.add_ingress_rule(
            peer=lambda_sg,
            connection=ec2.Port.tcp(443),
            description="Allow HTTPS from Lambda",
        )

        redis_sg = ec2.SecurityGroup(
            self,
            "RedisSG",
            vpc=vpc,
            description="Security group for ElastiCache Redis",
            allow_all_outbound=False,
        )
        redis_sg.add_ingress_rule(
            peer=lambda_sg,
            connection=ec2.Port.tcp(6379),
            description="Allow Redis from Lambda",
        )

        # ── S3 Bucket — Product Images ────────────────────────────────────────
        image_bucket = s3.Bucket(
            self,
            "ProductImagesBucket",
            bucket_name=None,  # Let CDK generate a unique name
            versioned=False,
            public_read_access=False,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.RETAIN,
            encryption=s3.BucketEncryption.S3_MANAGED,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="GlacierOldImages",
                    enabled=True,
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(90),
                        )
                    ],
                ),
                s3.LifecycleRule(
                    id="DeleteOldLogs",
                    enabled=True,
                    prefix="logs/",
                    expiration=Duration.days(365),
                ),
            ],
        )

        # ── CloudFront Distribution ───────────────────────────────────────────
        distribution = cloudfront.Distribution(
            self,
            "ImageCDN",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(image_bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
                compress=True,
            ),
            comment="Omni-Stylist product image CDN",
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
        )

        # ── Amazon OpenSearch Domain ──────────────────────────────────────────
        private_subnets = vpc.select_subnets(
            subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
        )

        opensearch_domain = opensearch.Domain(
            self,
            "ProductVectorDB",
            domain_name="omni-stylist-products",
            version=opensearch.EngineVersion.OPENSEARCH_2_11,
            capacity=opensearch.CapacityConfig(
                data_node_instance_type="t3.small.search",
                data_nodes=1,
            ),
            ebs=opensearch.EbsOptions(
                enabled=True,
                volume_size=20,
                volume_type=ec2.EbsDeviceVolumeType.GP3,
            ),
            vpc=vpc,
            vpc_subnets=[
                ec2.SubnetSelection(subnets=[private_subnets.subnets[0]])
            ],
            security_groups=[opensearch_sg],
            zone_awareness=opensearch.ZoneAwarenessConfig(enabled=False),
            enforce_https=True,
            node_to_node_encryption=True,
            encryption_at_rest=opensearch.EncryptionAtRestOptions(enabled=True),
            removal_policy=RemovalPolicy.DESTROY,
            fine_grained_access_control=opensearch.AdvancedSecurityOptions(
                master_user_name="omni-admin",
            ),
        )

        # ── ElastiCache Redis ─────────────────────────────────────────────────
        redis_subnet_group = elasticache.CfnSubnetGroup(
            self,
            "RedisSubnetGroup",
            description="Subnet group for Omni-Stylist Redis",
            subnet_ids=[s.subnet_id for s in private_subnets.subnets[:2]],
            cache_subnet_group_name="omni-stylist-redis-subnets",
        )

        redis_cluster = elasticache.CfnCacheCluster(
            self,
            "SearchCache",
            cache_node_type="cache.t3.micro",
            engine="redis",
            engine_version="7.0",
            num_cache_nodes=1,
            vpc_security_group_ids=[redis_sg.security_group_id],
            cache_subnet_group_name=redis_subnet_group.cache_subnet_group_name,
            auto_minor_version_upgrade=True,
        )
        redis_cluster.add_dependency(redis_subnet_group)

        # ── Secrets Manager ───────────────────────────────────────────────────
        opensearch_secret = secretsmanager.Secret(
            self,
            "OpenSearchSecret",
            secret_name="omni-stylist/opensearch-credentials",
            description="OpenSearch admin credentials for Omni-Stylist",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template='{"username": "omni-admin"}',
                generate_string_key="password",
                exclude_punctuation=True,
            ),
        )

        openai_secret = secretsmanager.Secret(
            self,
            "OpenAISecret",
            secret_name="omni-stylist/openai-api-key",
            description="OpenAI API key (fallback LLM for Omni-Stylist)",
        )

        # ── IAM Role for Lambda ───────────────────────────────────────────────
        lambda_role = iam.Role(
            self,
            "LambdaExecutionRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),  # type: ignore[arg-type]
            description="Execution role for Omni-Stylist Lambda functions",
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaVPCAccessExecutionRole"
                ),
            ],
        )

        # Bedrock: invoke models
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                sid="BedrockInvoke",
                effect=iam.Effect.ALLOW,
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=[
                    f"arn:aws:bedrock:{self.region}::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0",
                    f"arn:aws:bedrock:{self.region}::foundation-model/amazon.titan-embed-text-v2:0",
                ],
            )
        )

        # S3: read product images
        image_bucket.grant_read(lambda_role)

        # OpenSearch: read/write
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                sid="OpenSearchAccess",
                effect=iam.Effect.ALLOW,
                actions=["es:ESHttp*"],
                resources=[f"{opensearch_domain.domain_arn}/*"],
            )
        )

        # Secrets: read
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                sid="SecretsRead",
                effect=iam.Effect.ALLOW,
                actions=["secretsmanager:GetSecretValue"],
                resources=[
                    opensearch_secret.secret_arn,
                    openai_secret.secret_arn,
                ],
            )
        )

        # CloudWatch: put metrics
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                sid="CloudWatchMetrics",
                effect=iam.Effect.ALLOW,
                actions=["cloudwatch:PutMetricData"],
                resources=["*"],
            )
        )

        # Shared Lambda environment variables
        shared_env = {
            "OPENSEARCH_ENDPOINT": opensearch_domain.domain_endpoint,
            "OPENSEARCH_SECRET_ARN": opensearch_secret.secret_arn,
            "BEDROCK_MODEL_ID": "anthropic.claude-3-sonnet-20240229-v1:0",
            "BEDROCK_EMBEDDING_MODEL_ID": "amazon.titan-embed-text-v2:0",
            "S3_BUCKET": image_bucket.bucket_name,
            "CLOUDFRONT_DOMAIN": distribution.distribution_domain_name,
            "AWS_REGION_NAME": self.region,
        }

        # ── Lambda: Intent Extraction ─────────────────────────────────────────
        intent_lambda = lambda_.Function(
            self,
            "IntentExtractor",
            function_name="omni-stylist-intent-extractor",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="intent.handler",
            code=lambda_.Code.from_asset(os.path.join(self._INFRA_DIR, "lambda", "intent")),
            memory_size=512,
            timeout=Duration.seconds(30),
            role=lambda_role,  # type: ignore[arg-type]
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            security_groups=[lambda_sg],
            environment={
                **shared_env,
                "LLM_PROVIDER": "bedrock",
                "EMBEDDING_PROVIDER": "bedrock",
            },
            description="Extracts structured shopping intent from natural language queries",
        )

        # ── Lambda: Search Handler ────────────────────────────────────────────
        search_lambda = lambda_.Function(
            self,
            "SearchHandler",
            function_name="omni-stylist-search-handler",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="search.handler",
            code=lambda_.Code.from_asset(os.path.join(self._INFRA_DIR, "lambda", "search")),
            memory_size=1024,
            timeout=Duration.seconds(60),
            role=lambda_role,  # type: ignore[arg-type]
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            security_groups=[lambda_sg],
            environment={
                **shared_env,
                "LLM_PROVIDER": "bedrock",
                "EMBEDDING_PROVIDER": "bedrock",
                "RESULT_LIMIT": "20",
            },
            description="Runs hybrid vector search and LangGraph agent workflow",
        )

        # ── Lambda: Inventory Checker ─────────────────────────────────────────
        inventory_lambda = lambda_.Function(
            self,
            "InventoryChecker",
            function_name="omni-stylist-inventory-checker",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="inventory.handler",
            code=lambda_.Code.from_asset(os.path.join(self._INFRA_DIR, "lambda", "inventory")),
            memory_size=256,
            timeout=Duration.seconds(10),
            role=lambda_role,  # type: ignore[arg-type]
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            security_groups=[lambda_sg],
            environment={
                **shared_env,
            },
            description="Checks real-time inventory levels for product recommendations",
        )

        # ── API Gateway ───────────────────────────────────────────────────────
        api = apigw.RestApi(
            self,
            "OmniStylistAPI",
            rest_api_name="Omni-Stylist API",
            description="AI Shopping Concierge REST API — Hack2Skill AWS Hackathon",
            deploy_options=apigw.StageOptions(
                stage_name="v1",
                throttling_rate_limit=1000,
                throttling_burst_limit=2000,
                metrics_enabled=True,
                logging_level=apigw.MethodLoggingLevel.INFO,
                data_trace_enabled=False,
            ),
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,
                allow_methods=apigw.Cors.ALL_METHODS,
                allow_headers=["Content-Type", "X-Api-Key"],
            ),
        )

        # POST /search
        search_resource = api.root.add_resource("search")
        search_resource.add_method(
            "POST",
            apigw.LambdaIntegration(
                search_lambda,  # type: ignore[arg-type]
                request_templates={"application/json": '{"statusCode": "200"}'},
                timeout=Duration.seconds(29),
            ),
            api_key_required=True,
        )

        # POST /chat
        chat_resource = api.root.add_resource("chat")
        chat_resource.add_method(
            "POST",
            apigw.LambdaIntegration(
                search_lambda,  # type: ignore[arg-type]
                timeout=Duration.seconds(29),
            ),
            api_key_required=True,
        )

        # POST /inventory/check
        inventory_resource = api.root.add_resource("inventory")
        inventory_check = inventory_resource.add_resource("check")
        inventory_check.add_method(
            "POST",
            apigw.LambdaIntegration(
                inventory_lambda,  # type: ignore[arg-type]
                timeout=Duration.seconds(9),
            ),
            api_key_required=True,
        )

        # API key and usage plan
        api_key = api.add_api_key("OmniStylistAPIKey", api_key_name="omni-stylist-key")
        usage_plan = api.add_usage_plan(
            "OmniStylistUsagePlan",
            name="Omni-Stylist Usage Plan",
            throttle=apigw.ThrottleSettings(rate_limit=1000, burst_limit=2000),
        )
        usage_plan.add_api_key(api_key)
        usage_plan.add_api_stage(
            stage=api.deployment_stage,
        )

        # ── CloudWatch Dashboard ──────────────────────────────────────────────
        dashboard = cloudwatch.Dashboard(
            self,
            "OmniStylistDashboard",
            dashboard_name="OmniStylist-Metrics",
        )

        # API latency metric
        api_latency = cloudwatch.Metric(
            namespace="AWS/ApiGateway",
            metric_name="Latency",
            dimensions_map={"ApiName": "Omni-Stylist API"},
            period=Duration.minutes(1),
        )
        api_error_rate = cloudwatch.Metric(
            namespace="AWS/ApiGateway",
            metric_name="5XXError",
            dimensions_map={"ApiName": "Omni-Stylist API"},
            period=Duration.minutes(1),
        )
        api_request_count = cloudwatch.Metric(
            namespace="AWS/ApiGateway",
            metric_name="Count",
            dimensions_map={"ApiName": "Omni-Stylist API"},
            period=Duration.minutes(1),
        )

        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API Latency (P50 / P95)",
                left=[
                    api_latency.with_(statistic="p50"),
                    api_latency.with_(statistic="p95"),
                ],
                width=12,
            ),
            cloudwatch.GraphWidget(
                title="API 5XX Error Rate",
                left=[api_error_rate],
                width=6,
            ),
            cloudwatch.SingleValueWidget(
                title="Requests / Minute",
                metrics=[api_request_count],
                width=6,
            ),
            cloudwatch.GraphWidget(
                title="Lambda Duration — Intent Extractor",
                left=[
                    cloudwatch.Metric(
                        namespace="AWS/Lambda",
                        metric_name="Duration",
                        dimensions_map={"FunctionName": "omni-stylist-intent-extractor"},
                        period=Duration.minutes(1),
                    )
                ],
                width=12,
            ),
        )

        # ── CloudWatch Alarms ─────────────────────────────────────────────────
        alarm_topic = sns.Topic(
            self,
            "AlarmTopic",
            topic_name="omni-stylist-alarms",
            display_name="Omni-Stylist Alarms",
        )

        # High latency alarm: P95 > 3 seconds
        cloudwatch.Alarm(
            self,
            "HighLatencyAlarm",
            metric=api_latency.with_(statistic="p95"),
            threshold=3000,
            evaluation_periods=2,
            datapoints_to_alarm=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_name="omni-stylist-high-latency",
            alarm_description="API P95 latency exceeded 3 seconds",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        ).add_alarm_action(cw_actions.SnsAction(alarm_topic))  # type: ignore[arg-type]

        # High error rate: 5XX > 1%
        cloudwatch.Alarm(
            self,
            "ErrorRateAlarm",
            metric=api_error_rate,
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            alarm_name="omni-stylist-error-rate",
            alarm_description="API 5XX error rate exceeded threshold",
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        ).add_alarm_action(cw_actions.SnsAction(alarm_topic))  # type: ignore[arg-type]

        # ── Stack Outputs ─────────────────────────────────────────────────────
        CfnOutput(
            self,
            "APIGatewayURL",
            value=api.url,
            description="API Gateway base URL",
            export_name="OmniStylistAPIURL",
        )
        CfnOutput(
            self,
            "CloudFrontDomain",
            value=f"https://{distribution.distribution_domain_name}",
            description="CloudFront CDN URL for product images",
            export_name="OmniStylistCDNURL",
        )
        CfnOutput(
            self,
            "OpenSearchEndpoint",
            value=opensearch_domain.domain_endpoint,
            description="Amazon OpenSearch Service endpoint",
            export_name="OmniStylistOpenSearchEndpoint",
        )
        CfnOutput(
            self,
            "ImageBucketName",
            value=image_bucket.bucket_name,
            description="S3 bucket name for product images",
            export_name="OmniStylistImageBucket",
        )
        CfnOutput(
            self,
            "RedisEndpoint",
            value=redis_cluster.attr_redis_endpoint_address,
            description="ElastiCache Redis endpoint",
            export_name="OmniStylistRedisEndpoint",
        )
        CfnOutput(
            self,
            "CloudWatchDashboard",
            value=f"https://{self.region}.console.aws.amazon.com/cloudwatch/home"
                  f"?region={self.region}#dashboards:name=OmniStylist-Metrics",
            description="CloudWatch dashboard URL",
        )
