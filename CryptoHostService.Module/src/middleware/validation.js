const Joi = require('joi');
const logger = require('../utils/logger');

const validateRequest = (schema) => {
  return (req, res, next) => {
    const { error } = schema.validate(req.body);
    
    if (error) {
      logger.warn('Request validation failed:', error.details);
      return res.status(400).json({
        error: 'Validation Error',
        details: error.details.map(detail => detail.message)
      });
    }
    
    next();
  };
};

const schemas = {
  escrowContract: Joi.object({
    party_a: Joi.string().required(),
    party_b: Joi.string().required(),
    asset_type: Joi.string().required(),
    amount: Joi.number().positive().required()
  }),

  complianceReport: Joi.object({
    compliance_notes: Joi.string().allow(''),
    timestamp: Joi.string().isoDate().optional()
  }),

  adminAction: Joi.object({
    action: Joi.string().required()
  }),

  login: Joi.object({
    email: Joi.string().email().required(),
    password: Joi.string().min(6).required()
  }),

  fileDecryption: Joi.object({
    session_id: Joi.string().optional(),
    encrypted_files: Joi.array().items(
      Joi.object({
        filename: Joi.string().required(),
        content: Joi.string().required(),
        type: Joi.string().required()
      })
    ).required(),
    rsa_private_key: Joi.string().optional()
  })
};

module.exports = {
  validateRequest,
  schemas
};
