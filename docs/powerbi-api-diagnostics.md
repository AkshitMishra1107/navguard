# Power BI local model check

Power BI Desktop supports model access through Analysis Services client APIs.
This provides a way to validate model metadata and DAX independently of
automating the report canvas. The official references are
[external tools](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-external-tools)
and [client libraries](https://learn.microsoft.com/en-us/analysis-services/client-libraries).

The native desktop-control connection remains unavailable. A workspace port
candidate was listening locally, so a read-only model connection was tested.
The globally registered MSOLAP provider was unavailable. An installed
Microsoft ADOMD client from Office loaded, but its connection attempt failed
authentication before database metadata or model data could be read.

No refresh, model mutation, permission change, impersonation, provider
registration or report export was performed. This result does not establish
that NAVGuard's native model, slicers or visuals passed validation. The
generated source continues to pass its field-binding and naming checks.
Native PDF export and visual review remain pending.

A second read-only check used Office's Excel ADOMD client with explicit
`Integrated Security=SSPI;Protection Level=Pkt Privacy`, using the caller's
existing Windows identity. That normal authenticated connection also failed
before reading metadata. No alternative identity, password, anonymous access
or permission changes were attempted. The workspace-dependency service still
returned an application error, and its configured CLI path was absent.
