/**
 * RazorpayService - Full Razorpay Payment Gateway Integration for KoreNet
 * Handles order creation, payment verification, refunds, and webhook processing.
 * Credentials are sourced from environment variables (Azure Key Vault in production via koreconfigsa).
 */

import crypto from 'crypto';
import { EventEmitter } from 'events';

export interface RazorpayOrder {
    id: string;
    entity: string;
    amount: number;
    amount_paid: number;
    amount_due: number;
    currency: string;
    receipt: string;
    status: string;
    created_at: number;
    notes: Record<string, string>;
}

export interface RazorpayPaymentVerification {
    razorpay_order_id: string;
    razorpay_payment_id: string;
    razorpay_signature: string;
}

export interface RazorpayPaymentDetails {
    id: string;
    entity: string;
    amount: number;
    currency: string;
    status: string;
    order_id: string;
    method: string;
    description: string;
    email: string;
    contact: string;
    created_at: number;
    captured: boolean;
    notes: Record<string, string>;
    error_code: string | null;
    error_description: string | null;
}

export interface RazorpayRefund {
    id: string;
    entity: string;
    amount: number;
    currency: string;
    payment_id: string;
    status: string;
    created_at: number;
    notes: Record<string, string>;
}

export interface CreateOrderRequest {
    amount: number;
    currency: string;
    receipt?: string;
    description?: string;
    customerEmail?: string;
    customerName?: string;
    korenetTransactionId?: string;
    notes?: Record<string, string>;
}

export interface RefundRequest {
    paymentId: string;
    amount?: number;
    notes?: Record<string, string>;
}

export class RazorpayService extends EventEmitter {
    private keyId: string;
    private keySecret: string;
    private baseUrl: string = 'https://api.razorpay.com/v1';

    constructor() {
        super();
        this.keyId = process.env.RAZORPAY_KEY_ID || '';
        this.keySecret = process.env.RAZORPAY_KEY_SECRET || '';

        if (!this.keyId || !this.keySecret) {
            console.warn('[RazorpayService] RAZORPAY_KEY_ID or RAZORPAY_KEY_SECRET not set');
        }
    }

    /**
     * Get Basic Auth header for Razorpay API
     */
    private getAuthHeader(): string {
        const credentials = Buffer.from(`${this.keyId}:${this.keySecret}`).toString('base64');
        return `Basic ${credentials}`;
    }

    /**
     * Make authenticated request to Razorpay API
     */
    private async apiRequest<T>(
        endpoint: string,
        method: string = 'GET',
        body?: Record<string, unknown>
    ): Promise<T> {
        const url = `${this.baseUrl}${endpoint}`;
        const headers: Record<string, string> = {
            'Authorization': this.getAuthHeader(),
            'Content-Type': 'application/json',
        };

        const options: RequestInit = { method, headers };
        if (body && (method === 'POST' || method === 'PUT' || method === 'PATCH')) {
            options.body = JSON.stringify(body);
        }

        const response = await fetch(url, options);
        const data = await response.json();

        if (!response.ok) {
            const errorMsg = data?.error?.description || `Razorpay API error: ${response.status}`;
            throw new Error(errorMsg);
        }

        return data as T;
    }

    /**
     * Create a Razorpay order
     */
    async createOrder(request: CreateOrderRequest): Promise<RazorpayOrder> {
        const amountPaise = Math.round(request.amount * 100);

        const orderData: Record<string, unknown> = {
            amount: amountPaise,
            currency: request.currency.toUpperCase(),
            receipt: request.receipt || `KORE-${Date.now()}`,
            notes: {
                korenet_transaction_id: request.korenetTransactionId || '',
                customer_email: request.customerEmail || '',
                customer_name: request.customerName || '',
                description: request.description || 'KoreNet Payment',
                ...request.notes,
            },
        };

        const order = await this.apiRequest<RazorpayOrder>('/orders', 'POST', orderData);

        this.emit('orderCreated', {
            orderId: order.id,
            amount: request.amount,
            currency: request.currency,
            timestamp: new Date().toISOString(),
        });

        return order;
    }

    /**
     * Verify Razorpay payment signature (HMAC SHA256)
     */
    verifyPaymentSignature(verification: RazorpayPaymentVerification): boolean {
        const message = `${verification.razorpay_order_id}|${verification.razorpay_payment_id}`;
        const expectedSignature = crypto
            .createHmac('sha256', this.keySecret)
            .update(message)
            .digest('hex');

        const sigBuffer = Buffer.from(verification.razorpay_signature);
        const expectedBuffer = Buffer.from(expectedSignature);

        if (sigBuffer.length !== expectedBuffer.length) {
            return false;
        }

        return crypto.timingSafeEqual(sigBuffer, expectedBuffer);
    }

