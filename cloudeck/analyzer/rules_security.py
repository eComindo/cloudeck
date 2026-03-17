"""Security analysis rules (SEC-001 through SEC-005)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.security import SecureScore, SecurityAssessment, SecurityAlert


def analyze_security(
    scores: list[SecureScore],
    assessments: list[SecurityAssessment],
    alerts: list[SecurityAlert],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for score in scores:
        # SEC-001: Secure score < 50%
        if score.percentage < 50:
            findings.append(Finding(
                instance_id=counter.next("SEC-001"),
                rule_id="SEC-001",
                severity="critical",
                category="security",
                subscription_id=score.subscription_id,
                subscription_name=score.subscription_name,
                resource_id=f"/subscriptions/{score.subscription_id}",
                resource_name=score.subscription_name,
                resource_type="Subscription",
                title="Critical: Secure Score below 50%",
                message=f"Secure Score for '{score.subscription_name}' is {score.percentage:.1f}%.",
                recommendation="Address high-severity Defender for Cloud recommendations immediately.",
                effort="high",
            ))

        # SEC-002: Secure score 50-70%
        elif 50 <= score.percentage < 70:
            findings.append(Finding(
                instance_id=counter.next("SEC-002"),
                rule_id="SEC-002",
                severity="warning",
                category="security",
                subscription_id=score.subscription_id,
                subscription_name=score.subscription_name,
                resource_id=f"/subscriptions/{score.subscription_id}",
                resource_name=score.subscription_name,
                resource_type="Subscription",
                title="Secure Score below 70%",
                message=f"Secure Score for '{score.subscription_name}' is {score.percentage:.1f}%.",
                recommendation="Work through medium-severity Defender for Cloud recommendations.",
                effort="medium",
            ))

    # SEC-003: Active High severity alerts
    high_alerts = [a for a in alerts if a.severity == "High" and a.status == "Active"]
    if high_alerts:
        for alert in high_alerts:
            findings.append(Finding(
                instance_id=counter.next("SEC-003"),
                rule_id="SEC-003",
                severity="critical",
                category="security",
                subscription_id=alert.subscription_id,
                subscription_name=alert.subscription_name,
                resource_id=alert.resource_id,
                resource_name=alert.alert_name,
                resource_type="SecurityAlert",
                title="Active High-severity security alert",
                message=f"High-severity alert '{alert.alert_name}' is active.",
                recommendation="Investigate and remediate this security alert immediately.",
                effort="high",
            ))

    # SEC-004: Active Medium severity alerts
    medium_alerts = [a for a in alerts if a.severity == "Medium" and a.status == "Active"]
    if medium_alerts:
        for alert in medium_alerts:
            findings.append(Finding(
                instance_id=counter.next("SEC-004"),
                rule_id="SEC-004",
                severity="warning",
                category="security",
                subscription_id=alert.subscription_id,
                subscription_name=alert.subscription_name,
                resource_id=alert.resource_id,
                resource_name=alert.alert_name,
                resource_type="SecurityAlert",
                title="Active Medium-severity security alert",
                message=f"Medium-severity alert '{alert.alert_name}' is active.",
                recommendation="Investigate and remediate this security alert.",
                effort="medium",
            ))

    # SEC-005: More than 5 unhealthy Identity assessments
    identity_unhealthy = [
        a for a in assessments
        if a.category == "Identity" and a.status == "Unhealthy"
    ]
    if len(identity_unhealthy) > 5:
        findings.append(Finding(
            instance_id=counter.next("SEC-005"),
            rule_id="SEC-005",
            severity="warning",
            category="security",
            subscription_id=identity_unhealthy[0].subscription_id if identity_unhealthy else "",
            subscription_name=identity_unhealthy[0].subscription_name if identity_unhealthy else "",
            resource_id="",
            resource_name="Identity & Access",
            resource_type="SecurityAssessment",
            title="Excessive unhealthy Identity assessments",
            message=f"{len(identity_unhealthy)} unhealthy Identity/Access assessments found.",
            recommendation="Review and remediate Identity & Access recommendations in Defender for Cloud.",
            effort="medium",
        ))

    return findings
