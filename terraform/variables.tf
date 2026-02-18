variable "aws_region" {
  description = "AWS region for deployment."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Project slug used for resource naming."
  type        = string
  default     = "wallet-anomaly"
}

variable "environment" {
  description = "Environment name (dev/staging/prod)."
  type        = string
  default     = "prod"
}

variable "vpc_cidr" {
  description = "CIDR block for VPC."
  type        = string
  default     = "10.50.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "Two public subnet CIDRs."
  type        = list(string)
  default     = ["10.50.1.0/24", "10.50.2.0/24"]
}

variable "private_subnet_cidrs" {
  description = "Two private subnet CIDRs."
  type        = list(string)
  default     = ["10.50.11.0/24", "10.50.12.0/24"]
}

variable "allowed_cidr_blocks" {
  description = "CIDRs allowed to access public ALB listeners."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "detector_image_tag" {
  description = "Tag for detector image in ECR."
  type        = string
  default     = "latest"
}

variable "detector_command" {
  description = "Container command for detector service."
  type        = list(string)
  default     = ["python", "-m", "app.main", "realtime", "--rule-only"]
}

variable "detector_desired_count" {
  description = "Desired task count for detector service."
  type        = number
  default     = 1
}

variable "detector_cpu" {
  description = "CPU units for detector task."
  type        = number
  default     = 1024
}

variable "detector_memory" {
  description = "Memory (MiB) for detector task."
  type        = number
  default     = 2048
}

variable "neo4j_desired_count" {
  description = "Desired task count for neo4j service."
  type        = number
  default     = 1
}

variable "neo4j_cpu" {
  description = "CPU units for neo4j task."
  type        = number
  default     = 1024
}

variable "neo4j_memory" {
  description = "Memory (MiB) for neo4j task."
  type        = number
  default     = 2048
}

variable "redpanda_desired_count" {
  description = "Desired task count for redpanda service."
  type        = number
  default     = 1
}

variable "redpanda_cpu" {
  description = "CPU units for redpanda task."
  type        = number
  default     = 1024
}

variable "redpanda_memory" {
  description = "Memory (MiB) for redpanda task."
  type        = number
  default     = 2048
}

variable "console_desired_count" {
  description = "Desired task count for redpanda console service."
  type        = number
  default     = 1
}

variable "console_cpu" {
  description = "CPU units for redpanda console task."
  type        = number
  default     = 512
}

variable "console_memory" {
  description = "Memory (MiB) for redpanda console task."
  type        = number
  default     = 1024
}

variable "neo4j_password" {
  description = "Optional Neo4j password. Leave empty to auto-generate."
  type        = string
  default     = ""
  sensitive   = true
}

variable "telegram_bot_token" {
  description = "Telegram bot token for alerting."
  type        = string
  default     = ""
  sensitive   = true
}

variable "telegram_chat_id" {
  description = "Telegram chat id for alerting."
  type        = string
  default     = ""
  sensitive   = true
}

variable "slack_webhook_url" {
  description = "Slack webhook URL for alerting."
  type        = string
  default     = ""
  sensitive   = true
}

variable "alert_threshold" {
  description = "Final alert threshold used by detector."
  type        = number
  default     = 0.7
}

variable "rule_weight" {
  description = "Rule engine weight in final score."
  type        = number
  default     = 0.35
}

variable "model_weight" {
  description = "Model weight in final score."
  type        = number
  default     = 0.65
}

variable "rolling_window_minutes" {
  description = "Rolling window for rule features."
  type        = number
  default     = 30
}
