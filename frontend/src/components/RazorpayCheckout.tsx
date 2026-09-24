/**
 * RazorpayCheckout - Frontend component for Razorpay payment integration
 * Handles order creation, checkout flow, and payment verification via Razorpay's checkout.js
 */

import React, { useState, useCallback } from 'react';
import { gatewayService } from '../services/api';

interface RazorpayCheckoutProps {
  token: string;
  onPaymentSuccess?: (paymentData: RazorpayPaymentResult) => void;
  onPaymentError?: (error: string) => void;
}

interface RazorpayPaymentResult {
  verified: boolean;
  paymentId: string;
  orderId: string;
  amount: number;
  currency: string;
  method: string;
  status: string;
}

interface RazorpayOrderPayload {
  id: string;
  amount: number;
  currency: string;
}

interface RazorpayCreateOrderResponse {
  success: boolean;
  error?: string;
  keyId: string;
  order: RazorpayOrderPayload;
}

interface RazorpayVerifiedPayment {
  amount?: number;
  currency?: string;
  method?: string;
  status?: string;
}

interface RazorpayVerifyResponse {
  success: boolean;
  verified: boolean;
  payment?: RazorpayVerifiedPayment;
}

interface RazorpayCheckoutOptions {
  key: string;
  amount: number;
  currency: string;
  name: string;
  description: string;
  order_id: string;
  handler: (response: RazorpayResponse) => void;
  prefill: {
    name: string;
    email: string;
    contact: string;
  };
  theme: {
    color: string;
  };
  modal: {
    ondismiss: () => void;
  };
}

interface RazorpayResponse {
  razorpay_payment_id: string;
  razorpay_order_id: string;
  razorpay_signature: string;
}

declare global {
  interface Window {
    Razorpay: new (options: RazorpayCheckoutOptions) => {
      open: () => void;
      close: () => void;
    };
  }
}

const SUPPORTED_CURRENCIES = ['INR', 'USD', 'EUR', 'GBP', 'ZAR'];

