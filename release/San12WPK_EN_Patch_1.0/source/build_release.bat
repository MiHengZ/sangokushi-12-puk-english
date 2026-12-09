@echo off
rem Builds San12WPK_EN_Patcher.exe and San12WPK_EN_Launcher.exe (into the folder above this one)
rem with the C# compiler that ships with Windows (.NET Framework 4).
cd /d "%~dp0"
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" set CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe
if not exist "%CSC%" (
  echo Could not find csc.exe. .NET Framework 4.x is required.
  pause
  exit /b 1
)
set REFS=/r:System.dll /r:System.Core.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll
"%CSC%" /nologo /target:winexe /optimize+ /codepage:65001 %REFS% /out:..\San12WPK_EN_Patcher.exe San12WPK_EN_Patcher.cs
if errorlevel 1 goto failed
"%CSC%" /nologo /target:winexe /optimize+ /codepage:65001 %REFS% /out:..\San12WPK_EN_Launcher.exe San12WPK_EN_Launcher.cs
if errorlevel 1 goto failed
echo.
echo Built San12WPK_EN_Patcher.exe and San12WPK_EN_Launcher.exe
pause
exit /b 0
:failed
echo.
echo Build FAILED. Please copy the messages above.
pause
exit /b 1
