// DNS management moved to GoDaddy - all Azure DNS zone configurations removed
// to prevent conflicts with authoritative GoDaddy DNS records

// Note: All korenet.cloud and korenet.vip DNS records are now managed through GoDaddy
// The production Kubernetes ingress controller IP is 4.236.240.87

@description('This file previously contained Azure DNS zone configurations but has been cleared to prevent conflicts with GoDaddy DNS management')
param location string = resourceGroup().location