    /**
     * Verify payment and fetch details
     */
    async verifyAndFetchPayment(
        verification: RazorpayPaymentVerification
    ): Promise<{ verified: boolean; payment: RazorpayPaymentDetails | null }> {
        const isValid = this.verifyPaymentSignature(verification);

        if (!isValid) {
            return { verified: false, payment: null };
        }

        const payment = await this.apiRequest<RazorpayPaymentDetails>(
            `/payments/${verification.razorpay_payment_id}`
        );

        this.emit('paymentVerified', {
            paymentId: payment.id,
            orderId: payment.order_id,
            amount: payment.amount / 100,
            currency: payment.currency,
            method: payment.method,
            status: payment.status,
            timestamp: new Date().toISOString(),
        });

        return { verified: true, payment };
    }

    /**
     * Fetch payment details by ID
     */
    async fetchPayment(paymentId: string): Promise<RazorpayPaymentDetails> {
        return this.apiRequest<RazorpayPaymentDetails>(`/payments/${paymentId}`);
    }

    /**
     * Capture an authorized payment
     */
    async capturePayment(paymentId: string, amount: number, currency: string): Promise<RazorpayPaymentDetails> {
        return this.apiRequest<RazorpayPaymentDetails>(
            `/payments/${paymentId}/capture`,
            'POST',
            { amount: Math.round(amount * 100), currency: currency.toUpperCase() }
        );
    }

    /**
     * Process a refund
     */
    async refund(request: RefundRequest): Promise<RazorpayRefund> {
        const refundData: Record<string, unknown> = {};
        if (request.amount !== undefined) {
            refundData.amount = Math.round(request.amount * 100);
        }
        if (request.notes) {
            refundData.notes = request.notes;
        }

        const refund = await this.apiRequest<RazorpayRefund>(
            `/payments/${request.paymentId}/refund`,
            'POST',
            refundData
        );

        this.emit('refundCreated', {
            refundId: refund.id,
            paymentId: request.paymentId,
            amount: refund.amount / 100,
            currency: refund.currency,
            status: refund.status,
            timestamp: new Date().toISOString(),
        });

        return refund;
    }

    /**
     * Fetch order details
     */
    async fetchOrder(orderId: string): Promise<RazorpayOrder> {
        return this.apiRequest<RazorpayOrder>(`/orders/${orderId}`);
    }

    /**
     * List payments for an order
     */
    async fetchOrderPayments(orderId: string): Promise<{ items: RazorpayPaymentDetails[] }> {
        return this.apiRequest<{ items: RazorpayPaymentDetails[] }>(`/orders/${orderId}/payments`);
    }

    /**
     * Verify webhook signature
     */
    verifyWebhookSignature(body: string, signature: string, webhookSecret?: string): boolean {
        const secret = webhookSecret || process.env.RAZORPAY_WEBHOOK_SECRET || '';
        if (!secret) {
            console.error('[RazorpayService] No webhook secret configured, rejecting webhook');
            return false;
        }

        if (!signature) {
            return false;
        }

        const expectedSignature = crypto
            .createHmac('sha256', secret)
            .update(body)
            .digest('hex');

        const sigBuffer = Buffer.from(signature);
        const expectedBuffer = Buffer.from(expectedSignature);

        if (sigBuffer.length !== expectedBuffer.length) {
            return false;
        }

        return crypto.timingSafeEqual(sigBuffer, expectedBuffer);
    }

    /**
     * Process incoming webhook event
     */
    async processWebhook(
        eventType: string,
        payload: Record<string, unknown>
    ): Promise<{ success: boolean; eventType: string }> {
        this.emit('webhookReceived', { eventType, timestamp: new Date().toISOString() });

        switch (eventType) {
            case 'payment.authorized':
                this.emit('paymentAuthorized', payload);
                break;
            case 'payment.captured':
                this.emit('paymentCaptured', payload);
                break;
            case 'payment.failed':
                this.emit('paymentFailed', payload);
                break;
            case 'order.paid':
                this.emit('orderPaid', payload);
                break;
            case 'refund.created':
            case 'refund.processed':
                this.emit('refundProcessed', payload);
                break;
            case 'refund.failed':
                this.emit('refundFailed', payload);
                break;
            case 'settlement.processed':
                this.emit('settlementProcessed', payload);
                break;
            default:
                console.warn(`[RazorpayService] Unhandled webhook event: ${eventType}`);
        }

        return { success: true, eventType };
    }

    /**
     * Get the Razorpay Key ID for frontend checkout
     */
    getKeyId(): string {
        return this.keyId;
    }

    /**
     * Health check
     */
    async healthCheck(): Promise<{ healthy: boolean; message: string }> {
        try {
            await this.apiRequest('/payments?count=1');
            return { healthy: true, message: 'Razorpay API connection successful' };
        } catch (error) {
            const message = error instanceof Error ? error.message : 'Unknown error';
            return { healthy: false, message: `Razorpay API connection failed: ${message}` };
        }
    }
}
