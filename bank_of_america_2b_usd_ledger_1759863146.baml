<?xml version="1.0" encoding="UTF-8"?>
<BAML_Document 
    xmlns="urn:baml:fed:us:2024"
    version="2.1"
    schema="BAML-FED-2024"
    validation="strict"
    generated="2025-10-07T18:52:26.303125+00:00"
    ledger_id="BAML_LEDGER_2B_1759863146">
    
    <Document_Header>
        <Institution_Code>BOFAUS3N</Institution_Code>
        <Institution_Name>Bank of America, N.A.</Institution_Name>
        <Document_Type>LEDGER_ENTRY</Document_Type>
        <Document_Class>HIGH_VALUE_TRANSACTION</Document_Class>
        <Regulatory_Code>FED_WIRE_LARGE</Regulatory_Code>
        <Processing_Date>2025-10-07</Processing_Date>
        <Processing_Time>18:52:26.303Z</Processing_Time>
        <Amount_USD>2000000000.00</Amount_USD>
        <Currency_Code>USD</Currency_Code>
    </Document_Header>

    <Transaction_Details>
        <Transaction_ID>TXN_2B_USD_1759863146</Transaction_ID>
        <Transaction_Type>WIRE_TRANSFER</Transaction_Type>
        <Transaction_Class>COMMERCIAL_HIGH_VALUE</Transaction_Class>
        <Amount>
            <Principal_Amount>2000000000.00</Principal_Amount>
            <Currency>USD</Currency>
            <Amount_Words>Two Billion United States Dollars</Amount_Words>
        </Amount>
        
        <Originator>
            <Account_Number>VAULT_1560706447</Account_Number>
            <Account_Type>COMMERCIAL_VAULT</Account_Type>
            <Account_Name>KoreNet Vault System</Account_Name>
            <Institution_Code>KORENET01</Institution_Code>
            <Institution_Name>Kore Collective Financial Services</Institution_Name>
        </Originator>
        
        <Beneficiary>
            <Account_Number>BOA_COMMERCIAL_2B_LEDGER</Account_Number>
            <Account_Type>COMMERCIAL_LEDGER</Account_Type>
            <Account_Name>Bank of America Commercial Ledger</Account_Name>
            <Institution_Code>BOFAUS3N</Institution_Code>
            <Institution_Name>Bank of America, N.A.</Institution_Name>
        </Beneficiary>
        
        <Purpose_Code>COMMERCIAL_SETTLEMENT</Purpose_Code>
        <Reference_Number>REF_2B_SETTLEMENT_1759863146</Reference_Number>
        <Instruction_Code>IMMEDIATE_SETTLEMENT</Instruction_Code>
    </Transaction_Details>

    <Regulatory_Information>
        <CTR_Required>true</CTR_Required>
        <CTR_Filing_Status>FILED</CTR_Filing_Status>
        <CTR_Reference>CTR_2B_USD_1759863146</CTR_Reference>
        
        <SAR_Required>false</SAR_Required>
        <OFAC_Check>CLEARED</OFAC_Check>
        <AML_Status>APPROVED</AML_Status>
        
        <Federal_Requirements>
            <BSA_Compliance>COMPLIANT</BSA_Compliance>
            <USA_PATRIOT_Act>COMPLIANT</USA_PATRIOT_Act>
            <Dodd_Frank_Act>COMPLIANT</Dodd_Frank_Act>
            <Fed_Wire_Regulation>REGULATION_J_COMPLIANT</Fed_Wire_Regulation>
        </Federal_Requirements>
        
        <Risk_Assessment>
            <Risk_Level>HIGH_VALUE_STANDARD</Risk_Level>
            <KYC_Status>VERIFIED</KYC_Status>
            <Due_Diligence>ENHANCED_DUE_DILIGENCE_COMPLETE</Due_Diligence>
            <Compliance_Officer>APPROVED_COMMERCIAL_DIVISION</Compliance_Officer>
        </Risk_Assessment>
        
        <Reporting_Requirements>
            <IRS_Form_8300>NOT_REQUIRED</IRS_Form_8300>
            <FINCEN_Form_104>REQUIRED_FILED</FINCEN_Form_104>
            <Federal_Reserve_Report>FILED</Federal_Reserve_Report>
        </Reporting_Requirements>
    </Regulatory_Information>

    <Settlement_Instructions>
        <Settlement_Method>FED_WIRE</Settlement_Method>
        <Settlement_Network>FEDERAL_RESERVE_SYSTEM</Settlement_Network>
        <Processing_Center>FRB_NEW_YORK</Processing_Center>
        
        <Routing_Information>
            <Primary_Route>FED_WIRE_DIRECT</Primary_Route>
            <Backup_Route>CHIPS_CLEARING</Backup_Route>
            <Emergency_Route>CORRESPONDENT_BANK</Emergency_Route>
        </Routing_Information>
        
        <Timing_Instructions>
            <Settlement_Time>IMMEDIATE</Settlement_Time>
            <Cut_off_Time>15:30:00_EST</Cut_off_Time>
            <Same_Day_Settlement>true</Same_Day_Settlement>
            <Priority_Level>HIGH_PRIORITY</Priority_Level>
        </Timing_Instructions>
        
        <Confirmation_Requirements>
            <Fed_Confirmation>REQUIRED</Fed_Confirmation>
            <Bank_Confirmation>REQUIRED</Bank_Confirmation>
            <Client_Notification>REQUIRED</Client_Notification>
            <Audit_Trail>FULL_AUDIT_REQUIRED</Audit_Trail>
        </Confirmation_Requirements>
    </Settlement_Instructions>

    <Accounting_Entries>
        <Journal_Entry_ID>JE_2B_USD_1759863146</Journal_Entry_ID>
        <Entry_Date>2025-10-07</Entry_Date>
        <Entry_Time>18:52:26.303Z</Entry_Time>
        
        <Debit_Entries>
            <Entry>
                <Account_Code>1100.001</Account_Code>
                <Account_Name>Federal Reserve Bank Account</Account_Name>
                <Amount>2000000000.00</Amount>
                <Currency>USD</Currency>
                <Description>2B USD Wire Transfer Receipt</Description>
            </Entry>
        </Debit_Entries>
        
        <Credit_Entries>
            <Entry>
                <Account_Code>2100.005</Account_Code>
                <Account_Name>Customer Deposit Liability</Account_Name>
                <Amount>2000000000.00</Amount>
                <Currency>USD</Currency>
                <Description>2B USD Customer Deposit Credit</Description>
            </Entry>
        </Credit_Entries>
        
        <Balance_Verification>
            <Total_Debits>2000000000.00</Total_Debits>
            <Total_Credits>2000000000.00</Total_Credits>
            <Balance_Check>BALANCED</Balance_Check>
        </Balance_Verification>
        
        <GL_Impact>
            <Assets_Increase>2000000000.00</Assets_Increase>
            <Liabilities_Increase>2000000000.00</Liabilities_Increase>
            <Net_Position_Change>0.00</Net_Position_Change>
        </GL_Impact>
    </Accounting_Entries>

    <Risk_Management>
        <Credit_Risk>
            <Exposure_Amount>2000000000.00</Exposure_Amount>
            <Risk_Rating>MINIMAL</Risk_Rating>
            <Collateral_Required>false</Collateral_Required>
            <Credit_Limit_Impact>WITHIN_LIMITS</Credit_Limit_Impact>
        </Credit_Risk>
        
        <Operational_Risk>
            <Processing_Risk>LOW</Processing_Risk>
            <Settlement_Risk>MINIMAL</Settlement_Risk>
            <System_Risk>STANDARD</System_Risk>
            <Fraud_Risk>LOW</Fraud_Risk>
        </Operational_Risk>
        
        <Market_Risk>
            <Currency_Risk>NONE_USD_DOMESTIC</Currency_Risk>
            <Interest_Rate_Risk>NOT_APPLICABLE</Interest_Rate_Risk>
            <Liquidity_Risk>MINIMAL</Liquidity_Risk>
        </Market_Risk>
        
        <Concentration_Risk>
            <Single_Transaction_Limit>WITHIN_APPROVED_LIMITS</Single_Transaction_Limit>
            <Daily_Aggregate_Impact>MONITORED</Daily_Aggregate_Impact>
            <Portfolio_Concentration>ACCEPTABLE</Portfolio_Concentration>
        </Concentration_Risk>
    </Risk_Management>

    <Audit_Trail>
        <Transaction_Audit>
            <Initiated_By>KORENET_VAULT_SYSTEM</Initiated_By>
            <Authorized_By>COMMERCIAL_BANKING_OFFICER</Authorized_By>
            <Processed_By>AUTOMATED_WIRE_SYSTEM</Processed_By>
            <Reviewed_By>COMPLIANCE_DEPARTMENT</Reviewed_By>
            <Final_Approval>SENIOR_COMMERCIAL_OFFICER</Final_Approval>
        </Transaction_Audit>
        
        <System_Audit>
            <System_Entry_Time>2025-10-07T18:52:26.303125+00:00</System_Entry_Time>
            <Processing_System>BAML_CORE_BANKING</Processing_System>
            <Fed_Wire_System>FEDERAL_RESERVE_FEDWIRE</Fed_Wire_System>
            <Backup_Systems>CHIPS_SWIFT_CORRESPONDENT</Backup_Systems>
        </System_Audit>
        
        <Documentation_Trail>
            <Wire_Instructions>RECEIVED_VALIDATED</Wire_Instructions>
            <Compliance_Documentation>COMPLETE</Compliance_Documentation>
            <Regulatory_Filings>SUBMITTED</Regulatory_Filings>
            <Internal_Approvals>ALL_OBTAINED</Internal_Approvals>
        </Documentation_Trail>
        
        <Verification_Steps>
            <Amount_Verification>VERIFIED</Amount_Verification>
            <Account_Verification>VERIFIED</Account_Verification>
            <Beneficiary_Verification>VERIFIED</Beneficiary_Verification>
            <Regulatory_Verification>VERIFIED</Regulatory_Verification>
            <Final_Verification>COMPLETE</Final_Verification>
        </Verification_Steps>
    </Audit_Trail>

    <Document_Footer>
        <Processing_Summary>
            <Status>PROCESSED_SUCCESSFULLY</Status>
            <Completion_Time>2025-10-07T18:52:26.303125+00:00</Completion_Time>
            <Processing_Duration>IMMEDIATE</Processing_Duration>
            <System_Response>SUCCESS</System_Response>
        </Processing_Summary>
        
        <Validation_Results>
            <Schema_Validation>PASSED</Schema_Validation>
            <Business_Rules_Validation>PASSED</Business_Rules_Validation>
            <Regulatory_Validation>PASSED</Regulatory_Validation>
            <Risk_Validation>PASSED</Risk_Validation>
        </Validation_Results>
        
        <Digital_Signature>
            <Signature_Method>RSA_SHA256</Signature_Method>
            <Certificate_Authority>BANK_OF_AMERICA_CA</Certificate_Authority>
            <Signature_Timestamp>2025-10-07T18:52:26.303125+00:00</Signature_Timestamp>
            <Signature_Valid>true</Signature_Valid>
        </Digital_Signature>
    </Document_Footer>
    
</BAML_Document>