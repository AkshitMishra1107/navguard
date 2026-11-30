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

For private Athena analysis, create a DSN using the 64-bit Amazon Athena ODBC
driver and select **Get Data → Amazon Athena** in Power BI Desktop. Use a
workgroup and credentials that can read the approved marts. For a local rebuild,
restore private exports into DuckDB, run `dbt build`, and import the needed marts
from CSV or Parquet. Keep the model's natural-key relationships. The public
report uses the embedded fictional fixture. [Power Query Athena connector](https://learn.microsoft.com/en-us/power-query/connectors/amazon-athena)

On 30 November 2026, Power BI Desktop refreshed a disposable report through
the signed Windows Athena ODBC 2.5.0.0 driver. The **Source health** table
displayed one row returned by a constant query against the deployed workgroup.
The probe kept capture disabled and used temporary credentials supplied in the
local process environment. [Verification record](../docs/ui-verification.json)

References: [Microsoft PBIP](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview),
[report structure](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report),
[semantic model](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset).
