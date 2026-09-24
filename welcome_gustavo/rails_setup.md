Rails setup (minimal)

1. Install Ruby and Rails (example using rbenv):
    - rbenv install 3.1.0
    - rbenv global 3.1.0
    - gem install bundler
    - bundle install

2. Set environment variables (example .env):
    - See .env.sample included

3. Run DB migrations (if any):
    - bundle exec rails db:create
    - bundle exec rails db:migrate

4. Start the server (development):
    - bundle exec rails server -p 3000

Notes:
- Store API keys and PFXs securely in production (Key Vault / Secrets Manager).
- PFX is password protected with 'K0re'.
