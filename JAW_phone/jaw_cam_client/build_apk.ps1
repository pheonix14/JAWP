$ErrorActionPreference = "Stop"

$proj = "F:\JAWP\JAW_phone\jaw_cam_client"
$ndk = Get-ChildItem "F:\JAWP\JAW_phone\toolchains" -Directory | Where-Object { $_.Name -like "android-ndk-*" } | Select-Object -First 1 -ExpandProperty FullName
if (-not $ndk) { throw "Android NDK not found under F:\JAWP\JAW_phone\toolchains" }

$sdk = "C:\Users\Roset\AppData\Local\Android\Sdk"
$bt = "$sdk\build-tools\36.0.0"
$androidJar = "$sdk\platforms\android-36\android.jar"
$adb = "$sdk\platform-tools\adb.exe"
$clang = "$ndk\toolchains\llvm\prebuilt\windows-x86_64\bin\aarch64-linux-android24-clang++.cmd"

$out = "$proj\build"
if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Force -Path "$out\lib\arm64-v8a", "$out\classes", "$out\dex" | Out-Null

Write-Output "[1/6] Compiling C++ native library libjawcam.so (arm64-v8a)..."
& $clang -shared -fPIC -O2 -std=c++17 -static-libstdc++ `
    "$proj\jni\jaw_cam_sender.cpp" `
    -llog -o "$out\lib\arm64-v8a\libjawcam.so"
if ($LASTEXITCODE -ne 0) { throw "clang++ failed" }

Write-Output "[2/6] Linking resources with aapt2..."
& "$bt\aapt2.exe" link `
    -I $androidJar `
    --manifest "$proj\AndroidManifest.xml" `
    -o "$out\base.apk"
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

Write-Output "[3/6] Compiling Java Activity classes with javac..."
$javaFiles = Get-ChildItem "$proj\java" -Recurse -Filter "*.java" | Select-Object -ExpandProperty FullName
javac --release 17 -encoding UTF-8 -cp $androidJar -d "$out\classes" $javaFiles
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

Write-Output "[4/6] Dexing with d8..."
$classFiles = Get-ChildItem "$out\classes" -Recurse -Filter "*.class" | Select-Object -ExpandProperty FullName
& "$bt\d8.bat" --lib $androidJar --output "$out\dex" $classFiles
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

Write-Output "[5/6] Packaging libjawcam.so + classes.dex into APK..."
Copy-Item "$out\base.apk" "$out\unaligned.zip" -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::Open("$out\unaligned.zip", [System.IO.Compression.ZipArchiveMode]::Update)
[System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$out\dex\classes.dex", "classes.dex", [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
[System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$out\lib\arm64-v8a\libjawcam.so", "lib/arm64-v8a/libjawcam.so", [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
$zip.Dispose()

& "$bt\zipalign.exe" -f -p 4 "$out\unaligned.zip" "$out\jawcam-aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

$ks = "$proj\debug.keystore"
if (-not (Test-Path $ks)) {
    keytool -genkeypair -v -keystore $ks -storepass android -alias jawdebug -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=JAWcore,O=JAWcore,C=US" | Out-Null
}

Write-Output "[6/6] Signing APK with apksigner..."
& "$bt\apksigner.bat" sign --ks $ks --ks-pass pass:android --key-pass pass:android --out "$out\JAWcoreCam.apk" "$out\jawcam-aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "apksigner failed" }

Write-Output "APK ready: $out\JAWcoreCam.apk"
Get-Item "$out\JAWcoreCam.apk" | Select-Object Name, Length
