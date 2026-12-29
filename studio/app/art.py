import os, subprocess
DRAW = r'''
$Logo=$env:GS_LOGO
$OutputFile=$env:GS_OUT
$Band=[int]$env:GS_BAND
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$b=[Drawing.Bitmap]::new(1080,1920)
$g=[Drawing.Graphics]::FromImage($b)
$g.SmoothingMode='AntiAlias'
$g.TextRenderingHint='AntiAliasGridFit'
$g.ScaleTransform(2,2)
function Brush($hex){[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml("#$hex"))}
function Box($x,$y,$w,$h,$r,$fill){
 $p=[Drawing.Drawing2D.GraphicsPath]::new()
 $d=2*$r
 $p.AddArc($x,$y,$d,$d,180,90)
 $p.AddArc(($x+$w-$d),$y,$d,$d,270,90)
 $p.AddArc(($x+$w-$d),($y+$h-$d),$d,$d,0,90)
 $p.AddArc($x,($y+$h-$d),$d,$d,90,90)
 $p.CloseFigure()
 $g.FillPath($fill,$p)
 $p
}
$ink=Brush '081523'
$mint=Brush '42F5DE'
$lime=Brush 'ACFF49'
$shadow=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(88,0,0,0))
$g.TranslateTransform(226,($Band/2-125))
$null=Box 0 4 88 88 20 $shadow
$null=Box 0 0 88 88 20 $ink
$null=Box 2 2 84 84 18 $mint
$clip=Box 4 4 80 80 16 ([Drawing.Brushes]::White)
$g.SetClip($clip)
$img=[Drawing.Image]::FromFile($Logo)
$g.DrawImage($img,4,4,80,80)
$img.Dispose()
$g.ResetClip()
$g.ResetTransform()
$g.ScaleTransform(2,2)
$g.TranslateTransform(88,[Math]::Min(694.0,(960-$Band/2+42)))
$null=Box 0 4 332 52 26 $shadow
$null=Box 0 0 332 52 26 $ink
$grad=[Drawing.Drawing2D.LinearGradientBrush]::new([Drawing.Point]::new(4,0),[Drawing.Point]::new(148,44),$lime.Color,$mint.Color)
$null=Box 4 4 144 44 22 $grad
$g.FillEllipse($ink,14,13,26,26)
$g.FillPolygon($mint,[Drawing.Point[]]@([Drawing.Point]::new(24,20),[Drawing.Point]::new(33,26),[Drawing.Point]::new(24,32)))
function Label($text,$size,$x,$color,$y=25){
 $font=[Drawing.Font]::new('Segoe UI',$size,[Drawing.FontStyle]::Bold,[Drawing.GraphicsUnit]::Pixel)
 $fmt=[Drawing.StringFormat]::new()
 $fmt.Alignment='Center'
 $fmt.LineAlignment='Center'
 $g.DrawString($text,$font,$color,[Drawing.PointF]::new($x,$y),$fmt)
}
Label $env:GS_CTA 18 91 $ink
Label $env:GS_NAME 19 237 ([Drawing.Brushes]::White) 15.5
Label $env:GS_HANDLE 14 237 $mint 35
$b.Save($OutputFile,[Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$b.Dispose()


'''
def draw(logo,out,band,cfg):
    subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',DRAW],
                   creationflags=subprocess.CREATE_NO_WINDOW,env=dict(os.environ,GS_LOGO=str(logo),GS_NAME=cfg.get("name","Sneaky Squid"),GS_HANDLE=cfg.get("handle","@Sneaky_squid69"),GS_CTA=cfg.get("cta","Subscribe"),GS_OUT=str(out),GS_BAND=str(band)),check=True)
