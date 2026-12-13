resource "helm_release" "kube_prometheus_stack" {
  name             = "kube-prometheus-stack"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  namespace        = var.monitoring_namespace
  create_namespace = true
  timeout          = 600

  values = [
    file("${path.module}/helm-values/prometheus-values.yaml")
  ]

  set_sensitive {
    name  = "grafana.adminPassword"
    value = var.grafana_admin_password
  }
}

resource "helm_release" "loki" {
  name             = "loki"
  repository       = "https://grafana.github.io/helm-charts"
  chart            = "loki"
  namespace        = var.monitoring_namespace
  create_namespace = true
  timeout          = 600

  values = [
    file("${path.module}/helm-values/loki-values.yaml")
  ]
}

resource "helm_release" "tempo" {
  name             = "tempo"
  repository       = "https://grafana.github.io/helm-charts"
  chart            = "tempo"
  namespace        = var.monitoring_namespace
  create_namespace = true
  timeout          = 600

  values = [
    file("${path.module}/helm-values/tempo-values.yaml")
  ]
}

resource "helm_release" "fluent_bit" {
  name             = "fluent-bit"
  repository       = "https://fluent.github.io/helm-charts"
  chart            = "fluent-bit"
  namespace        = var.monitoring_namespace
  create_namespace = true
  timeout          = 300

  values = [
    file("${path.module}/helm-values/fluentbit-values.yaml")
  ]

  depends_on = [helm_release.loki]
}
