# HashiCorp Vault Configuration for KIP
path "auth/kubernetes/config" {
  capabilities = ["create", "read", "update", "delete"]
}

path "auth/kubernetes/role/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# KoreNet JWT Auth Method
path "auth/jwt/config" {
  capabilities = ["create", "read", "update", "delete"]
}

path "auth/jwt/role/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# PKI Engine for LICK Integration
path "pki/root/generate/internal" {
  capabilities = ["create", "read", "update"]
}

path "pki/intermediate/generate/internal" {
  capabilities = ["create", "read", "update"]
}

path "pki/roles/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "pki/issue/*" {
  capabilities = ["create", "update"]
}

# Database Dynamic Secrets for ULL
path "database/config/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "database/roles/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "database/creds/*" {
  capabilities = ["read"]
}

# KV Secrets Engine for Application Secrets
path "kv/data/korenet/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "kv/data/sentinel/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "kv/data/ull/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "kv/data/lick/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# Transit Engine for Encryption
path "transit/keys/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "transit/encrypt/*" {
  capabilities = ["update"]
}

path "transit/decrypt/*" {
  capabilities = ["update"]
}

# Identity and Groups
path "identity/entity" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "identity/entity/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "identity/group" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "identity/group/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# Audit Backends
path "sys/audit" {
  capabilities = ["read", "list"]
}

path "sys/audit/*" {
  capabilities = ["create", "read", "update", "delete"]
}