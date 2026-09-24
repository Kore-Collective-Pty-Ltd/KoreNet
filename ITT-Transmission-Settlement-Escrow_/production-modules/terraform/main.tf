# KoreNet ITT System - Terraform Configuration
# Provisions AWS CloudHSM, KMS, IAM roles, and supporting infrastructure

terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.20"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.10"
    }
  }
  
  backend "s3" {
    bucket = "korenet-terraform-state"
    key    = "itt-system/terraform.tfstate"
    region = "us-east-1"
  }
}

# Data sources
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}
data "aws_availability_zones" "available" {}

# Local values
locals {
  name_prefix = "${var.project_name}-${var.environment}"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
    Owner       = "korenet-ops"
  }
  
  # HSM cluster configuration
  hsm_cluster_name = "${local.name_prefix}-hsm-cluster"
  
  # VPC configuration
  vpc_cidr = "10.0.0.0/16"
  
  # Availability zones for multi-AZ deployment
  azs = slice(data.aws_availability_zones.available.names, 0, 3)
}

# VPC and Networking
module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
  
  name = "${local.name_prefix}-vpc"
  cidr = local.vpc_cidr
  
  azs             = local.azs
  private_subnets = [for k, v in local.azs : cidrsubnet(local.vpc_cidr, 8, k)]
  public_subnets  = [for k, v in local.azs : cidrsubnet(local.vpc_cidr, 8, k + 10)]
  
  enable_nat_gateway = true
  enable_vpn_gateway = false
  enable_dns_hostnames = true
  enable_dns_support = true
  
  # CloudHSM requires specific subnet configuration
  enable_dhcp_options = true
  dhcp_options_domain_name = "korenet.internal"
  
  tags = local.common_tags
}

# Security Groups
resource "aws_security_group" "hsm_cluster" {
  name_prefix = "${local.name_prefix}-hsm-cluster-"
  vpc_id      = module.vpc.vpc_id
  
  # HSM cluster communication
  ingress {
    from_port   = 2223
    to_port     = 2223
    protocol    = "tcp"
    cidr_blocks = [local.vpc_cidr]
    description = "HSM cluster communication"
  }
  
  # HSM client communication
  ingress {
    from_port   = 2224
    to_port     = 2224
    protocol    = "tcp"
    cidr_blocks = [local.vpc_cidr]
    description = "HSM client communication"
  }
  
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
    description = "All outbound traffic"
  }
  
  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-hsm-cluster-sg"
  })
}

resource "aws_security_group" "signing_gateway" {
  name_prefix = "${local.name_prefix}-signing-gateway-"
  vpc_id      = module.vpc.vpc_id
  
  # HTTPS for API
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [local.vpc_cidr]
    description = "HTTPS API access"
  }
  
  # HTTP for health checks
  ingress {
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = [local.vpc_cidr]
    description = "HTTP health checks"
  }
  
  # Metrics endpoint
  ingress {
    from_port   = 9090
    to_port     = 9090
    protocol    = "tcp"
    cidr_blocks = [local.vpc_cidr]
    description = "Prometheus metrics"
  }
  
  # HSM access
  egress {
    from_port       = 2223
    to_port         = 2224
    protocol        = "tcp"
    security_groups = [aws_security_group.hsm_cluster.id]
    description     = "HSM cluster access"
  }
  
  # Internet access for package updates
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "HTTPS for package updates"
  }
  
  # DNS
  egress {
    from_port   = 53
    to_port     = 53
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "DNS"
  }
  
  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-signing-gateway-sg"
  })
}

# CloudHSM Cluster
resource "aws_cloudhsm_v2_cluster" "main" {
  hsm_type   = var.hsm_type
  subnet_ids = module.vpc.private_subnets
  
  tags = merge(local.common_tags, {
    Name = local.hsm_cluster_name
  })
}

# CloudHSM HSMs
resource "aws_cloudhsm_v2_hsm" "main" {
  count      = var.hsm_count
  cluster_id = aws_cloudhsm_v2_cluster.main.cluster_id
  subnet_id  = module.vpc.private_subnets[count.index % length(module.vpc.private_subnets)]
  
  availability_zone = local.azs[count.index % length(local.azs)]
}

# KMS Key for HSM cluster encryption
resource "aws_kms_key" "hsm_cluster" {
  description             = "KMS key for CloudHSM cluster encryption"
  deletion_window_in_days = 7
  
  tags = merge(local.common_tags, {
    Name = "${local.name_prefix}-hsm-cluster-kms"
  })
}

resource "aws_kms_alias" "hsm_cluster" {
  name          = "alias/${local.name_prefix}-hsm-cluster"
  target_key_id = aws_kms_key.hsm_cluster.key_id
}

# IAM Roles and Policies
resource "aws_iam_role" "signing_gateway" {
  name = "${local.name_prefix}-signing-gateway-role"
  
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
      }
    ]
  })
  
  tags = local.common_tags
}

resource "aws_iam_policy" "signing_gateway_hsm" {
  name = "${local.name_prefix}-signing-gateway-hsm-policy"
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "cloudhsm:DescribeClusters",
          "cloudhsm:DescribeBackups",
          "cloudhsm:ListTags"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "kms:Decrypt",
          "kms:DescribeKey"
        ]
        Resource = aws_kms_key.hsm_cluster.arn
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
          "logs:DescribeLogStreams"
        ]
        Resource = "arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:log-group:/aws/ec2/${local.name_prefix}-signing-gateway*"
      }
    ]
  })
  
  tags = local.common_tags
}

resource "aws_iam_role_policy_attachment" "signing_gateway_hsm" {
  role       = aws_iam_role.signing_gateway.name
  policy_arn = aws_iam_policy.signing_gateway_hsm.arn
}

