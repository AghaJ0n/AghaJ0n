# Windows | بررسی اولیه بدون تغییر سیستم

<div dir="rtl" align="right">
<p>برای بررسی اولیه فضای دیسک، وضعیت دستگاه‌ها و نسخه ویندوز، دستور زیر را اجرا کنید. این نمونه درایور نصب نمی‌کند و تنظیمات سیستم را تغییر نمی‌دهد. خروجی به‌صورت خودکار کپی می‌شود.</p>
</div>

```powershell
$report = @(
    "WINDOWS DIAGNOSTICS"
    (Get-CimInstance Win32_OperatingSystem |
        Select-Object Caption, Version, BuildNumber |
        Format-List | Out-String)
    (Get-PSDrive -PSProvider FileSystem |
        Select-Object Name, Used, Free |
        Format-Table -AutoSize | Out-String)
    (Get-PnpDevice -PresentOnly |
        Where-Object { $_.Status -ne 'OK' } |
        Select-Object Class, Status, FriendlyName |
        Format-Table -AutoSize | Out-String)
) -join "`r`n"
$report | Set-Clipboard
$report
```

<div dir="rtl" align="right">
<p>وجود دستگاه با وضعیت غیر از OK به‌تنهایی دلیل خرابی سخت‌افزار نیست؛ ابتدا وضعیت دستگاه و خطای آن را در Device Manager بررسی کنید. بعضی اطلاعات خروجی ممکن است خصوصی باشند.</p>
</div>

[Microsoft Windows documentation](https://learn.microsoft.com/windows/) · [Back to knowledge base](README.md)
