import { z } from 'zod';
export type RequestFn = typeof fetch;
export declare const unpaidsResponseSchema: z.ZodObject<{
    groupHeader: z.ZodOptional<z.ZodObject<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, z.ZodTypeAny, "passthrough">>>;
    customerUnpaidsPaymentStatusReportList: z.ZodDefault<z.ZodArray<z.ZodObject<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">>, "many">>;
}, "passthrough", z.ZodTypeAny, z.objectOutputType<{
    groupHeader: z.ZodOptional<z.ZodObject<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, z.ZodTypeAny, "passthrough">>>;
    customerUnpaidsPaymentStatusReportList: z.ZodDefault<z.ZodArray<z.ZodObject<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">>, "many">>;
}, z.ZodTypeAny, "passthrough">, z.objectInputType<{
    groupHeader: z.ZodOptional<z.ZodObject<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        creationDateTime: z.ZodOptional<z.ZodString>;
        messagePagination: z.ZodOptional<z.ZodObject<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            lastPageIndicator: z.ZodOptional<z.ZodUnion<[z.ZodBoolean, z.ZodString]>>;
            currentPageNumber: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
            totalNumberOfPages: z.ZodOptional<z.ZodUnion<[z.ZodNumber, z.ZodString]>>;
        }, z.ZodTypeAny, "passthrough">>>;
    }, z.ZodTypeAny, "passthrough">>>;
    customerUnpaidsPaymentStatusReportList: z.ZodDefault<z.ZodArray<z.ZodObject<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
        instructionId: z.ZodOptional<z.ZodString>;
        groupStatus: z.ZodOptional<z.ZodString>;
        originalPaymentInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
            debtorAccount: z.ZodOptional<z.ZodString>;
            originalPaymentInformationId: z.ZodOptional<z.ZodString>;
            paymentInformationStatus: z.ZodOptional<z.ZodString>;
            transactionInfoAndStatus: z.ZodDefault<z.ZodArray<z.ZodObject<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                creditorAccount: z.ZodOptional<z.ZodString>;
                originalEndToEndId: z.ZodOptional<z.ZodString>;
                transactionStatus: z.ZodOptional<z.ZodString>;
                statusReasonInformation: z.ZodDefault<z.ZodArray<z.ZodObject<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, "passthrough", z.ZodTypeAny, z.objectOutputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">, z.objectInputType<{
                    reason: z.ZodOptional<z.ZodString>;
                    additionalInformation: z.ZodOptional<z.ZodString>;
                }, z.ZodTypeAny, "passthrough">>, "many">>;
            }, z.ZodTypeAny, "passthrough">>, "many">>;
        }, z.ZodTypeAny, "passthrough">>, "many">>;
    }, z.ZodTypeAny, "passthrough">>, "many">>;
}, z.ZodTypeAny, "passthrough">>;
export type UnpaidsResponse = z.infer<typeof unpaidsResponseSchema>;
export interface UnpaidTransaction {
    instructionId?: string;
    groupStatus?: string;
    debtorAccount?: string;
    creditorAccount?: string;
    originalEndToEndId?: string;
    transactionStatus?: string;
    reasons: {
        reason?: string;
        additionalInformation?: string;
    }[];
}
/** Flattens the nested report into one row per transaction, which is how it reconciles. */
export declare function flattenUnpaids(response: UnpaidsResponse): UnpaidTransaction[];
/** `true` only when FNB positively says this is the last page; absent means keep going. */
export declare function isLastPage(response: UnpaidsResponse): boolean;
export declare function acquireFnbToken(options: {
    env: NodeJS.ProcessEnv;
    environment: 'QA' | 'LIVE';
    correlationId: string;
    request?: RequestFn;
}): Promise<string>;
export interface UnpaidsPage {
    raw: string;
    parsed: UnpaidsResponse;
    transactions: UnpaidTransaction[];
    lastPage: boolean;
}
export declare function retrieveFilteredUnpaids(options: {
    env: NodeJS.ProcessEnv;
    environment: 'QA' | 'LIVE';
    correlationId: string;
    body: Record<string, unknown>;
    token?: string;
    request?: RequestFn;
}): Promise<UnpaidsPage>;
//# sourceMappingURL=fnbUnpaidsRetrieval.d.ts.map