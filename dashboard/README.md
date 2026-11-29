# Power BI report

`NAVGuard.pbip` is a generated five-page Power BI Project. Its report uses the
documented PBIR directory format and a TMSL semantic model. Tables are embedded
as fictional Power Query `#table` fixtures, so it needs no local file path,
AWS login or API key. Every page carries the informational notice.

Open the project in Power BI Desktop with project/PBIR support and refresh the
model. Choose a scheme in the Fund explorer slicer to filter the chart and
horizon table. All five pages and the slicer were verified in Power BI Desktop
with the embedded fictional fixtures. See the [verification record](../docs/ui-verification.json).

The first native opening exposed a case-insensitive collision between the
`nav` source column and a measure originally named `NAV`. The measure and its
chart binding are now named `Selected NAV`. The generator rejects conflicting
column and measure names. The report declares PBIR definition version `2.0.0`
so Desktop loads the pages in the `definition` directory.

Regenerate from the demo after analytics changes:

```powershell
python scripts/build_powerbi.py --db data/demo/navguard.sqlite
```

For private live analysis, replace embedded partitions with CSV/Parquet queries
from a private `navguard export`, or connect to Athena through its ODBC driver.
Keep natural-key dimensions and fact relationships; never create ambiguous
many-to-many joins. Avoid embedding live NAV history in the public project.

References: [Microsoft PBIP](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview),
[report structure](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report),
[semantic model](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset).
