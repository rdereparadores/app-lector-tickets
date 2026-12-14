# Ejecuta Gradle sobre android/ con las herramientas de tools/ (JDK, Gradle y SDK de Android).
#
#   .\scripts\android.ps1 :app:assembleDebug
#   .\scripts\android.ps1 :app:installDebug
#
# Todo lo que Gradle descarga va a tools/gradle-home, no a la carpeta del usuario.
$root = Split-Path -Parent $PSScriptRoot
$env:JAVA_HOME = Join-Path $root "tools\jdk"
$env:ANDROID_HOME = Join-Path $root "tools\android-sdk"
$env:GRADLE_USER_HOME = Join-Path $root "tools\gradle-home"
& (Join-Path $root "tools\gradle\bin\gradle.bat") --project-dir (Join-Path $root "android") @args
exit $LASTEXITCODE