resource "aws_iam_role_policy_attachment" "signing_gateway_ssm" {
  role       = aws_iam_role.signing_gateway.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "signing_gateway" {
  name = "${local.name_prefix}-signing-gateway-profile"
  role = aws_iam_role.signing_gateway.name
  
  tags = local.common_tags
}

# EKS Cluster for Kubernetes deployment
module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 19.0"
  
  cluster_name    = "${local.name_prefix}-eks"
  cluster_version = var.kubernetes_version
  
  vpc_id                         = module.vpc.vpc_id
  subnet_ids                     = module.vpc.private_subnets
  cluster_endpoint_public_access = false
  cluster_endpoint_private_access = true
  
  # EKS Managed Node Groups
  eks_managed_node_groups = {
    signing_gateway = {
      name = "${local.name_prefix}-signing-gateway-nodes"
      
      instance_types = ["t3.medium"]
      capacity_type  = "ON_DEMAND"
      
      min_size     = 2
      max_size     = 10
      desired_size = 2
      
      # Use the latest EKS optimized AMI
      ami_type = "AL2_x86_64"
      
      # Enable detailed monitoring
      enable_monitoring = true
      
      # Security group rules
      vpc_security_group_ids = [aws_security_group.signing_gateway.id]
      
      # IAM role for node group
      iam_role_additional_policies = {
        CloudHSMFullAccess = "arn:aws:iam::aws:policy/CloudHSMFullAccess"
        CloudWatchAgentServerPolicy = "arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy"
      }
      
      tags = local.common_tags
    }
  }
  
  # aws-auth configmap
  manage_aws_auth_configmap = true
  
  aws_auth_roles = [
    {
      rolearn  = aws_iam_role.signing_gateway.arn
      username = "signing-gateway"
      groups   = ["system:masters"]
    }
  ]
  
  tags = local.common_tags
}

# CloudWatch Log Groups
resource "aws_cloudwatch_log_group" "signing_gateway" {
  name              = "/aws/eks/${local.name_prefix}-eks/signing-gateway"
  retention_in_days = 30
  
  tags = local.common_tags
}

# S3 Bucket for audit logs
resource "aws_s3_bucket" "audit_logs" {
  bucket = "${local.name_prefix}-audit-logs-${random_string.bucket_suffix.result}"
  
  tags = local.common_tags
}

resource "random_string" "bucket_suffix" {
  length  = 8
  special = false
  upper   = false
}

resource "aws_s3_bucket_versioning" "audit_logs" {
  bucket = aws_s3_bucket.audit_logs.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "audit_logs" {
  bucket = aws_s3_bucket.audit_logs.id
  
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.hsm_cluster.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "audit_logs" {
  bucket = aws_s3_bucket.audit_logs.id
  
  rule {
    id     = "audit_logs_lifecycle"
    status = "Enabled"
    
    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }
    
    transition {
      days          = 90
      storage_class = "GLACIER"
    }
    
    expiration {
      days = 2555 # 7 years
    }
  }
}

# IAM policy for S3 audit logs access
resource "aws_iam_policy" "s3_audit_logs" {
  name = "${local.name_prefix}-s3-audit-logs-policy"
  
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:DeleteObject"
        ]
        Resource = "${aws_s3_bucket.audit_logs.arn}/*"
      },
      {
        Effect = "Allow"
        Action = [
          "s3:ListBucket"
        ]
        Resource = aws_s3_bucket.audit_logs.arn
      }
    ]
  })
  
  tags = local.common_tags
}

resource "aws_iam_role_policy_attachment" "signing_gateway_s3_audit_logs" {
  role       = aws_iam_role.signing_gateway.name
  policy_arn = aws_iam_policy.s3_audit_logs.arn
}

# Route53 Private Hosted Zone for internal DNS
resource "aws_route53_zone" "internal" {
  name = "korenet.internal"
  
  vpc {
    vpc_id = module.vpc.vpc_id
  }
  
  tags = local.common_tags
}

resource "aws_route53_record" "signing_gateway" {
  zone_id = aws_route53_zone.internal.zone_id
  name    = "signing-gw.korenet.internal"
  type    = "CNAME"
  ttl     = 300
  records = [module.eks.cluster_endpoint]
}

# Outputs
output "hsm_cluster_id" {
  description = "CloudHSM cluster ID"
  value       = aws_cloudhsm_v2_cluster.main.cluster_id
}

output "hsm_cluster_state" {
  description = "CloudHSM cluster state"
  value       = aws_cloudhsm_v2_cluster.main.cluster_state
}

output "hsm_cluster_security_group_id" {
  description = "CloudHSM cluster security group ID"
  value       = aws_security_group.hsm_cluster.id
}

output "eks_cluster_id" {
  description = "EKS cluster ID"
  value       = module.eks.cluster_id
}

output "eks_cluster_endpoint" {
  description = "EKS cluster endpoint"
  value       = module.eks.cluster_endpoint
}

output "eks_cluster_security_group_id" {
  description = "EKS cluster security group ID"
  value       = module.eks.cluster_security_group_id
}

output "vpc_id" {
  description = "VPC ID"
  value       = module.vpc.vpc_id
}

output "private_subnets" {
  description = "Private subnet IDs"
  value       = module.vpc.private_subnets
}

output "audit_logs_bucket" {
  description = "S3 bucket for audit logs"
  value       = aws_s3_bucket.audit_logs.bucket
}

output "kms_key_id" {
  description = "KMS key ID for HSM cluster encryption"
  value       = aws_kms_key.hsm_cluster.key_id
}

output "signing_gateway_role_arn" {
  description = "IAM role ARN for signing gateway"
  value       = aws_iam_role.signing_gateway.arn
}
