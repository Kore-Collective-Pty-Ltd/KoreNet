const dns = require('dns').promises;
const { URL } = require('url');

/**
 * HTTP 400 Repair Middleware
 * Detects and corrects common client-side errors.
 */
const http400Repair = async (req, res, next) => {
  const repairLog = {
    originalUrl: req.originalUrl,
    repairsApplied: [],
    rootCauses: [],
    correctedRequest: {}
  };

  // 1. VALIDATE & NORMALIZE URL
  try {
    const url = new URL(req.originalUrl, `http://${req.headers.host}`);
    // Normalize path and encode unsafe characters
    const normalizedPath = encodeURI(decodeURIComponent(url.pathname));
    if (normalizedPath !== url.pathname) {
      repairLog.repairsApplied.push('URL_ENCODING');
      repairLog.rootCauses.push('Invalid URL encoding');
      url.pathname = normalizedPath;
      req.url = normalizedPath + url.search; // Update Express request object
    }
    repairLog.correctedRequest.url = url.toString();
  } catch (urlError) {
    repairLog.rootCauses.push('Malformed request syntax');
    return res.status(400).json({
      error: 'Invalid URL',
      repair_attempted: true,
      guidance: 'Request could not be automatically repaired. Please check the URL format.'
    });
  }

  // 2. SANITIZE HEADERS
  const invalidHeaders = [];
  const headerSizeLimit = 8192; // 8KB per header typical limit
  
  for (const [key, value] of Object.entries(req.headers)) {
    // Check for oversized headers
    if (value && value.length > headerSizeLimit) {
      invalidHeaders.push(key);
      delete req.headers[key];
      repairLog.rootCauses.push('Invalid or oversized headers');
    }
  }
  
  if (invalidHeaders.length > 0) {
    repairLog.repairsApplied.push('HEADER_SANITIZATION');
    repairLog.correctedRequest.removedHeaders = invalidHeaders;
  }
  
  // Enforce required Content-Type for JSON bodies
  if (req.body && Object.keys(req.body).length > 0) {
    if (!req.headers['content-type'] || !req.headers['content-type'].includes('application/json')) {
      req.headers['content-type'] = 'application/json';
      repairLog.repairsApplied.push('CONTENT_TYPE_ENFORCED');
    }
  }

  // 3. PAYLOAD SIZE VALIDATION & CHUNKING
  const payloadLimit = '10MB';
  const maxBytes = 10 * 1024 * 1024; // 10MB in bytes
  
  if (req.headers['content-length'] && parseInt(req.headers['content-length']) > maxBytes) {
    // For this example, we reject overly large payloads with guidance
    repairLog.rootCauses.push('Payload exceeds size limit');
    repairLog.correctedRequest.max_size = payloadLimit;
    repairLog.correctedRequest.chunking_recommended = true;
    
    // In production, you would implement chunking logic here
    // or return a 413 with instructions
  }

  // 4. COOKIE VALIDATION
  if (req.headers.cookie) {
    try {
      // Simple cookie format validation
      const cookies = req.headers.cookie.split(';');
      const validCookies = cookies.filter(cookie => {
        const parts = cookie.trim().split('=');
        return parts.length === 2 && parts[0].length > 0;
      });
      
      if (validCookies.length < cookies.length) {
        repairLog.repairsApplied.push('COOKIE_SANITIZATION');
        repairLog.rootCauses.push('Corrupted cookies');
        req.headers.cookie = validCookies.join('; ');
      }
    } catch (cookieError) {
      // Clear all cookies if they're completely malformed
      delete req.headers.cookie;
      repairLog.repairsApplied.push('COOKIE_CLEARANCE');
      repairLog.correctedRequest.new_session_issued = true;
    }
  }

  // 5. DNS CACHE REFRESH (Conditional - for hostname resolution issues)
  // This would typically run asynchronously and not block the request
  const dnsRefresh = async () => {
    try {
      await dns.lookup(req.headers.host || new URL(req.originalUrl).hostname);
      // If previous lookup failed and this succeeds, cache was likely stale
    } catch (dnsError) {
      // Log but don't fail the request - DNS issues are infrastructure level
      console.warn(`DNS lookup issue for ${req.headers.host}:`, dnsError.message);
    }
  };

  // 6. LOGGING & ATTACH REPAIR DATA
  repairLog.status = repairLog.repairsApplied.length > 0 ? 'repaired' : 'valid';
  req.repairLog = repairLog;

  // Set audit header for downstream services
  res.setHeader('X-Request-Repair-Status', repairLog.status);
  res.setHeader('X-Request-Repair-ID', Date.now().toString(36));

  // 7. DECISION: Proceed or return corrected request
  if (repairLog.rootCauses.length === 0 || repairLog.status === 'repaired') {
    // Request is valid or was successfully repaired - proceed
    next();
  } else {
    // Critical issues remain that can't be auto-repaired
    res.status(400).json({
      http_error: 400,
      error_type: "Bad Request",
      status: "unrepairable",
      root_causes_detected: repairLog.rootCauses,
      repairs_attempted: repairLog.repairsApplied,
      guidance: "Request contains critical errors that require client-side correction."
    });
  }
};

module.exports = http400Repair;