const RazorpayCheckout: React.FC<RazorpayCheckoutProps> = ({
  token,
  onPaymentSuccess,
  onPaymentError,
}) => {
  const [amount, setAmount] = useState<string>('');
  const [currency, setCurrency] = useState<string>('INR');
  const [description, setDescription] = useState<string>('');
  const [customerName, setCustomerName] = useState<string>('');
  const [customerEmail, setCustomerEmail] = useState<string>('');
  const [customerPhone, setCustomerPhone] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string>('');
  const [success, setSuccess] = useState<string>('');
  const [lastPayment, setLastPayment] = useState<RazorpayPaymentResult | null>(null);

  /**
   * Load Razorpay checkout.js script dynamically
   */
  const loadRazorpayScript = useCallback((): Promise<boolean> => {
    return new Promise((resolve) => {
      if (window.Razorpay) {
        resolve(true);
        return;
      }

      const script = document.createElement('script');
      script.src = 'https://checkout.razorpay.com/v1/checkout.js';
      script.onload = () => resolve(true);
      script.onerror = () => resolve(false);
      document.body.appendChild(script);
    });
  }, []);

  /**
   * Handle payment initiation
   */
  const handlePayment = async () => {
    setError('');
    setSuccess('');
    setLastPayment(null);

    const amountNum = parseFloat(amount);
    if (!amountNum || amountNum <= 0) {
      setError('Please enter a valid amount');
      return;
    }

    if (!customerEmail) {
      setError('Please enter customer email');
      return;
    }

    setLoading(true);

    try {
      // Load Razorpay script
      const scriptLoaded = await loadRazorpayScript();
      if (!scriptLoaded) {
        throw new Error('Failed to load Razorpay checkout script');
      }

      // Create order via backend
      const orderResponse = await gatewayService.razorpayCreateOrder(
        {
          amount: amountNum,
          currency,
          description: description || 'KoreNet Payment',
          customerEmail,
          customerName,
        },
        token
      ) as RazorpayCreateOrderResponse;

      if (!orderResponse.success) {
        throw new Error(orderResponse.error || 'Failed to create order');
      }

      const { order, keyId } = orderResponse;

      // Open Razorpay checkout
      const options: RazorpayCheckoutOptions = {
        key: keyId,
        amount: order.amount,
        currency: order.currency,
        name: 'KoreNet',
        description: description || 'KoreNet Payment',
        order_id: order.id,
        handler: async (response: RazorpayResponse) => {
          await verifyPayment(response);
        },
        prefill: {
          name: customerName,
          email: customerEmail,
          contact: customerPhone,
        },
        theme: {
          color: '#0066FF',
        },
        modal: {
          ondismiss: () => {
            setLoading(false);
          },
        },
      };

      const razorpayInstance = new window.Razorpay(options);
      razorpayInstance.open();
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : 'Payment initiation failed';
      setError(errorMsg);
      setLoading(false);
      onPaymentError?.(errorMsg);
    }
  };

  /**
   * Verify payment after checkout completion
   */
  const verifyPayment = async (response: RazorpayResponse) => {
    try {
      const verifyResponse = await gatewayService.razorpayVerifyPayment(
        {
          razorpay_order_id: response.razorpay_order_id,
          razorpay_payment_id: response.razorpay_payment_id,
          razorpay_signature: response.razorpay_signature,
        },
        token
      ) as RazorpayVerifyResponse;

      if (verifyResponse.success && verifyResponse.verified) {
        const paymentResult: RazorpayPaymentResult = {
          verified: true,
          paymentId: response.razorpay_payment_id,
          orderId: response.razorpay_order_id,
          amount: verifyResponse.payment?.amount != null ? verifyResponse.payment.amount / 100 : parseFloat(amount),
          currency: verifyResponse.payment?.currency || currency,
          method: verifyResponse.payment?.method || 'unknown',
          status: verifyResponse.payment?.status || 'captured',
        };

        setLastPayment(paymentResult);
        setSuccess(
          `Payment successful! ID: ${response.razorpay_payment_id}`
        );
        onPaymentSuccess?.(paymentResult);
      } else {
        throw new Error('Payment verification failed');
      }
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : 'Payment verification failed';
      setError(errorMsg);
      onPaymentError?.(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  /**
   * Reset form
   */
  const resetForm = () => {
    setAmount('');
    setCurrency('INR');
    setDescription('');
    setCustomerName('');
    setCustomerEmail('');
    setCustomerPhone('');
    setError('');
    setSuccess('');
    setLastPayment(null);
  };

  return (
    <div className="razorpay-checkout">
      <div className="razorpay-header">
        <h3>Razorpay Payment</h3>
        <p>Process payments via Razorpay gateway</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {lastPayment && (
        <div className="payment-result">
          <h4>Payment Confirmation</h4>
          <div className="result-details">
            <div className="result-row">
              <span>Payment ID:</span>
              <span>{lastPayment.paymentId}</span>
            </div>
            <div className="result-row">
              <span>Order ID:</span>
              <span>{lastPayment.orderId}</span>
            </div>
            <div className="result-row">
              <span>Amount:</span>
              <span>
                {lastPayment.currency} {lastPayment.amount.toFixed(2)}
              </span>
            </div>
            <div className="result-row">
              <span>Method:</span>
              <span>{lastPayment.method}</span>
            </div>
            <div className="result-row">
              <span>Status:</span>
              <span className="status-badge status-success">{lastPayment.status}</span>
            </div>
          </div>
          <button className="btn btn-secondary" onClick={resetForm}>
            Make Another Payment
          </button>
        </div>
      )}

      {!lastPayment && (
        <form
          className="razorpay-form"
          onSubmit={(e) => {
            e.preventDefault();
            handlePayment();
          }}
        >
          <div className="form-row">
            <div className="form-group">
              <label htmlFor="rzp-amount">Amount</label>
              <input
                id="rzp-amount"
                type="number"
                step="0.01"
                min="1"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="Enter amount"
                required
                disabled={loading}
              />
            </div>
            <div className="form-group">
              <label htmlFor="rzp-currency">Currency</label>
              <select
                id="rzp-currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                disabled={loading}
              >
                {SUPPORTED_CURRENCIES.map((cur) => (
                  <option key={cur} value={cur}>
                    {cur}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="rzp-description">Description</label>
            <input
              id="rzp-description"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Payment description (optional)"
              disabled={loading}
            />
          </div>

          <div className="form-row">
            <div className="form-group">
              <label htmlFor="rzp-name">Customer Name</label>
              <input
                id="rzp-name"
                type="text"
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
                placeholder="Full name"
                disabled={loading}
              />
            </div>
            <div className="form-group">
              <label htmlFor="rzp-email">Customer Email</label>
              <input
                id="rzp-email"
                type="email"
                value={customerEmail}
                onChange={(e) => setCustomerEmail(e.target.value)}
                placeholder="email@example.com"
                required
                disabled={loading}
              />
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="rzp-phone">Phone (optional)</label>
            <input
              id="rzp-phone"
              type="tel"
              value={customerPhone}
              onChange={(e) => setCustomerPhone(e.target.value)}
              placeholder="+91 XXXXXXXXXX"
              disabled={loading}
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary razorpay-pay-btn"
            disabled={loading}
          >
            {loading ? (
              <>
                <span className="spinner-small"></span>
                Processing...
              </>
            ) : (
              <>Pay with Razorpay</>
            )}
          </button>
        </form>
      )}
    </div>
  );
};

export default RazorpayCheckout;
