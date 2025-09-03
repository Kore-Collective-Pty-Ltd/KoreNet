// DNS management moved to GoDaddy - all Azure DNS zone configurations removed
// to prevent conflicts with authoritative GoDaddy DNS records

// Note: All korenet.cloud and korenet.vip DNS records are now managed through GoDaddy
// The production Kubernetes ingress controller IP is 4.236.240.87
// All korenet.cloud A records in GoDaddy must point to this IP
// Documentation previously showed 4.156.27.147 but this was outdated - now corrected to 4.236.240.87
// See DNS-CONFIGURATION.md for complete setup instructions

@description('This file previously contained Azure DNS zone configurations but has been cleared to prevent conflicts with GoDaddy DNS management')
param location string = resourceGroup().location
