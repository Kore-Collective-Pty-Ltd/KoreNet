# Edge Node Variables - Environment-specific overrides

variable "express_route_circuit_ids" {
  description = "ExpressRoute circuit IDs per bank (provided by bank IT teams)"
  type        = map(string)
  default     = {}
}

variable "bank_ip_ranges" {
  description = "Allowed IP ranges per bank for NSG rules"
  type        = map(list(string))
  default = {
    absa          = ["10.200.0.0/16"]
    fnb           = ["10.201.0.0/16"]
    nedbank       = ["10.202.0.0/16"]
    capitec       = ["10.203.0.0/16"]
    standard_bank = ["10.204.0.0/16"]
    investec      = ["10.205.0.0/16"]
  }
}

variable "sarb_reporting_endpoint" {
  description = "SARB regulatory reporting API endpoint"
  type        = string
  default     = "https://reporting.sarb.gov.za/api/v2"
}

variable "popia_data_classification" {
  description = "POPIA data classification level for edge node data"
  type        = string
  default     = "confidential"
  validation {
    condition     = contains(["public", "internal", "confidential", "restricted"], var.popia_data_classification)
    error_message = "Must be one of: public, internal, confidential, restricted."
  }
}

variable "quantum_tunnel_enabled" {
  description = "Enable quantum-resistant tunnel to central cluster"
  type        = bool
  default     = true
}

variable "edge_node_image_tag" {
  description = "Docker image tag for the edge node service"
  type        = string
  default     = "latest"
}
