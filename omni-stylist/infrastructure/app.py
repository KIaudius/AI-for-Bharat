#!/usr/bin/env python3
"""CDK app entry point for Omni-Stylist infrastructure."""
from __future__ import annotations

import aws_cdk as cdk

from stacks.omni_stylist_stack import OmniStylistStack

app = cdk.App()

OmniStylistStack(
    app,
    "OmniStylistStack",
    description="Omni-Stylist AI Shopping Concierge — Hack2Skill AWS Hackathon",
    env=cdk.Environment(
        account=app.node.try_get_context("account"),
        region=app.node.try_get_context("region") or "us-east-1",
    ),
    tags={
        "Project": "omni-stylist",
        "Environment": "hackathon",
        "ManagedBy": "cdk",
    },
)

app.synth()
