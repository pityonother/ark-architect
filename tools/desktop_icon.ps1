# Draw the same three plates as the editor's inline vector mark, at native icon sizes.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$target = [IO.Path]::GetFullPath((Join-Path -Path $PSScriptRoot -ChildPath '..\desktop\obj\brand.ico'))
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
$sizes = @(16, 24, 32, 48, 64, 128, 256)
$images = [Collections.Generic.List[byte[]]]::new()
foreach ($size in $sizes) {
    $bmp = [Drawing.Bitmap]::new($size, $size)
    $g = [Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.ScaleTransform([single]($size/48), [single]($size/48))
    $g.Clear([Drawing.Color]::Transparent)
    $plate = [Drawing.Drawing2D.GraphicsPath]::new()
    foreach ($arc in @(@(1,1,180), @(33,1,270), @(33,33,0), @(1,33,90))) {
        $plate.AddArc($arc[0],$arc[1],14,14,$arc[2],90)
    }
    $plate.CloseFigure()
    $dark=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#0F2431'))
    $g.FillPath($dark,$plate)
    $outline=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#C4FCF2'),[single]1.5)
    foreach ($layer in @(@(32,'#1C5960'),@(24,'#163C45'),@(16,'#63E4D2'))) {
        $y = $layer[0]
        $points = [Drawing.PointF[]]@(
            [Drawing.PointF]::new(6,$y), [Drawing.PointF]::new(24,$y-10),
            [Drawing.PointF]::new(42,$y), [Drawing.PointF]::new(24,$y+10))
        $brush=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($layer[1]))
        $g.FillPolygon($brush,$points)
        $g.DrawPolygon($outline,$points)
        $brush.Dispose()
    }
    $pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#183946'),[single]2.3)
    $g.DrawLines($pen,[Drawing.PointF[]]@([Drawing.PointF]::new(17,18),[Drawing.PointF]::new(23,12),[Drawing.PointF]::new(29,18),[Drawing.PointF]::new(33,14)))
    $buffer=[IO.MemoryStream]::new()
    $bmp.Save($buffer,[Drawing.Imaging.ImageFormat]::Png)
    $images.Add($buffer.ToArray())
    $buffer.Dispose();$g.Dispose();$bmp.Dispose();$plate.Dispose();$dark.Dispose();$outline.Dispose();$pen.Dispose()
}
$w = [IO.BinaryWriter]::new([IO.File]::Create($target))
try {
    $w.Write([uint16]0);$w.Write([uint16]1);$w.Write([uint16]$sizes.Count)
    $pos=6+16*$sizes.Count
    for ($i=0;$i -lt $sizes.Count;$i++) {
        $side=[byte]($sizes[$i] % 256)
        $w.Write($side);$w.Write($side);$w.Write([uint16]0);$w.Write([uint16]1);$w.Write([uint16]32)
        $w.Write([uint32]$images[$i].Length);$w.Write([uint32]$pos)
        $pos = $pos + $images[$i].Length
    }
    foreach ($bytes in $images) {$w.Write([byte[]]$bytes)}
} finally {$w.Dispose()}
