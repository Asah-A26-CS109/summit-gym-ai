# Deploy layanan AI ke Hugging Face Spaces (Docker).
#
# Pemakaian (dari root repo):
#   .\scripts\deploy_hf.ps1 -Space "nama-akun/summit-gym-ai"
#
# Skrip ini meng-clone repo Space, mengganti isinya dengan file serving dari repo ini
# (Dockerfile, requirements.txt, app/, pipeline/, models/, README khusus Space), lalu push.
# Saat push, Git meminta login: isi username Hugging Face dan token akses (Write) sebagai password.
# Rahasia (AI_SERVICE_API_KEY, GEMINI_API_KEY) TIDAK ikut disalin; isi di Settings -> Secrets Space.
#
# -TanpaPush: hanya menyiapkan folder di -Folder untuk diperiksa, tanpa clone dan push.

param(
    [Parameter(Mandatory = $true)][string]$Space,
    [string]$Folder = (Join-Path $env:TEMP "summit-gym-ai-space"),
    [switch]$TanpaPush
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if ($Space -notmatch '^[\w.-]+/[\w.-]+$') {
    throw "Format -Space harus 'nama-akun/nama-space', misalnya 'budi/summit-gym-ai'."
}
if (-not (Test-Path (Join-Path $root "models\model.pkl"))) {
    throw "models\model.pkl tidak ditemukan. Latih model dulu (python -m training.train)."
}

if (Test-Path $Folder) { Remove-Item -Recurse -Force $Folder }

if ($TanpaPush) {
    New-Item -ItemType Directory -Force $Folder | Out-Null
} else {
    git clone "https://huggingface.co/spaces/$Space" $Folder
    if ($LASTEXITCODE -ne 0) { throw "Clone gagal. Pastikan Space '$Space' sudah dibuat dengan SDK Docker." }
}

# Kosongkan isi Space kecuali .git dan .gitattributes
Get-ChildItem -Force $Folder | Where-Object { $_.Name -notin @(".git", ".gitattributes") } |
    Remove-Item -Recurse -Force

# Salin hanya file yang dibutuhkan untuk serving
Copy-Item (Join-Path $root "Dockerfile") $Folder
Copy-Item (Join-Path $root "requirements.txt") $Folder
Copy-Item (Join-Path $root ".dockerignore") $Folder
Copy-Item (Join-Path $root "deploy\hf\README.md") $Folder
foreach ($d in @("app", "pipeline", "models")) {
    Copy-Item -Recurse (Join-Path $root $d) (Join-Path $Folder $d)
}
# Buang cache Python yang mungkin ikut tersalin
Get-ChildItem -Recurse -Force $Folder -Include "__pycache__" -Directory |
    Remove-Item -Recurse -Force

# Pengaman: jangan pernah mengirim file rahasia
$rahasia = Get-ChildItem -Recurse -Force $Folder -File | Where-Object { $_.Name -like ".env*" }
if ($rahasia) { throw "Ditemukan file rahasia di folder deploy: $($rahasia.FullName -join ', ')" }

if ($TanpaPush) {
    Write-Host "Folder siap diperiksa: $Folder"
    return
}

$commit = (git -C $root rev-parse --short HEAD)
Push-Location $Folder
try {
    git add -A
    git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Tidak ada perubahan; Space sudah sama dengan repo."
        return
    }
    git commit -m "Deploy dari summit-gym-ai $commit"
    git push
    if ($LASTEXITCODE -ne 0) { throw "Push gagal. Periksa username dan token (harus punya izin Write)." }
} finally {
    Pop-Location
}

$sub = $Space.Replace("/", "-").Replace("_", "-").ToLower()
Write-Host ""
Write-Host "Selesai. Tunggu build di https://huggingface.co/spaces/$Space"
Write-Host "Lalu cek: https://$sub.hf.space/health"
