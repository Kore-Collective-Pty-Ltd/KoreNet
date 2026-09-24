const express = require('express');
const multer = require('multer');
const { requireCryptohostAuth } = require('../middleware/cryptohostAuth');
const fileProcessingService = require('../services/fileProcessingService');
const rsaDecryptionService = require('../services/rsaDecryptionService');
const escrowService = require('../services/escrowService');
const complianceService = require('../services/complianceService');
const logger = require('../utils/logger');

const router = express.Router();

const upload = multer({
  storage: multer.memoryStorage(),
  limits: {
    fileSize: 10 * 1024 * 1024
  },
  fileFilter: (req, file, cb) => {
    const allowedExtensions = ['.cef', '.fin', '.dll'];
    const fileExt = '.' + file.originalname.split('.').pop().toLowerCase();
    
    if (allowedExtensions.includes(fileExt)) {
      cb(null, true);
    } else {
      cb(new Error(`Unsupported file type: ${fileExt}`), false);
    }
  }
});

router.post('/upload', upload.array('files'), async (req, res) => {
  try {
    if (!req.files || req.files.length === 0) {
      return res.status(400).json({ error: 'No files uploaded' });
    }

    const uploadedFiles = req.files.map(file => ({
      filename: file.originalname,
      size: file.size,
      content: file.buffer.toString('base64'),
      type: '.' + file.originalname.split('.').pop().toLowerCase()
    }));

    res.json({
      success: true,
      message: 'Files uploaded successfully',
      files: uploadedFiles,
      upload_timestamp: new Date().toISOString()
    });
  } catch (error) {
    logger.error('File upload failed:', error);
    res.status(400).json({ error: `Upload failed: ${error.message}` });
  }
});

router.post('/decrypt', async (req, res) => {
  try {
    const { session_id = 'temp_session_id', encrypted_files = [], rsa_private_key } = req.body;
    
    if (!encrypted_files.length) {
      return res.status(400).json({ error: 'No files provided for decryption' });
    }

    const decryptedResults = [];
    
    for (const fileData of encrypted_files) {
      try {
        const fileContent = Buffer.from(fileData.content, 'base64');
        
        const rsaResult = await rsaDecryptionService.decryptFinFile(fileContent);
        
        if (rsaResult.decryption_successful) {
          const quantumSeal = {
            file_type: fileData.type,
            timestamp: new Date().toISOString(),
            quantum_protected: true
          };
          
          const transactionId = `korehost_${fileData.filename}_${Math.floor(Date.now() / 1000)}`;
          
          try {
            const koresafeResult = await fileProcessingService.decryptKoresafeTransaction(
              transactionId,
              fileContent,
              quantumSeal,
              session_id
            );
            
            decryptedResults.push({
              filename: fileData.filename,
              rsa_decryption: rsaResult,
              koresafe_decryption: koresafeResult,
              decryption_successful: true
            });
          } catch (koresafeError) {
            logger.warn(`KoreSafe decryption failed for ${fileData.filename}:`, koresafeError);
            decryptedResults.push({
              filename: fileData.filename,
              rsa_decryption: rsaResult,
              koresafe_decryption: { error: koresafeError.message },
              decryption_successful: true,
              note: 'RSA decryption successful, KoreSafe decryption failed'
            });
          }
        } else {
          decryptedResults.push({
            filename: fileData.filename,
            error: rsaResult.error || 'Decryption failed',
            decryption_successful: false
          });
        }
      } catch (fileError) {
        logger.error(`Error processing file ${fileData.filename || 'unknown'}:`, fileError);
        decryptedResults.push({
          filename: fileData.filename || 'unknown',
          error: fileError.message,
          decryption_successful: false
        });
      }
    }

    res.json({
      success: true,
      message: 'File decryption completed',
      results: decryptedResults,
      processed_at: new Date().toISOString()
    });
  } catch (error) {
    logger.error('File decryption failed:', error);
    res.status(400).json({ error: `Decryption failed: ${error.message}` });
  }
});

router.post('/escrow', async (req, res) => {
  try {
    const { party_a, party_b, asset_type, amount } = req.body;
    
    if (!party_a || !party_b || !asset_type || !amount) {
      return res.status(400).json({ error: 'Missing required escrow parameters' });
    }

    const escrowContract = await escrowService.createEscrowContract({
      party_a,
      party_b,
      asset_type,
      amount
    });

    res.json({
      success: true,
      message: 'Escrow contract created successfully',
      escrow_contract: escrowContract
    });
  } catch (error) {
    logger.error('Escrow creation failed:', error);
    res.status(400).json({ error: `Escrow creation failed: ${error.message}` });
  }
});

router.post('/compliance', async (req, res) => {
  try {
    const { compliance_notes = '', timestamp = new Date().toISOString() } = req.body;
    
    const complianceReport = await complianceService.submitComplianceReport({
      compliance_notes,
      timestamp
    });

    res.json({
      success: true,
      message: 'Compliance report submitted successfully',
      compliance_report: complianceReport
    });
  } catch (error) {
    logger.error('Compliance submission failed:', error);
    res.status(400).json({ error: `Compliance submission failed: ${error.message}` });
  }
});

router.get('/status', async (req, res) => {
  try {
    const koresafeStatus = await fileProcessingService.getKoresafeSystemStatus();
    
    res.json({
      korehost_status: 'OPERATIONAL',
      version: 'SSH CRYPTOHOST v1.0',
      patented_by: 'Livinci Codex • General Benjii • KoreID',
      supported_formats: ['.cef', '.fin', '.dll'],
      koresafe_integration: koresafeStatus,
      features: {
        file_upload: true,
        rsa_decryption: true,
        koresafe_decryption: true,
        smart_contract_escrow: true,
        compliance_reporting: true,
        settlement_instruments: true
      },
      status_timestamp: new Date().toISOString()
    });
  } catch (error) {
    logger.error('Status check failed:', error);
    res.json({
      korehost_status: 'ERROR',
      error: error.message,
      status_timestamp: new Date().toISOString()
    });
  }
});

module.exports = router;
