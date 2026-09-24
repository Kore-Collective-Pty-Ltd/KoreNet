module "korenation_network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
  
  name = "korenation-vpc"
  cidr = "10.0.0.0/16"
  
  azs = ["us-east-1a", "us-east-1b", "us-east-1c"]
  
  public_subnets   = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]  # KoreNet Gateway
  private_subnets  = ["10.0.16.0/20", "10.0.32.0/20", "10.0.48.0/20"] # Application layer
  database_subnets = ["10.0.64.0/21", "10.0.72.0/21", "10.0.80.0/21"] # Data layer
  
  create_database_subnet_group = true
  
  enable_nat_gateway = true
  enable_vpn_gateway = true
  enable_dns_hostnames = true
  enable_dns_support = true
  
  enable_flow_log = true
  create_flow_log_cloudwatch_iam_role = true
  create_flow_log_cloudwatch_log_group = true
  
  tags = {
    Environment = "production"
    Project     = "KoreNation"
    ManagedBy   = "Terraform"
  }
  
  public_subnet_tags = {
    "kubernetes.io/role/elb" = "1"
    Tier = "public"
  }
  
  private_subnet_tags = {
    "kubernetes.io/role/internal-elb" = "1"
    Tier = "private"
  }
  
  database_subnet_tags = {
    Tier = "database"
  }
}

resource "aws_security_group" "koregateway" {
  name        = "koregateway-sg"
  description = "Security group for KoreNet Gateway"
  vpc_id      = module.korenation_network.vpc_id
  
  ingress {
    description = "HTTPS from anywhere"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  ingress {
    description = "HTTP from anywhere"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  egress {
    description = "All outbound traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  tags = {
    Name = "koregateway-sg"
    Environment = "production"
    Project = "KoreNation"
  }
}

resource "aws_security_group" "korechain" {
  name        = "korechain-sg"
  description = "Security group for KoreChain validators"
  vpc_id      = module.korenation_network.vpc_id
  
  ingress {
    description = "P2P from private subnets"
    from_port   = 26656
    to_port     = 26656
    protocol    = "tcp"
    cidr_blocks = module.korenation_network.private_subnets_cidr_blocks
  }
  
  ingress {
    description = "RPC from private subnets"
    from_port   = 26657
    to_port     = 26657
    protocol    = "tcp"
    cidr_blocks = module.korenation_network.private_subnets_cidr_blocks
  }
  
  egress {
    description = "All outbound traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  tags = {
    Name = "korechain-sg"
    Environment = "production"
    Project = "KoreNation"
  }
}

resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application services"
  vpc_id      = module.korenation_network.vpc_id
  
  ingress {
    description = "HTTP from gateway"
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    security_groups = [aws_security_group.koregateway.id]
  }
  
  ingress {
    description = "gRPC from private subnets"
    from_port   = 9090
    to_port     = 9090
    protocol    = "tcp"
    cidr_blocks = module.korenation_network.private_subnets_cidr_blocks
  }
  
  egress {
    description = "All outbound traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  tags = {
    Name = "application-sg"
    Environment = "production"
    Project = "KoreNation"
  }
}

resource "aws_security_group" "database" {
  name        = "database-sg"
  description = "Security group for database services"
  vpc_id      = module.korenation_network.vpc_id
  
  ingress {
    description = "PostgreSQL from application"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    security_groups = [aws_security_group.application.id]
  }
  
  egress {
    description = "All outbound traffic"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  
  tags = {
    Name = "database-sg"
    Environment = "production"
    Project = "KoreNation"
  }
}

output "vpc_id" {
  description = "The ID of the VPC"
  value       = module.korenation_network.vpc_id
}

output "public_subnets" {
  description = "List of IDs of public subnets"
  value       = module.korenation_network.public_subnets
}

output "private_subnets" {
  description = "List of IDs of private subnets"
  value       = module.korenation_network.private_subnets
}

output "database_subnets" {
  description = "List of IDs of database subnets"
  value       = module.korenation_network.database_subnets
}

output "security_group_ids" {
  description = "Map of security group IDs"
  value = {
    koregateway  = aws_security_group.koregateway.id
    korechain    = aws_security_group.korechain.id
    application  = aws_security_group.application.id
    database     = aws_security_group.database.id
  }
}
