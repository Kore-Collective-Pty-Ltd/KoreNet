using System;

namespace KoreChain.Validators.Exceptions
{
    public class ValidatorException : Exception
    {
        public ValidatorException(string message) : base(message) { }
        public ValidatorException(string message, Exception inner) : base(message, inner) { }
    }

    public class ValidatorConfigurationException : ValidatorException
    {
        public ValidatorConfigurationException(string message) : base(message) { }
        public ValidatorConfigurationException(string message, Exception inner) : base(message, inner) { }
    }

    public class ValidatorOperationException : ValidatorException
    {
        public ValidatorOperationException(string message) : base(message) { }
        public ValidatorOperationException(string message, Exception inner) : base(message, inner) { }
    }

    public class ConsensusException : ValidatorException
    {
        public ConsensusException(string message) : base(message) { }
        public ConsensusException(string message, Exception inner) : base(message, inner) { }
    }

    public class CryptographicValidationException : ValidatorException
    {
        public CryptographicValidationException(string message) : base(message) { }
        public CryptographicValidationException(string message, Exception inner) : base(message, inner) { }
    }
}
