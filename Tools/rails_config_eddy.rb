# Rails configuration for eddy@korenet.vip authentication
# Add this to config/initializers/korenet_auth.rb in your Rails application

# User credentials for eddy@korenet.vip
KORENET_EDDY_USER = ENV.fetch('EDDY_EMAIL', 'eddy@korenet.vip')
KORENET_EDDY_PASSWORD = ENV.fetch('EDDY_PASSWORD') { raise 'EDDY_PASSWORD environment variable is required' }
KORENET_EDDY_PASSWORD_HASH = Digest::SHA256.hexdigest(KORENET_EDDY_PASSWORD)

# JWT configuration
KORENET_JWT_SECRET = ENV.fetch('JWT_SECRET', 'KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade')
KORENET_JWT_ISSUER = ENV.fetch('JWT_ISSUER', 'korenet.cloud')
KORENET_JWT_AUDIENCE = ENV.fetch('JWT_AUDIENCE', 'api.korenet.cloud')

# Client certificate configuration
KORENET_EDDY_CLIENT_CERT_PATH = Rails.root.join('certs', 'eddy-korenet-client.crt')
KORENET_EDDY_CLIENT_KEY_PATH = Rails.root.join('certs', 'eddy-korenet-client.key')
KORENET_EDDY_CLIENT_PFX_PATH = Rails.root.join('certs', 'eddy-korenet-client.pfx')
KORENET_EDDY_CLIENT_PFX_PASSWORD = ENV.fetch('EDDY_CERT_PASSWORD') { raise 'EDDY_CERT_PASSWORD environment variable is required' }

# SSL/TLS configuration for KoreNet API
Rails.application.config.middleware.use ActionDispatch::SSL, {
  ssl_options: {
    verify_mode: OpenSSL::SSL::VERIFY_PEER,
    ca_file: KORENET_EDDY_CLIENT_CERT_PATH.to_s,
    client_cert: OpenSSL::X509::Certificate.new(File.read(KORENET_EDDY_CLIENT_CERT_PATH)),
    client_key: OpenSSL::PKey::RSA.new(File.read(KORENET_EDDY_CLIENT_KEY_PATH))
  }
}

# Authentication helper module
module KoreNetAuth
  class << self
    # Authenticate user with password
    def authenticate_user(email, password)
      return false unless email == KORENET_EDDY_USER
      password_hash = Digest::SHA256.hexdigest(password)
      password_hash == KORENET_EDDY_PASSWORD_HASH
    end

    # Generate JWT token for authenticated user
    def generate_jwt_token(email)
      return nil unless email == KORENET_EDDY_USER
      
      payload = {
        iss: KORENET_JWT_ISSUER,
        aud: KORENET_JWT_AUDIENCE,
        exp: Time.now.to_i + 31536000, # 365 days
        iat: Time.now.to_i,
        sub: email,
        name: 'Eddy Developer',
        username: email,
        email: email,
        role: 'developer',
        roles: 'transfers.read,transfers.write,korevault.read,korevault.write,pdf.view,developer.access,rails.access',
        permissions: 'vault:read,vault:update,transfer:execute,transfer:read,blockchain:access,developer:access,rails:full_access,api:read,api:write',
        vault_access: ['read', 'write'],
        blockchain_mode: 'PRODUCTION',
        password_hash: KORENET_EDDY_PASSWORD_HASH,
        auth_method: 'client_cert_or_jwt',
        client_cert_cn: email
      }

      JWT.encode(payload, KORENET_JWT_SECRET, 'HS256')
    end

    # Verify JWT token
    def verify_jwt_token(token)
      begin
        decoded = JWT.decode(token, KORENET_JWT_SECRET, true, { 
          algorithm: 'HS256',
          iss: KORENET_JWT_ISSUER,
          aud: KORENET_JWT_AUDIENCE,
          verify_iss: true,
          verify_aud: true
        })
        decoded[0]
      rescue JWT::DecodeError => e
        Rails.logger.error "JWT verification failed: #{e.message}"
        nil
      end
    end

    # Make authenticated request to KoreNet API
    def api_request(endpoint, method: :get, body: nil, use_cert: true)
      require 'net/http'
      require 'openssl'
      
      uri = URI("https://api.korenet.cloud#{endpoint}")
      http = Net::HTTP.new(uri.host, uri.port)
      http.use_ssl = true
      
      if use_cert
        http.cert = OpenSSL::X509::Certificate.new(File.read(KORENET_EDDY_CLIENT_CERT_PATH))
        http.key = OpenSSL::PKey::RSA.new(File.read(KORENET_EDDY_CLIENT_KEY_PATH))
        http.verify_mode = OpenSSL::SSL::VERIFY_PEER
      end
      
      request = case method
      when :get
        Net::HTTP::Get.new(uri.request_uri)
      when :post
        Net::HTTP::Post.new(uri.request_uri)
      when :put
        Net::HTTP::Put.new(uri.request_uri)
      when :delete
        Net::HTTP::Delete.new(uri.request_uri)
      end
      
      jwt_token = generate_jwt_token(KORENET_EDDY_USER)
      request['Authorization'] = "Bearer #{jwt_token}"
      request['Content-Type'] = 'application/json'
      request['X-KoreNet-Client'] = 'rails/eddy-developer'
      
      request.body = body.to_json if body
      
      response = http.request(request)
      JSON.parse(response.body) rescue response.body
    end
  end
end

# Usage examples:
#
# 1. Authenticate user with password:
#    KoreNetAuth.authenticate_user('eddy@korenet.vip', '<redacted:rotate>')
#
# 2. Generate JWT token:
#    token = KoreNetAuth.generate_jwt_token('eddy@korenet.vip')
#
# 3. Verify JWT token:
#    payload = KoreNetAuth.verify_jwt_token(token)
#
# 4. Make authenticated API request:
#    result = KoreNetAuth.api_request('/api/health')
#    vault_balance = KoreNetAuth.api_request('/api/vault/balance')
#
# 5. Make API request with client certificate:
#    result = KoreNetAuth.api_request('/api/transfer/vault-to-vault', 
#                                      method: :post, 
#                                      body: { fromVaultId: '...', toVaultId: '...', amount: 1000 },
#                                      use_cert: true)
