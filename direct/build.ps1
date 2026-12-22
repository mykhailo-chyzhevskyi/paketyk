param([string]$Python="python",[switch]$AndroidOnly)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location $PSScriptRoot
if (!(Test-Path build/brython/brython/data/brython.js)) {
    & $Python -m pip install --target build/brython brython==3.13.2
}
if ($AndroidOnly) { & $Python pack.py --android-only } else { & $Python pack.py }
$win = "build/windows"
$out = "../deliverables/Paketyk-0.3.1"
New-Item -Force -Type Directory $win,build/classes,build/dex | Out-Null
if (!$AndroidOnly) {
Copy-Item build/assets/* $win
Copy-Item build/wv/lib/net462/*Core.dll,build/wv/lib/net462/*WinForms.dll,build/wv/runtimes/win-x64/native/WebView2Loader.dll,build/wv/LICENSE.txt,build/wv/NOTICE.txt $win
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /codepage:65001 /target:winexe /win32icon:art/paketyk.ico /platform:x64 /out:build/windows/Paketyk.exe /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:build/windows/Microsoft.Web.WebView2.WinForms.dll /reference:build/windows/Microsoft.Web.WebView2.Core.dll Desktop.cs
Compress-Archive "$win/*" "$out/Paketyk-Windows.zip" -Force
}
$bt = "$env:ANDROID_HOME/build-tools/36.0.0"
$jar = "$env:ANDROID_HOME/platforms/android-37.0/android.jar"
& "$env:JAVA_HOME/bin/javac.exe" -source 8 -target 8 -bootclasspath "$jar;$bt/core-lambda-stubs.jar" -d build/classes Main.java
& "$env:JAVA_HOME/bin/jar.exe" cf build/classes.jar -C build/classes .
& "$env:JAVA_HOME/bin/java.exe" -Xmx512m -cp "$bt/lib/d8.jar" com.android.tools.r8.D8 --min-api 26 --lib $jar --output build/dex build/classes.jar
& "$bt/aapt2.exe" compile --dir art/res -o build/icons.zip
& "$bt/aapt2.exe" link -I $jar build/icons.zip --manifest AndroidManifest.xml -A build/assets -o build/base.apk
& "$env:JAVA_HOME/bin/jar.exe" uf build/base.apk -C build/dex classes.dex
& "$bt/zipalign.exe" -f 4 build/base.apk build/aligned.apk
$key = "$HOME/.android/debug.keystore"
if (!(Test-Path $key)) {
    & "$env:JAVA_HOME/bin/keytool.exe" -genkeypair -keystore $key -alias androiddebugkey -storepass android -keypass android -keyalg RSA -validity 3650 -dname "CN=Android Debug"
}
& "$env:JAVA_HOME/bin/java.exe" -jar "$bt/lib/apksigner.jar" sign --ks $key --ks-key-alias androiddebugkey --ks-pass pass:android --v4-signing-enabled false --out "$out/Paketyk.apk" build/aligned.apk
& "$env:JAVA_HOME/bin/java.exe" -jar "$bt/lib/apksigner.jar" verify --verbose "$out/Paketyk.apk"


