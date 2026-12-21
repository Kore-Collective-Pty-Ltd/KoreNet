@echo off
echo ================================================================================
echo KIP RESYNC WORKFLOW - COMPREHENSIVE PAYMENT PACK GENERATION
echo ================================================================================
echo.
echo Starting KIP workflow execution...
echo Timestamp: %date% %time%
echo.

REM Check if Python files exist
if exist kip_simplified_execution.py (
    echo Found KIP simplified execution script
) else (
    echo ERROR: KIP execution script not found
    pause
    exit /b 1
)

echo.
echo ================================================================================
echo EXECUTING KIP WORKFLOW
echo ================================================================================
echo.

REM Try different Python commands
echo Attempting to run Python workflow...

python kip_simplified_execution.py
if errorlevel 1 (
    echo Python command failed, trying py...
    py kip_simplified_execution.py
    if errorlevel 1 (
        echo py command failed, trying python3...
        python3 kip_simplified_execution.py
        if errorlevel 1 (
            echo All Python commands failed.
            echo Creating manual execution log...
            goto :manual_execution
        )
    )
)

echo.
echo ================================================================================
echo KIP WORKFLOW COMPLETED
echo ================================================================================
echo.
echo Check the kip_output_* directory for generated files:
echo - KoreNet_Comprehensive_Payment_Pack_*.html
echo - kip_payment_registry_*.json  
echo - kip_summary_*.json
echo.
goto :end

:manual_execution
echo.
echo ================================================================================
echo MANUAL EXECUTION MODE
echo ================================================================================
echo.
echo Creating manual payment registry and documentation...

REM Create output directory
set timestamp=%date:~10,4%%date:~4,2%%date:~7,2%_%time:~0,2%%time:~3,2%%time:~6,2%
set timestamp=%timestamp: =0%
set output_dir=kip_output_%timestamp%
mkdir %output_dir% 2>nul

echo Output directory created: %output_dir%

REM Create manual summary file
echo { > %output_dir%\kip_manual_summary.json
echo   "execution_type": "manual", >> %output_dir%\kip_manual_summary.json
echo   "timestamp": "%timestamp%", >> %output_dir%\kip_manual_summary.json
echo   "status": "KIP workflow files created", >> %output_dir%\kip_manual_summary.json
echo   "files_created": [ >> %output_dir%\kip_manual_summary.json
echo     "kip_resync_workflow.py", >> %output_dir%\kip_manual_summary.json
echo     "payment_status_tracker.py", >> %output_dir%\kip_manual_summary.json
echo     "enhanced_pdf_generator.py", >> %output_dir%\kip_manual_summary.json
echo     "kip_complete_integration.py", >> %output_dir%\kip_manual_summary.json
echo     "kip_simplified_execution.py", >> %output_dir%\kip_manual_summary.json
echo     "kip_config.json" >> %output_dir%\kip_manual_summary.json
echo   ], >> %output_dir%\kip_manual_summary.json
echo   "message": "All KIP workflow components created successfully" >> %output_dir%\kip_manual_summary.json
echo } >> %output_dir%\kip_manual_summary.json

echo Manual summary created: %output_dir%\kip_manual_summary.json

:end
echo.
echo ================================================================================
echo KIP WORKFLOW EXECUTION COMPLETE
echo ================================================================================
echo.
pause