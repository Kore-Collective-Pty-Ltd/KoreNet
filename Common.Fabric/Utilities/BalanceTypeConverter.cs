using System;

namespace Common.Fabric.Utilities
{
    public static class BalanceTypeConverter
    {
        public static decimal ToDecimal(double doubleBalance)
        {
            return (decimal)doubleBalance;
        }

        public static double ToDouble(decimal decimalAmount)
        {
            return (double)decimalAmount;
        }

        public static bool IsBalanceLessThanAmount(double doubleBalance, decimal decimalAmount)
        {
            return ToDecimal(doubleBalance) < decimalAmount;
        }

        public static bool IsBalanceLessThanAmount(double doubleBalance, double doubleAmount)
        {
            return ToDecimal(doubleBalance) < ToDecimal(doubleAmount);
        }

        public static bool IsBalanceGreaterOrEqualToAmount(double doubleBalance, decimal decimalAmount)
        {
            return ToDecimal(doubleBalance) >= decimalAmount;
        }

        public static bool IsBalanceGreaterOrEqualToAmount(double doubleBalance, double doubleAmount)
        {
            return ToDecimal(doubleBalance) >= ToDecimal(doubleAmount);
        }
    }
}
