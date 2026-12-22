# Opens the workbook in Excel (without a window), adds the pivot table, calculates and saves.
# Excel is the only program that writes a real pivot table; the rest of the workbook does not need this step.
$ErrorActionPreference = 'Stop'
$file = Join-Path $PSScriptRoot 'cenarios-seguros.xlsx'
$excel = New-Object -ComObject Excel.Application
$excel.DisplayAlerts = $false
try {
    $book = $excel.Workbooks.Open($file)
    $sheet = $book.Worksheets.Add([Type]::Missing, $book.Worksheets.Item('Base'))
    $sheet.Name = 'Dinâmica'
    $sheet.Range('A1').Value2 = 'Prêmio, sinistros e comissão por ramo e seguradora (R$ milhões)'
    $sheet.Range('A1').Font.Bold = $true
    $cache = $book.PivotCaches().Create(1, 'Base')
    $pivot = $cache.CreatePivotTable($sheet.Range('A3'), 'PorRamo')
    $line = $pivot.PivotFields('Ramo'); $line.Orientation = 1; $line.Position = 1
    $insurer = $pivot.PivotFields('Seguradora'); $insurer.Orientation = 1; $insurer.Position = 2
    foreach ($name in 'Prêmio ganho', 'Sinistros', 'Comissão') {
        $field = $pivot.AddDataField($pivot.PivotFields($name), "Soma de $name", -4157)
        $field.NumberFormat = '#,##0'
    }
    $null = $pivot.CalculatedFields().Add('Razao', "=Sinistros/'Prêmio ganho'", $true)
    $ratio = $pivot.AddDataField($pivot.PivotFields('Razao'), 'Sinistralidade', -4157)
    $ratio.NumberFormat = '0.0%'
    $line.ShowDetail = $false
    $line.AutoSort(2, 'Soma de Prêmio ganho')
    $sheet.Columns('A').ColumnWidth = 44
    $excel.CalculateFull()
    $book.Worksheets.Item('Premissas').Activate()
    $book.Save()
    $book.Close($true)
}
finally {
    $excel.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
'workbook calculated'
