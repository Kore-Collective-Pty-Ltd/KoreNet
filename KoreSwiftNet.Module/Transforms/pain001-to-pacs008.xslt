<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:pain="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03"
    xmlns:pacs="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10"
    exclude-result-prefixes="pain"
    version="1.0">
  <xsl:output method="xml" indent="yes"/>
  <xsl:template match="/">
    <pacs:Document>
      <pacs:FIToFICstmrCdtTrf>
        <pacs:GrpHdr>
          <xsl:variable name="uetr" select="pain:Document/pain:CstmrCdtTrfInitn/pain:GrpHdr/pain:UETR"/>
          <xsl:if test="$uetr">
            <pacs:UETR>
              <xsl:value-of select="$uetr"/>
            </pacs:UETR>
          </xsl:if>
          <pacs:MsgId>
            <xsl:value-of select="pain:Document/pain:CstmrCdtTrfInitn/pain:GrpHdr/pain:MsgId"/>
          </pacs:MsgId>
          <pacs:CreDtTm>
            <xsl:value-of select="pain:Document/pain:CstmrCdtTrfInitn/pain:GrpHdr/pain:CreDtTm"/>
          </pacs:CreDtTm>
        </pacs:GrpHdr>
        <xsl:for-each select="pain:Document/pain:CstmrCdtTrfInitn/pain:PmtInf/pain:CdtTrfTxInf">
          <pacs:CdtTrfTxInf>
            <pacs:PmtId>
              <pacs:InstrId><xsl:value-of select="pain:PmtId/pain:InstrId"/></pacs:InstrId>
              <pacs:EndToEndId><xsl:value-of select="pain:PmtId/pain:EndToEndId"/></pacs:EndToEndId>
            </pacs:PmtId>
            <pacs:Amt>
              <pacs:InstdAmt Ccy="{pain:Amt/@Ccy}">
                <xsl:value-of select="pain:Amt"/>
              </pacs:InstdAmt>
            </pacs:Amt>
          </pacs:CdtTrfTxInf>
        </xsl:for-each>
      </pacs:FIToFICstmrCdtTrf>
    </pacs:Document>
  </xsl:template>
</xsl:stylesheet>
