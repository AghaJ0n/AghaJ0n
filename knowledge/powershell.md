# PowerShell | گزارش سیستم و کپی خودکار

<div dir="rtl" align="right">
<p>این دستورها فقط اطلاعات سیستم را می‌خوانند و گزارش متنی را هم در ترمینال نمایش می‌دهند و هم به کلیپ‌بورد می‌فرستند. در Windows PowerShell اجرا کنید.</p>
</div>

```powershell
$report = @(
    "WINDOWS INVENTORY"
    (Get-CimInstance Win32_OperatingSystem |
        Select-Object Caption, Version, BuildNumber |
        Format-List | Out-String)
    (Get-CimInstance Win32_Processor |
        Select-Object Name, NumberOfCores, NumberOfLogicalProcessors |
        Format-List | Out-String)
    (Get-CimInstance Win32_ComputerSystem |
        Select-Object @{N='RAM_GB';E={[math]::Round($_.TotalPhysicalMemory / 1GB, 2)}} |
        Format-List | Out-String)
) -join "`r`n"
$report | Set-Clipboard
$report
```

<div dir="rtl" align="right">
<p>قبل از اشتراک‌گذاری گزارش، آن را بررسی کنید. در این نمونه عمداً شماره سریال و نام کاربری جمع‌آوری نمی‌شود.</p>
</div>

[Official PowerShell documentation](https://learn.microsoft.com/powershell/) · [Back to knowledge base](README.md)
