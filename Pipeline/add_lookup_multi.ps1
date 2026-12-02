param([string]$Target, [string]$Folder, [string]$Sidecar)
# Writes the external lookups with Excel (so links are stored properly), driven by the build's sidecar JSON:
#  - Raw Material Cost!C<row>  price per kg from PO.xlsx (tab per row), matching PO # (B) and code (E)
# (Text lookups — Inventory Map descriptions, PO supplier names — are filled in English by build_multi.py via lookups.py.)
$side = Get-Content $Sidecar -Raw -Encoding UTF8 | ConvertFrom-Json
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.AskToUpdateLinks = $false
try {
    $mapFile = Join-Path $Folder "20250702_Thaimachio_Inventory_Map_Master_vF.xlsx"
    $map = $xl.Workbooks.Open($mapFile, 0, $true)
    $po  = $xl.Workbooks.Open((Join-Path $Folder "PO.xlsx"), 0, $true)
    $tabs = @($po.Worksheets | ForEach-Object { $_.Name })
    $wb  = $xl.Workbooks.Open($Target)
    $rm = $wb.Worksheets.Item("Raw Material Cost")
    foreach ($row in $side.rm_rows) {
        $tab = [string]$row.tab; if ($tabs -notcontains $tab) { "WARN: PO.xlsx has no tab '$tab' (row $($row.row))"; continue }
        $P = "'[PO.xlsx]$tab'!"; $r = $row.row
        $lk = "IFERROR(INDEX(${P}`$M`$2:`$M`$25000,MATCH(1,INDEX((${P}`$E`$2:`$E`$25000=B$r)*(SUBSTITUTE(${P}`$G`$2:`$G`$25000,"" "","""")=SUBSTITUTE(E$r,"" "","""")),0),0)),"""")"
        $mp = if ($row.map_price -ne $null) { [string]$row.map_price } else { """""" }
        if ($row.override -ne $null) {
            $rm.Range("C$r").Value2 = [double]$row.override
            $rm.Range("J$r").Value2 = "Cost69F (one-off)"
            continue
        }
        $rm.Range("C$r").Formula = "=IF(ISNUMBER($lk),$lk,$mp)"
        $rm.Range("J$r").Formula = "=IF(ISNUMBER($lk),""PO.xlsx (PO ""&B$r&"")"",IF(ISNUMBER(C$r),""Inventory Map (stock value)"",""—""))"
    }
    $xl.CalculateFull()
    $map.Close($false); $po.Close($false)
    $xl.CalculateFull()
    $wb.Save()
    $err = 0
    foreach ($s in $wb.Worksheets) { foreach ($cell in $s.UsedRange.Cells) { if ($cell.HasFormula -and ($cell.Text -like "#*")) { $err++; "ERR " + $s.Name + "!" + $cell.Address(0,0) + " " + $cell.Text } } }
    "Formula errors: $err"
    $wb.Close($false)
} finally { $xl.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
