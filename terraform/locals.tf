locals {
  name_prefix    = "${var.project_name}-${var.environment}"
  namespace_name = "${local.name_prefix}.local"
  azs            = slice(data.aws_availability_zones.available.names, 0, 2)

  neo4j_password_effective = trimspace(var.neo4j_password) != "" ? var.neo4j_password : random_password.neo4j_password[0].result
  neo4j_auth_value         = "neo4j/${local.neo4j_password_effective}"

  redpanda_broker_host = "redpanda.${local.namespace_name}"
  redpanda_broker_port = 9092
  redpanda_broker      = "${local.redpanda_broker_host}:${local.redpanda_broker_port}"
  neo4j_host           = "neo4j.${local.namespace_name}"
  neo4j_bolt_uri       = "bolt://${local.neo4j_host}:7687"

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "random_password" "neo4j_password" {
  count   = trimspace(var.neo4j_password) == "" ? 1 : 0
  length  = 24
  special = false
}
