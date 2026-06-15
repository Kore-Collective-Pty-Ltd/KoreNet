terraform {
  required_version = ">= 1.5.0"
  
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.23"
    }
  }
  
  backend "s3" {
    bucket         = "korenation-terraform-state"
    key            = "production/terraform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    dynamodb_table = "korenation-terraform-locks"
  }
}

provider "aws" {
  region = var.aws_region
  
  default_tags {
    tags = {
      Project     = "KoreNation"
      Environment = "production"
      ManagedBy   = "Terraform"
    }
  }
}

data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" {}

resource "aws_kms_key" "eks" {
  description             = "EKS cluster encryption key"
  deletion_window_in_days = 7
  enable_key_rotation     = true
  
  tags = {
    Name = "korenation-eks-encryption"
  }
}

resource "aws_kms_alias" "eks" {
  name          = "alias/korenation-eks"
  target_key_id = aws_kms_key.eks.key_id
}

resource "aws_iam_role" "cluster_admin" {
  name = "korenation-cluster-admin"
  
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          AWS = data.aws_caller_identity.current.arn
        }
      }
    ]
  })
  
  tags = {
    Name = "korenation-cluster-admin"
  }
}

resource "aws_iam_role_policy_attachment" "cluster_admin" {
  role       = aws_iam_role.cluster_admin.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

module "network" {
  source = "../modules/network"
}

module "eks" {
  source = "../modules/eks"
  
  vpc_id          = module.network.vpc_id
  private_subnets = module.network.private_subnets
  kms_key_arn     = aws_kms_key.eks.arn
  admin_role_arn  = aws_iam_role.cluster_admin.arn
  
  cluster_name    = var.cluster_name
  cluster_version = var.cluster_version
}

resource "aws_s3_bucket" "korebridge_messages" {
  bucket = "korebridge-messages-${data.aws_caller_identity.current.account_id}"
  
  tags = {
    Name      = "korebridge-messages"
    Component = "KoreBridge"
  }
}

resource "aws_s3_bucket_versioning" "korebridge_messages" {
  bucket = aws_s3_bucket.korebridge_messages.id
  
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "korebridge_messages" {
  bucket = aws_s3_bucket.korebridge_messages.id
  
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "korebridge_messages" {
  bucket = aws_s3_bucket.korebridge_messages.id
  
  rule {
    id     = "archive-old-messages"
    status = "Enabled"
    
    transition {
      days          = 90
      storage_class = "GLACIER"
    }
    
    expiration {
      days = 2555  # 7 years
    }
  }
}

resource "aws_s3_bucket" "korenation_data_lake" {
  bucket = "korenation-data-lake-${data.aws_caller_identity.current.account_id}"
  
  tags = {
    Name      = "korenation-data-lake"
    Component = "Livinci"
  }
}

resource "aws_s3_bucket_versioning" "korenation_data_lake" {
  bucket = aws_s3_bucket.korenation_data_lake.id
  
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "korenation_data_lake" {
  bucket = aws_s3_bucket.korenation_data_lake.id
  
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.eks.arn
    }
  }
}

resource "aws_db_subnet_group" "benjii" {
  name       = "benjii-db-subnet-group"
  subnet_ids = module.network.database_subnets
  
  tags = {
    Name      = "benjii-db-subnet-group"
    Component = "Benjii"
  }
}

resource "aws_db_instance" "benjii" {
  identifier     = "benjii-controlplane"
  engine         = "postgres"
  engine_version = "15.4"
  
  instance_class    = "db.r6i.2xlarge"
  allocated_storage = 500
  storage_type      = "gp3"
  storage_encrypted = true
  kms_key_id        = aws_kms_key.eks.arn
  
  db_name  = "benjii"
  username = "benjii_admin"
  password = var.db_password
  
  db_subnet_group_name   = aws_db_subnet_group.benjii.name
  vpc_security_group_ids = [module.network.security_group_ids["database"]]
  
  backup_retention_period = 30
  backup_window          = "03:00-04:00"
  maintenance_window     = "mon:04:00-mon:05:00"
  
  multi_az               = true
  publicly_accessible    = false
  skip_final_snapshot    = false
  final_snapshot_identifier = "benjii-final-snapshot-${formatdate("YYYY-MM-DD-hhmm", timestamp())}"
  
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  
  tags = {
    Name      = "benjii-controlplane"
    Component = "Benjii"
  }
}

output "cluster_endpoint" {
  description = "Endpoint for EKS control plane"
  value       = module.eks.cluster_endpoint
}

output "cluster_id" {
  description = "The ID of the EKS cluster"
  value       = module.eks.cluster_id
}

output "vpc_id" {
  description = "The ID of the VPC"
  value       = module.network.vpc_id
}

output "korebridge_messages_bucket" {
  description = "S3 bucket for KoreBridge messages"
  value       = aws_s3_bucket.korebridge_messages.id
}

output "data_lake_bucket" {
  description = "S3 bucket for AI data lake"
  value       = aws_s3_bucket.korenation_data_lake.id
}

output "benjii_db_endpoint" {
  description = "Endpoint for Benjii database"
  value       = aws_db_instance.benjii.endpoint
  sensitive   = true
}
