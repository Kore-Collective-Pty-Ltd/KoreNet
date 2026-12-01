using Rtn.Module.Validation;
using Xunit;

namespace Rtn.Module.Tests
{
    /// <summary>
    /// SwiftNoticeParser contract tests — the parser is the classification
    /// surface for inbound x99 traffic. It must recognise ACK/NACK notices,
    /// extract refs and UETRs, and refuse non-x99 traffic so that executable
    /// messages are never classified through the notice path (and vice
    /// versa — notices never reach the settlement gate).
    /// </summary>
    public class SwiftNoticeParserTests
    {
        private const string AckMt199 = """
            {1:F01IVESZAJJXXX}{2:I199KORENETXXAXXXN}{4:
            :20:ACK-DISS-20251224102836-D6E9C863
            :21:DISS-20251224102836-D6E9C863
            :79:/ACK/REQUEST ACKNOWLEDGED REF DISS-20251224102836-D6E9C863
            UETR 9f4a2c10-1b3d-4e5f-8a9c-0d1e2f3a4b5c
            -}
            """;

        private const string NackMt199 = """
            {1:F01ABNANL2AXXX}{2:I199KORENETXXAXXXN}{4:
            :20:RJCT-DISS-20251224102837-588679BA
            :21:DISS-20251224102837-588679BA
            :79:REJECT - INVALID REFERENCE FORMAT
            -}
            """;

        private const string ExecMt103 = """
            {1:F01KORENETXXAXXX}{2:I103IVESZAJJXXXN}{4:
            :20:PMT-REF-001
            :23B:CRED
            :32A:260101USD1000,
            :59:/ACC123
            -}
            """;

        [Fact]
        public void Parses_PositiveAck_Notice()
        {
            var n = SwiftNoticeParser.Parse(AckMt199);
            Assert.NotNull(n);
            Assert.Equal("199", n!.MessageType);
            Assert.Equal("IVESZAJJXXX", n.SenderBic);
            Assert.Equal("KORENETXXAX", n.ReceiverBic); // block2 BIC cap is {8,11}
            Assert.Equal("ACK-DISS-20251224102836-D6E9C863", n.Reference20);
            Assert.Equal("DISS-20251224102836-D6E9C863", n.RelatedReference21);
            Assert.True(n.IsAck);
            Assert.False(n.IsNack);
            Assert.Contains("9f4a2c10-1b3d-4e5f-8a9c-0d1e2f3a4b5c", n.Uetrs);
        }

        [Fact]
        public void Parses_Reject_As_Nack()
        {
            var n = SwiftNoticeParser.Parse(NackMt199);
            Assert.NotNull(n);
            Assert.True(n!.IsNack);
            Assert.False(n.IsAck);
            Assert.Equal("DISS-20251224102837-588679BA", n.RelatedReference21);
        }

        [Fact]
        public void Refuses_Executable_Mt103()
        {
            // executable settlement traffic is the gate's job — the notice
            // parser must not claim it
            Assert.Null(SwiftNoticeParser.Parse(ExecMt103));
        }

        [Fact]
        public void Refuses_Empty_And_Null()
        {
            Assert.Null(SwiftNoticeParser.Parse(""));
            Assert.Null(SwiftNoticeParser.Parse(null!));
            Assert.Null(SwiftNoticeParser.ParseLenient("   "));
        }

        [Fact]
        public void Lenient_Parses_RefOnly_Payloads()
        {
            // ack-store rows may carry just the ref fields without full blocks
            var n = SwiftNoticeParser.ParseLenient(
                ":20:ACK-DISS-X\n:21:DISS-20251224102837-6BE0DF4A\n:79:/ACK/ ok");
            Assert.NotNull(n);
            Assert.Equal("DISS-20251224102837-6BE0DF4A", n!.RelatedReference21);
            Assert.True(n.IsAck);
        }

        [Fact]
        public void Lenient_Refuses_Garbage()
        {
            Assert.Null(SwiftNoticeParser.ParseLenient("no refs no fields"));
        }

        [Fact]
        public void Uetr_Extraction_Is_Case_Insensitive()
        {
            var n = SwiftNoticeParser.ParseLenient(
                ":21:DISS-X\n:79:/ACK/ uetr 9F4A2C10-1B3D-4E5F-8A9C-0D1E2F3A4B5C");
            Assert.NotNull(n);
            Assert.Contains("9f4a2c10-1b3d-4e5f-8a9c-0d1e2f3a4b5c", n!.Uetrs);
        }
    }
}
