[HttpGet("payment/cross-integration/status")]
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
