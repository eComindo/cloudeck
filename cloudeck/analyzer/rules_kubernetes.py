"""Kubernetes (AKS) analysis rules (AKS-001 through AKS-004)."""
from __future__ import annotations

from cloudeck.analyzer.models import Finding, FindingCounter
from cloudeck.parser.kubernetes import KubernetesCluster

# Versions considered outdated / approaching EoL
_OLD_K8S_VERSIONS = {"1.24", "1.25", "1.26", "1.27"}


def analyze_kubernetes(
    clusters: list[KubernetesCluster],
    counter: FindingCounter,
) -> list[Finding]:
    findings: list[Finding] = []

    for cluster in clusters:
        # AKS-001: Outdated Kubernetes version
        if cluster.kubernetes_version:
            minor = ".".join(cluster.kubernetes_version.split(".")[:2])
            if minor in _OLD_K8S_VERSIONS:
                findings.append(Finding(
                    instance_id=counter.next("AKS-001"),
                    rule_id="AKS-001",
                    severity="critical",
                    category="kubernetes",
                    subscription_id=cluster.subscription_id,
                    subscription_name=cluster.subscription_name,
                    resource_id=cluster.id,
                    resource_name=cluster.name,
                    resource_type="KubernetesCluster",
                    title="Outdated Kubernetes version",
                    message=f"Cluster '{cluster.name}' runs Kubernetes {cluster.kubernetes_version} which is out of support.",
                    recommendation="Upgrade to a supported Kubernetes version (see AKS supported release schedule).",
                    effort="high",
                ))

        # AKS-002: RBAC disabled
        if not cluster.rbac_enabled:
            findings.append(Finding(
                instance_id=counter.next("AKS-002"),
                rule_id="AKS-002",
                severity="critical",
                category="kubernetes",
                subscription_id=cluster.subscription_id,
                subscription_name=cluster.subscription_name,
                resource_id=cluster.id,
                resource_name=cluster.name,
                resource_type="KubernetesCluster",
                title="RBAC disabled on AKS cluster",
                message=f"Cluster '{cluster.name}' has Kubernetes RBAC disabled.",
                recommendation="Enable RBAC to enforce least-privilege access within the cluster.",
                effort="high",
            ))

        # AKS-003: No network policy
        if not cluster.network_policy:
            findings.append(Finding(
                instance_id=counter.next("AKS-003"),
                rule_id="AKS-003",
                severity="warning",
                category="kubernetes",
                subscription_id=cluster.subscription_id,
                subscription_name=cluster.subscription_name,
                resource_id=cluster.id,
                resource_name=cluster.name,
                resource_type="KubernetesCluster",
                title="No network policy configured",
                message=f"Cluster '{cluster.name}' has no Kubernetes network policy set.",
                recommendation="Configure a network policy (Azure NPM or Calico) to control pod-to-pod traffic.",
                effort="medium",
            ))

        # AKS-004: Public cluster (API server exposed to internet)
        if not cluster.private_cluster:
            findings.append(Finding(
                instance_id=counter.next("AKS-004"),
                rule_id="AKS-004",
                severity="warning",
                category="kubernetes",
                subscription_id=cluster.subscription_id,
                subscription_name=cluster.subscription_name,
                resource_id=cluster.id,
                resource_name=cluster.name,
                resource_type="KubernetesCluster",
                title="AKS API server is publicly accessible",
                message=f"Cluster '{cluster.name}' has a public API server endpoint.",
                recommendation="Enable Private Cluster or restrict API server access using authorized IP ranges.",
                effort="high",
            ))

    return findings
