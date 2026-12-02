param([string]$Target, [string]$OutDir, [string]$Scratch)
# Export every "Cost <Mon YY>" tab to its own PDF and report page counts.
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.AskToUpdateLinks = $false
try {
    $wb = $xl.Workbooks.Open($Target, 0, $true)
    foreach ($s in $wb.Worksheets) {
        if ($s.Name -notlike "Cost *") { continue }
        $pdf = Join-Path $OutDir ("Cost Sheets " + $s.Name.Substring(5) + ".pdf")
        $s.ExportAsFixedFormat(0, $pdf)
        Copy-Item $pdf (Join-Path $Scratch ("preview_" + $s.Name.Substring(5).Replace(" ", "_") + ".pdf")) -Force
        "$($s.Name): $($s.PageSetup.Pages.Count) page(s) -> $pdf"
    }
    $wb.Close($false)
} finally { $xl.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
