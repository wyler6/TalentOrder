# Generate the shipped icon formats from the source logo.
#
#   pwsh tools/gen_icons.ps1
#
# Reads art/logo.png (square RGB or RGBA) and writes:
#
#   Media/icon.tga              64x64 32-bit uncompressed - the in-game addon icon
#   art/curseforge-logo-400.png 400x400 - the CurseForge project avatar
#
# Only Media/icon.tga ships; art/ is in the .pkgmeta ignore list.
# Uses .NET System.Drawing, so no extra tools need installing.

param(
    [string]$Source
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$repo = Split-Path -Parent $PSScriptRoot
if (-not $Source) { $Source = Join-Path $repo "art\logo.png" }
if (-not (Test-Path $Source)) {
    throw "No source logo at $Source`nPut a square PNG there, or pass one with -Source."
}

function Resize-Logo {
    param($Image, [int]$Size)
    $bmp = New-Object System.Drawing.Bitmap($Size, $Size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $attr = New-Object System.Drawing.Imaging.ImageAttributes
    try {
        $g.InterpolationMode  = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.PixelOffsetMode    = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $g.SmoothingMode      = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
        $g.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
        # Flip-wrap at the edges so the filter does not darken the border.
        $attr.SetWrapMode([System.Drawing.Drawing2D.WrapMode]::TileFlipXY)
        $dest = New-Object System.Drawing.Rectangle(0, 0, $Size, $Size)
        $g.DrawImage($Image, $dest, 0, 0, $Image.Width, $Image.Height,
                     [System.Drawing.GraphicsUnit]::Pixel, $attr)
    } finally {
        $attr.Dispose()
        $g.Dispose()
    }
    return $bmp
}

$src = [System.Drawing.Image]::FromFile($Source)
try {
    if ($src.Width -ne $src.Height) {
        Write-Warning "source is $($src.Width)x$($src.Height), not square; it will be squashed"
    }
    Write-Output "source $Source ($($src.Width)x$($src.Height))"

    # CurseForge project avatar.
    $cf = Join-Path $repo "art\curseforge-logo-400.png"
    $b400 = Resize-Logo $src 400
    try { $b400.Save($cf, [System.Drawing.Imaging.ImageFormat]::Png) } finally { $b400.Dispose() }

    # WoW loads TGA/BLP only, wants power-of-two dimensions, and 64x64 is the
    # size Blizzard's own Interface\Icons art uses.
    $tga = Join-Path $repo "Media\icon.tga"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $tga) | Out-Null
    $b64 = Resize-Logo $src 64
    try {
        $w = 64; $h = 64
        $ms = New-Object System.IO.MemoryStream
        $bw = New-Object System.IO.BinaryWriter($ms)
        # 18-byte header: no id, no colour map, type 2 (uncompressed true-colour),
        # 5 zero colour-map bytes, origin 0,0, size, 32bpp, descriptor 0x08 (8 alpha bits, bottom-up).
        $bw.Write([byte]0); $bw.Write([byte]0); $bw.Write([byte]2)
        $bw.Write([byte[]](0, 0, 0, 0, 0))
        $bw.Write([uint16]0); $bw.Write([uint16]0)
        $bw.Write([uint16]$w); $bw.Write([uint16]$h)
        $bw.Write([byte]32); $bw.Write([byte]0x08)
        # Pixels: BGRA, alpha forced opaque, rows bottom-up.
        for ($y = $h - 1; $y -ge 0; $y--) {
            for ($x = 0; $x -lt $w; $x++) {
                $c = $b64.GetPixel($x, $y)
                $bw.Write([byte[]]($c.B, $c.G, $c.R, 255))
            }
        }
        # TGA 2.0 footer, same as the other addons' icons: 4-byte extension
        # offset, 4-byte developer-area offset, signature, '.', NUL.
        $bw.Write([byte[]](0, 0, 0, 0, 0, 0, 0, 0))
        $bw.Write([System.Text.Encoding]::ASCII.GetBytes("TRUEVISION-XFILE."))
        $bw.Write([byte]0)
        $bw.Flush()
        [System.IO.File]::WriteAllBytes($tga, $ms.ToArray())
        $bw.Dispose(); $ms.Dispose()
    } finally { $b64.Dispose() }

    foreach ($p in @($tga, $cf)) {
        Write-Output ("  wrote {0}  {1:N0} bytes" -f $p.Substring($repo.Length + 1), (Get-Item $p).Length)
    }
    Write-Output "`nNow run tools/deploy.ps1 and restart the client to see it."
} finally {
    $src.Dispose()
}
