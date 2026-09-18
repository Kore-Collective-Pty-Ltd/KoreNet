import {
  acquireFnbToken,
  flattenUnpaids,
  isLastPage,
  retrieveFilteredUnpaids,
  unpaidsResponseSchema,
} from './fnbUnpaidsRetrieval';

const okJson = (body: unknown, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => body,
  text: async () => JSON.stringify(body),
}) as unknown as Response;

// Mirrors the documented 200 example: two transactions under one payment information block.
const sampleResponse = {
  groupHeader: {
    instructionId: 'INSTR-1',
    creationDateTime: '2026-09-18T10:00:00',
    messagePagination: { lastPageIndicator: 'true', currentPageNumber: '1', totalNumberOfPages: '1' },
  },
  customerUnpaidsPaymentStatusReportList: [
    {
      instructionId: 'INSTR-1',
      groupStatus: 'PART',
      originalPaymentInformation: [
        {
          debtorAccount: '63001721124',
          originalPaymentInformationId: 'API.PAY.260324.110157.1336',
          paymentInformationStatus: 'RJCT',
          transactionInfoAndStatus: [
            {
              creditorAccount: '63001456911',
              originalEndToEndId: 'E2E-1',
              transactionStatus: 'RJCT',
              statusReasonInformation: [{ reason: 'AC04', additionalInformation: 'Closed account' }],
            },
            {
              creditorAccount: '63001456912',
              originalEndToEndId: 'E2E-2',
              transactionStatus: 'RJCT',
              statusReasonInformation: [{ reason: 'AM04', additionalInformation: 'Insufficient funds' }],
            },
          ],
        },
      ],
    },
  ],
};

const baseEnv = {
  FNB_QA_CLIENT_ID: 'qa-client',
  FNB_QA_CLIENT_SECRET: 'qa-secret',
} as NodeJS.ProcessEnv;

describe('fnb unpaids retrieval', () => {
  it('uses the gateway token endpoint proven by the EFT runbook', async () => {
    const request = jest.fn().mockResolvedValue(okJson({ access_token: 'tok' }));
    await acquireFnbToken({ env: baseEnv, environment: 'QA', correlationId: 'c1', request });
    expect(request.mock.calls[0][0]).toBe('https://api.p.fnb.co.za/apigateway/oauth2/token/v2');
  });

  it('selects the credential profile from the environment, not the URL', async () => {
    const request = jest.fn().mockResolvedValue(okJson({ access_token: 'tok' }));
    await expect(acquireFnbToken({
      env: baseEnv, environment: 'LIVE', correlationId: 'c1', request,
    })).rejects.toThrow('FNB_R1_CLIENT_ID is not configured');
    expect(request).not.toHaveBeenCalled();
  });

  it('posts to the documented unpaids path and returns flattened transactions', async () => {
    const request = jest.fn().mockResolvedValue(okJson(sampleResponse));
    const page = await retrieveFilteredUnpaids({
      env: baseEnv, environment: 'QA', correlationId: 'c1', token: 'tok', body: { instructionId: 'INSTR-1' }, request,
    });
    expect(request.mock.calls[0][0])
      .toBe('https://api.p.fnb.co.za/apigateway/paymentExecution/retrieveFilteredUnpaids/v1');
    expect(page.transactions).toHaveLength(2);
    expect(page.transactions[0]).toMatchObject({
      originalEndToEndId: 'E2E-1', transactionStatus: 'RJCT', debtorAccount: '63001721124',
    });
    expect(page.transactions[1].reasons[0]).toMatchObject({ reason: 'AM04' });
    expect(page.lastPage).toBe(true);
  });

  it('sends Auth_Code only when the profile supplies one', async () => {
    const request = jest.fn().mockResolvedValue(okJson(sampleResponse));
    await retrieveFilteredUnpaids({
      env: baseEnv, environment: 'QA', correlationId: 'c1', token: 'tok', body: {}, request,
    });
    expect((request.mock.calls[0][1] as RequestInit).headers).not.toHaveProperty('Auth_Code');

    const withCode = jest.fn().mockResolvedValue(okJson(sampleResponse));
    await retrieveFilteredUnpaids({
      env: { ...baseEnv, FNB_QA_AUTH_CODE: 'L297NM1130' }, environment: 'QA',
      correlationId: 'c1', token: 'tok', body: {}, request: withCode,
    });
    expect((withCode.mock.calls[0][1] as RequestInit).headers)
      .toMatchObject({ Auth_Code: 'L297NM1130' });
  });

  it('surfaces the documented {code,text} error body rather than a bare status', async () => {
    const request = jest.fn().mockResolvedValue(
      okJson({ code: 'AG01', text: 'TRANSACTION FORBIDDEN' }, 403));
    await expect(retrieveFilteredUnpaids({
      env: baseEnv, environment: 'QA', correlationId: 'c1', token: 'tok', body: {}, request,
    })).rejects.toThrow('HTTP 403 (AG01 TRANSACTION FORBIDDEN)');
  });

  it('treats a missing lastPageIndicator as "not the last page"', () => {
    const parsed = unpaidsResponseSchema.parse({ customerUnpaidsPaymentStatusReportList: [] });
    expect(isLastPage(parsed)).toBe(false);
    expect(flattenUnpaids(parsed)).toEqual([]);
  });

  it('does not drop unknown fields, so a contract change stays visible in the raw body', async () => {
    const extended = { ...sampleResponse, unexpectedField: 'kept' };
    const request = jest.fn().mockResolvedValue(okJson(extended));
    const page = await retrieveFilteredUnpaids({
      env: baseEnv, environment: 'QA', correlationId: 'c1', token: 'tok', body: {}, request,
    });
    expect(page.parsed).toMatchObject({ unexpectedField: 'kept' });
    expect(JSON.parse(page.raw)).toMatchObject({ unexpectedField: 'kept' });
  });

  it('refuses a non-JSON body instead of guessing', async () => {
    const request = jest.fn().mockResolvedValue({
      ok: true, status: 200, text: async () => '<html>gateway</html>',
    } as unknown as Response);
    await expect(retrieveFilteredUnpaids({
      env: baseEnv, environment: 'QA', correlationId: 'c1', token: 'tok', body: {}, request,
    })).rejects.toThrow('non-JSON body');
  });
});
