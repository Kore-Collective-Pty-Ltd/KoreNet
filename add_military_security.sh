#!/bin/bash
# Add military-grade security to all KoreNet modules

MODULES=(
    "Stablecoin.Module"
    "Escrow.Module"
    "KCSA.Module"
    "Morrison.Module"
    "LiquidityCard.Module"
    "ULL.Module"
    "FX.Module"
    "CardTokenVault.Module"
    "KoreDoctor.Module"
    "CardProcessor.Module"
    "KoreRouter.Module"
    "KoreValues.Module"
    "Tokenization.Module"
    "KoreID.Module"
    "UFG.Module"
    "KoreBridge.Module"
    "KorePulse.Module"
    "OnOffRamp.Module"
    "KoreOracle.Module"
    "UCC.Module"
)

for module in "${MODULES[@]}"; do
    PROGRAM_FILE="${module}/Program.cs"
    
    if [ -f "$PROGRAM_FILE" ]; then
        echo "Processing $module..."
        
        # Check if military security is already added
        if grep -q "IMilitaryGradeSecurity" "$PROGRAM_FILE"; then
            echo "  ✓ Military security already added to $module"
            continue
        fi
        
        # Add military security services before app.Build()
        sed -i '/var app = builder\.Build();/i \
\
// Military-Grade Security\
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();\
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();\
' "$PROGRAM_FILE"
        
        # Add Zero-Trust middleware after app.Build() and before app.UseAuthentication()
        sed -i '/app\.UseAuthentication();/i \
app.UseMiddleware<Common.Fabric.Security.ZeroTrustMiddleware>();\
' "$PROGRAM_FILE"
        
        echo "  ✓ Added military security to $module"
    else
        echo "  ✗ Program.cs not found for $module"
    fi
done

echo ""
echo "Military-grade security added to all modules!"
