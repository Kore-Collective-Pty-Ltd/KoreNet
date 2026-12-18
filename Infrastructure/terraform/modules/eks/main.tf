module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 19.0"

  cluster_name    = "korenation-prod"
  cluster_version = "1.28"

  vpc_id     = var.vpc_id
  subnet_ids = var.private_subnets

  cluster_endpoint_public_access  = true
  cluster_endpoint_private_access = true

  cluster_encryption_config = {
    provider_key_arn = var.kms_key_arn
    resources        = ["secrets"]
  }

  cluster_addons = {
    coredns = {
      most_recent = true
    }
    kube-proxy = {
      most_recent = true
    }
    vpc-cni = {
      most_recent = true
    }
    aws-ebs-csi-driver = {
      most_recent = true
    }
  }

  eks_managed_node_groups = {
    korechain_validators = {
      name = "korechain-validators"
      
      instance_types = ["r6i.4xlarge"]  # 16 vCPU, 128 GB RAM
      capacity_type  = "ON_DEMAND"
      
      min_size     = 7
      max_size     = 10
      desired_size = 7
      
      disk_size = 2048  # 2TB for blockchain data
      
      labels = {
        role = "korechain-validator"
        tier = "blockchain"
      }
      
      taints = [
        {
          key    = "dedicated"
          value  = "korechain"
          effect = "NO_SCHEDULE"
        }
      ]
      
      tags = {
        Component = "KoreChain"
      }
    }
    
    application = {
      name = "application"
      
      instance_types = ["m6i.2xlarge"]  # 8 vCPU, 32 GB RAM
      capacity_type  = "ON_DEMAND"
      
      min_size     = 3
      max_size     = 10
      desired_size = 5
      
      disk_size = 200
      
      labels = {
        role = "application"
        tier = "compute"
      }
      
      tags = {
        Component = "Application"
      }
    }
    
    ai_ml = {
      name = "ai-ml"
      
      instance_types = ["p3.2xlarge"]  # 8 vCPU, 61 GB RAM, 1 V100 GPU
      capacity_type  = "ON_DEMAND"
      
      min_size     = 2
      max_size     = 5
      desired_size = 2
      
      disk_size = 500
      
      labels = {
        role = "ai-ml"
        tier = "compute"
        "nvidia.com/gpu" = "true"
      }
      
      taints = [
        {
          key    = "nvidia.com/gpu"
          value  = "true"
          effect = "NO_SCHEDULE"
        }
      ]
      
      tags = {
        Component = "Livinci"
      }
    }
    
    monitoring = {
      name = "monitoring"
      
      instance_types = ["m6i.xlarge"]  # 4 vCPU, 16 GB RAM
      capacity_type  = "ON_DEMAND"
      
      min_size     = 2
      max_size     = 4
      desired_size = 2
      
      disk_size = 500
      
      labels = {
        role = "monitoring"
        tier = "observability"
      }
      
      tags = {
        Component = "Benjii"
      }
    }
  }

  cluster_security_group_additional_rules = {
    ingress_nodes_ephemeral_ports_tcp = {
      description                = "Nodes on ephemeral ports"
      protocol                   = "tcp"
      from_port                  = 1025
      to_port                    = 65535
      type                       = "ingress"
      source_node_security_group = true
    }
  }

  node_security_group_additional_rules = {
    ingress_self_all = {
      description = "Node to node all ports/protocols"
      protocol    = "-1"
      from_port   = 0
      to_port     = 0
      type        = "ingress"
      self        = true
    }
    
    ingress_cluster_all = {
      description                   = "Cluster to node all ports/protocols"
      protocol                      = "-1"
      from_port                     = 0
      to_port                       = 0
      type                          = "ingress"
      source_cluster_security_group = true
    }
    
    egress_all = {
      description      = "Node all egress"
      protocol         = "-1"
      from_port        = 0
      to_port          = 0
      type             = "egress"
      cidr_blocks      = ["0.0.0.0/0"]
      ipv6_cidr_blocks = ["::/0"]
    }
  }

  enable_irsa = true

  manage_aws_auth_configmap = true
  
  aws_auth_roles = [
    {
      rolearn  = var.admin_role_arn
      username = "admin"
      groups   = ["system:masters"]
    }
  ]

  tags = {
    Environment = "production"
    Project     = "KoreNation"
    ManagedBy   = "Terraform"
  }
}

resource "kubernetes_daemonset" "nvidia_device_plugin" {
  depends_on = [module.eks]
  
  metadata {
    name      = "nvidia-device-plugin-daemonset"
    namespace = "kube-system"
  }
  
  spec {
    selector {
      match_labels = {
        name = "nvidia-device-plugin-ds"
      }
    }
    
    template {
      metadata {
        labels = {
          name = "nvidia-device-plugin-ds"
        }
      }
      
      spec {
        node_selector = {
          "nvidia.com/gpu" = "true"
        }
        
        toleration {
          key      = "nvidia.com/gpu"
          operator = "Exists"
          effect   = "NoSchedule"
        }
        
        container {
          name  = "nvidia-device-plugin-ctr"
          image = "nvcr.io/nvidia/k8s-device-plugin:v0.14.0"
          
          security_context {
            allow_privilege_escalation = false
            capabilities {
              drop = ["ALL"]
            }
          }
          
          volume_mount {
            name       = "device-plugin"
            mount_path = "/var/lib/kubelet/device-plugins"
          }
        }
        
        volume {
          name = "device-plugin"
          host_path {
            path = "/var/lib/kubelet/device-plugins"
          }
        }
      }
    }
  }
}

output "cluster_id" {
  description = "The ID of the EKS cluster"
  value       = module.eks.cluster_id
}

output "cluster_endpoint" {
  description = "Endpoint for EKS control plane"
  value       = module.eks.cluster_endpoint
}

output "cluster_security_group_id" {
  description = "Security group ID attached to the EKS cluster"
  value       = module.eks.cluster_security_group_id
}

output "cluster_iam_role_arn" {
  description = "IAM role ARN of the EKS cluster"
  value       = module.eks.cluster_iam_role_arn
}

output "cluster_certificate_authority_data" {
  description = "Base64 encoded certificate data required to communicate with the cluster"
  value       = module.eks.cluster_certificate_authority_data
  sensitive   = true
}

output "oidc_provider_arn" {
  description = "ARN of the OIDC Provider for EKS"
  value       = module.eks.oidc_provider_arn
}
